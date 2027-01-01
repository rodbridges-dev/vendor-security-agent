"""Record one real agent run so the public demo page can replay it.

    docker compose exec backend uv run --no-sync python -m demo.record_run allowed
    docker compose exec backend uv run --no-sync python -m demo.record_run denied

It runs the same agent as the API, with the real model and the real Eric.
The vendor and its documents are made up. It only works against a local
database and a local Eric, and each run spends a few cents or less on OpenAI.
"""

import argparse
import json
import os
import sys
import time
from collections.abc import Callable
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import psycopg
from langchain_core.callbacks import get_usage_metadata_callback

from app.agents.langgraph_agent import initialize_agent
from app.clients.eric import EricClient
from app.factories import get_embedding_provider
from app.models.document import Document
from app.models.investigation import Investigation
from app.models.vendor import Vendor
from app.repositories.postgres_document import PostgresDocumentRepository
from app.repositories.postgres_document_chunk import PostgresDocumentChunkRepository
from app.repositories.postgres_vendor import PostgresVendorRepository
from app.services.ingestion import IngestionService

DEMO_DIR = Path(__file__).parent
RECORDINGS_DIR = DEMO_DIR / "recordings"

VENDOR = Vendor(id="demo-acme-analytics", name="Acme Analytics")
# Document ID -> (file, document type)
DOCUMENTS = {
    "demo-vendor-report": ("vendor_security_report.md", "vendor_evidence"),
    "demo-company-requirements": ("company_requirements.md", "company_requirement"),
}

VENDOR_TOOL = "search_vendor_documents"
COMPANY_TOOL = "search_company_requirements"
TOOLS = (VENDOR_TOOL, COMPANY_TOOL)

HIDDEN_TYPE = "company_requirement_hidden_for_demo"

# US dollars per million tokens for gpt-5.4-mini, from
# https://developers.openai.com/api/docs/models/gpt-5.4-mini (December 2026).
PRICED_MODEL = "gpt-5.4-mini"
PRICE_INPUT, PRICE_CACHED_INPUT, PRICE_OUTPUT = 0.75, 0.075, 4.50

LOCAL_HOSTS = {"localhost", "127.0.0.1", "host.docker.internal"}
SECRET_SETTINGS = (
    "OPENAI_API_KEY",
    "ERIC_API_KEY",
    "ERIC_BASE_URL",
    "SHOWCASE_API_KEY",
    "DATABASE_URL",
    "MIGRATION_DATABASE_URL",
)

ERIC_SQL = (
    'docker exec eric-postgres psql -U eric_app -d eric -c "UPDATE capabilities '
    "SET status='{new}' WHERE original_name='{tool}' AND status='{old}'\""
)
DENY_COMMAND = ERIC_SQL.format(new="suspended", old="approved", tool=COMPANY_TOOL)
RESTORE_COMMAND = ERIC_SQL.format(new="approved", old="suspended", tool=COMPANY_TOOL)


class RecordingError(Exception):
    """The run can't be used for the demo page."""


# --- Safety checks ---------------------------------------------------------


def require_local_setup() -> None:
    """Refuse to touch the production database or the production Eric."""
    for setting in ("MIGRATION_DATABASE_URL", "ERIC_BASE_URL"):
        host = urlparse(os.environ[setting]).hostname or ""
        # Docker service names such as "postgres" have no dots.
        if host not in LOCAL_HOSTS and (not host or "." in host):
            raise RecordingError(
                f"{setting} doesn't point to a local service. "
                "Use the local Docker setup to record a run."
            )


def require_nothing_private(text: str) -> None:
    for setting in SECRET_SETTINGS:
        value = os.environ.get(setting, "").strip()
        if value and value in text:
            raise RecordingError(f"The recording contains the value of {setting}.")
    if "://" in text:
        raise RecordingError("The recording contains a web or database address.")


# --- Demo data -------------------------------------------------------------


def read_document(path: str) -> str:
    """Return the text without the first line, which says it's a sample."""
    return Path(path).read_text(encoding="utf-8").split("\n", 1)[1]


def load_demo_data(database_url: str, embedder) -> None:
    """Replace the demo vendor and its documents, and nothing else."""
    document_ids = list(DOCUMENTS)
    with psycopg.connect(database_url) as connection:
        connection.execute(
            "DELETE FROM document_chunks WHERE document_id = ANY(%s)", (document_ids,)
        )
        connection.execute("DELETE FROM documents WHERE id = ANY(%s)", (document_ids,))
        connection.execute("DELETE FROM vendors WHERE id = %s", (VENDOR.id,))

    PostgresVendorRepository(database_url).create(VENDOR)
    ingestion = IngestionService(
        embedder=embedder,
        parser=read_document,
        chunk_repository=PostgresDocumentChunkRepository(database_url),
        chunk_size=1000,
        overlap=200,
    )
    for document_id, (filename, document_type) in DOCUMENTS.items():
        path = str(DEMO_DIR / "documents" / filename)
        PostgresDocumentRepository(database_url).create(
            Document(
                id=document_id,
                vendor_id=VENDOR.id if document_type == "vendor_evidence" else None,
                filename=filename,
                content_type="text/markdown",
                status="uploaded",
                file_path=path,
                document_type=document_type,
            )
        )
        ingestion.ingest_pdf(document_id, path)


def change_document_type(database_url: str, old: str, new: str) -> None:
    with psycopg.connect(database_url) as connection:
        connection.execute(
            "UPDATE documents SET document_type = %s "
            "WHERE document_type = %s AND id <> ALL(%s)",
            (new, old, list(DOCUMENTS)),
        )


@contextmanager
def only_demo_requirements(database_url: str):
    """Hide other company requirements from the search during the run.

    The company search covers every requirements document, so without this a
    document you uploaded earlier could end up on a public page.
    """
    try:
        change_document_type(database_url, "company_requirement", HIDDEN_TYPE)
        yield
    finally:
        change_document_type(database_url, HIDDEN_TYPE, "company_requirement")


# --- Recording -------------------------------------------------------------


def public_tool_name(capability: str) -> str:
    """Eric puts an internal connection ID in front of the tool's name."""
    for tool in TOOLS:
        if capability.endswith(tool):
            return tool
    raise RecordingError("The agent was offered a tool that isn't part of the demo.")


def public_evidence(output: Any) -> list[dict[str, str]]:
    evidence = []
    for chunk in output["result"]:
        if chunk["document_id"] not in DOCUMENTS:
            raise RecordingError("A search returned a document outside the demo.")
        filename, _ = DOCUMENTS[chunk["document_id"]]
        evidence.append({"document": filename, "text": chunk["chunk_text"]})
    return evidence


class RecordingEric:
    """Passes every request to the real Eric and writes down what happened."""

    def __init__(self, eric, after_discovery: Callable[[], None], on_step):
        self.eric = eric
        self.after_discovery = after_discovery
        self.on_step = on_step
        self.steps: list[dict[str, Any]] = []
        self.seconds_waiting_for_you = 0.0

    def add_step(self, step: dict[str, Any]) -> None:
        self.steps.append(step)
        self.on_step(step)

    def get_available_capabilities(self) -> list[dict]:
        capabilities = self.eric.get_available_capabilities()
        names = sorted(public_tool_name(c["name"]) for c in capabilities)
        if names != sorted(TOOLS):
            raise RecordingError(
                f"Eric should offer the agent {', '.join(TOOLS)}. "
                f"It offered: {', '.join(names) or 'nothing'}."
            )
        self.add_step({"type": "tools_offered", "tools": names})
        started = time.monotonic()
        self.after_discovery()
        self.seconds_waiting_for_you = time.monotonic() - started
        return capabilities

    def execute_capability(self, capability: str, inputs: dict) -> dict:
        started = time.monotonic()
        decision = self.eric.execute_capability(capability=capability, inputs=inputs)
        step = {
            "type": "tool_call",
            "tool": public_tool_name(capability),
            "inputs": inputs,
            "allowed_by_eric": decision["authorized"],
            "eric_reason": decision["reason"],
            "seconds": round(time.monotonic() - started, 1),
        }
        if decision["authorized"]:
            if not decision["success"]:
                raise RecordingError(f"{step['tool']} was allowed but failed to run.")
            step["evidence"] = public_evidence(decision["output"])
        self.add_step(step)
        return decision


class DemoInvestigation:
    """Supplies the investigation, so the database doesn't need a row for it."""

    def get_investigation(self, investigation_id: str) -> Investigation:
        return Investigation(
            id=investigation_id,
            vendor_id=VENDOR.id,
            investigation_type="vendor security assessment",
            status="open",
        )


def summarize_usage(usage_by_model: dict[str, Any]) -> dict[str, Any]:
    totals = {"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0}
    for usage in usage_by_model.values():
        details = usage.get("input_token_details") or {}
        totals["input_tokens"] += usage["input_tokens"]
        totals["cached_input_tokens"] += details.get("cache_read") or 0
        totals["output_tokens"] += usage["output_tokens"]

    cost = None
    if usage_by_model and all(m.startswith(PRICED_MODEL) for m in usage_by_model):
        full_price_input = totals["input_tokens"] - totals["cached_input_tokens"]
        cost = round(
            (
                full_price_input * PRICE_INPUT
                + totals["cached_input_tokens"] * PRICE_CACHED_INPUT
                + totals["output_tokens"] * PRICE_OUTPUT
            )
            / 1_000_000,
            6,
        )
    return {
        "models": sorted(usage_by_model),
        **totals,
        "estimated_cost_usd": cost,
        "not_included": "search embeddings, which cost far less than the model calls",
    }


def check_outcome(scenario: str, result: dict, steps: list[dict]) -> None:
    calls = [step for step in steps if step["type"] == "tool_call"]
    if result["error"]:
        raise RecordingError("The agent couldn't get its tools from Eric.")
    if scenario == "live":
        return  # A visitor's run may end either way.
    if scenario == "allowed":
        used = {call["tool"] for call in calls if call["allowed_by_eric"]}
        if result["assessment"] is None or used != set(TOOLS):
            raise RecordingError("The agent didn't use both tools and write a report.")
    else:
        denied = any(
            call["tool"] == COMPANY_TOOL and not call["allowed_by_eric"]
            for call in calls
        )
        if not denied or not result["blocked"]:
            raise RecordingError(f"Eric didn't deny {COMPANY_TOOL} and stop the run.")


def record(
    scenario: str,
    eric,
    after_discovery=lambda: None,
    on_step=lambda step: None,
) -> dict[str, Any]:
    recorder = RecordingEric(eric, after_discovery, on_step)
    agent = initialize_agent(eric_client=recorder)
    agent.investigation_service = DemoInvestigation()

    started = time.monotonic()
    with get_usage_metadata_callback() as usage:
        try:
            result = agent.run(f"demo-{scenario}")
        finally:
            seconds = time.monotonic() - started - recorder.seconds_waiting_for_you
            totals = summarize_usage(usage.usage_metadata)
            print(f"Tokens and cost: {json.dumps(totals)}")

    check_outcome(scenario, result, recorder.steps)

    calls = [step for step in recorder.steps if step["type"] == "tool_call"]
    blocking_reason = result["blocking_reason"]
    if blocking_reason:
        for message in result["messages"]:
            for call in getattr(message, "tool_calls", []):
                blocking_reason = blocking_reason.replace(
                    call["name"], public_tool_name(call["name"])
                )
    report = result["assessment"]
    return {
        "scenario": scenario,
        "recorded_on": datetime.now(UTC).date().isoformat(),
        "vendor": VENDOR.name,
        "note": "A real run of the agent. The vendor and documents are made up.",
        "steps": recorder.steps,
        "outcome": "blocked" if result["blocked"] else "report",
        "blocking_reason": blocking_reason,
        "report": report.model_dump(mode="json") if report else None,
        "tool_calls": len(calls),
        "seconds": round(seconds, 1),
        "usage": totals,
    }


def save(recording: dict[str, Any], directory: Path = RECORDINGS_DIR) -> Path:
    text = json.dumps(recording, indent=2, ensure_ascii=False) + "\n"
    require_nothing_private(text)
    path = directory / f"{recording['scenario']}.json"
    path.write_text(text, encoding="utf-8")
    return path


def wait_for_denial() -> None:
    print("\nThe agent has its tools. In a second terminal, run:\n")
    print(DENY_COMMAND)
    input("\nIt should say UPDATE 1. Then press Enter here. ")


def main() -> int:
    parser = argparse.ArgumentParser(description="Record a run for the demo page.")
    parser.add_argument("scenario", choices=["allowed", "denied"])
    scenario = parser.parse_args().scenario

    try:
        require_local_setup()
        database_url = os.environ["MIGRATION_DATABASE_URL"]
        with only_demo_requirements(database_url):
            load_demo_data(database_url, get_embedding_provider())
            pause = wait_for_denial if scenario == "denied" else lambda: None
            path = save(record(scenario, EricClient(), pause))
        print(f"Saved {path.name}")
        return 0
    except RecordingError as exc:
        print(f"Nothing was saved. {exc}", file=sys.stderr)
        return 1
    finally:
        if scenario == "denied":
            print(f"\nTo allow the tool again, run:\n\n{RESTORE_COMMAND}\n")


if __name__ == "__main__":
    sys.exit(main())
