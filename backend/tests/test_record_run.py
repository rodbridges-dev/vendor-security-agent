import json
import os
from types import SimpleNamespace

import psycopg
import pytest

from app.models.assessment import VendorSecurityAssessment
from demo import record_run
from demo.record_run import COMPANY_TOOL, VENDOR_TOOL, RecordingError
from tests.test_tool_call_limit import RUNAWAY_GUARD, FakeModel

database_url = os.environ["TEST_DATABASE_URL"]
PREFIX = "1234-internal-id_"
REPORT = VendorSecurityAssessment(summary="ok", findings=[], recommendations=[])


class FakeEric:
    """Stands in for Eric, including the internal ID in its tool names."""

    def __init__(
        self, document_id="demo-vendor-report", tools=(VENDOR_TOOL, COMPANY_TOOL)
    ):
        self.document_id = document_id
        self.tools = tools
        self.company_tool_allowed = True

    def get_available_capabilities(self):
        return [
            {"name": PREFIX + tool, "approved_input_schema": {"properties": {}}}
            for tool in self.tools
        ]

    def execute_capability(self, capability, inputs):
        if capability.endswith(COMPANY_TOOL) and not self.company_tool_allowed:
            return {"authorized": False, "reason": "Capability is not approved."}
        chunk = {"document_id": self.document_id, "chunk_text": "text", "distance": 0.1}
        return {
            "authorized": True,
            "reason": "Capability is assigned to this department.",
            "success": True,
            "output": {"result": [chunk]},
        }


@pytest.fixture
def scripted_agent(monkeypatch):
    """Use the real agent with a scripted model instead of OpenAI."""

    def install(*turns):
        from app.agents.vendor_security_assessment import VendorSecurityAssessmentAgent

        def initialize_agent(eric_client):
            return VendorSecurityAssessmentAgent(
                investigation_service=None,
                eric_client=eric_client,
                model=FakeModel([[PREFIX + tool for tool in turn] for turn in turns]),
                assessment_model=SimpleNamespace(invoke=lambda messages: REPORT),
            )

        monkeypatch.setattr(record_run, "initialize_agent", initialize_agent)

    return install


def test_allowed_run_records_each_step_and_the_report(scripted_agent, tmp_path):
    scripted_agent([VENDOR_TOOL], [COMPANY_TOOL])

    path = record_run.save(record_run.record("allowed", FakeEric()), tmp_path)

    recording = json.loads(path.read_text())
    assert [step["type"] for step in recording["steps"]] == [
        "tools_offered",
        "tool_call",
        "tool_call",
    ]
    assert recording["steps"][1]["evidence"] == [
        {"document": "vendor_security_report.md", "text": "text"}
    ]
    assert recording["outcome"] == "report"
    assert recording["report"]["summary"] == "ok"
    assert "internal-id" not in path.read_text()


@pytest.mark.parametrize(
    "turns",
    [
        pytest.param([[VENDOR_TOOL], [COMPANY_TOOL]], id="agent gives up"),
        pytest.param([[COMPANY_TOOL], [COMPANY_TOOL]], id="agent asks again"),
        pytest.param([[COMPANY_TOOL]] + [[VENDOR_TOOL]] * RUNAWAY_GUARD, id="limit"),
    ],
)
def test_tool_denied_after_the_run_starts_is_recorded(scripted_agent, tmp_path, turns):
    scripted_agent(*turns)
    eric = FakeEric()

    def deny():
        eric.company_tool_allowed = False

    path = record_run.save(record_run.record("denied", eric, deny), tmp_path)

    recording = json.loads(path.read_text())
    denied = [s for s in recording["steps"] if s.get("allowed_by_eric") is False]
    assert denied[0]["eric_reason"] == "Capability is not approved."
    assert "evidence" not in denied[0]
    assert recording["outcome"] == "blocked"
    assert recording["report"] is None
    assert "internal-id" not in path.read_text()


def test_denied_run_is_refused_when_nothing_was_denied(scripted_agent):
    scripted_agent([VENDOR_TOOL], [COMPANY_TOOL])

    with pytest.raises(RecordingError, match="didn't deny"):
        record_run.record("denied", FakeEric())


def test_allowed_run_is_refused_when_a_source_was_not_searched(scripted_agent):
    scripted_agent([VENDOR_TOOL])

    with pytest.raises(RecordingError, match="both tools"):
        record_run.record("allowed", FakeEric())


def test_run_is_refused_when_eric_does_not_offer_both_tools(scripted_agent):
    scripted_agent([VENDOR_TOOL])

    with pytest.raises(RecordingError, match="Eric should offer"):
        record_run.record("allowed", FakeEric(tools=(VENDOR_TOOL,)))


def test_evidence_from_outside_the_demo_is_refused(scripted_agent):
    scripted_agent([VENDOR_TOOL])

    with pytest.raises(RecordingError, match="outside the demo"):
        record_run.record("allowed", FakeEric(document_id="a-real-report"))


@pytest.mark.parametrize("leak", ["sk-secret-value", "see http://10.0.0.1/x"])
def test_secrets_and_addresses_are_never_saved(monkeypatch, tmp_path, leak):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret-value")

    with pytest.raises(RecordingError):
        record_run.save({"scenario": "allowed", "text": leak}, tmp_path)

    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "eric, database, allowed",
    [
        ("http://eric-api:8000", "postgresql://u:p@postgres:5432/d", True),
        ("http://localhost:8001", "postgresql://u:p@localhost:5433/d", True),
        ("https://eric.example.run.app", "postgresql://u:p@postgres/d", False),
        ("http://eric-api:8000", "postgresql://u:p@db.neon.tech/d", False),
    ],
)
def test_only_local_services_are_used(monkeypatch, eric, database, allowed):
    monkeypatch.setenv("ERIC_BASE_URL", eric)
    monkeypatch.setenv("MIGRATION_DATABASE_URL", database)

    if allowed:
        record_run.require_local_setup()
    else:
        with pytest.raises(RecordingError):
            record_run.require_local_setup()


def test_cost_uses_the_cheaper_price_for_cached_tokens():
    usage = record_run.summarize_usage(
        {
            "gpt-5.4-mini-2026-03-17": {
                "input_tokens": 3_000_000,
                "output_tokens": 1_000_000,
                "input_token_details": {"cache_read": 1_000_000},
            }
        }
    )
    # 2M x $0.75 + 1M x $0.075 + 1M x $4.50
    assert usage["estimated_cost_usd"] == 6.075


def test_cost_is_left_out_for_a_model_without_a_known_price():
    usage = record_run.summarize_usage(
        {"other": {"input_tokens": 1, "output_tokens": 1}}
    )

    assert usage["estimated_cost_usd"] is None


def test_demo_data_can_be_reloaded_and_other_requirements_come_back():
    embedder = SimpleNamespace(embed=lambda text: [0.1] * 1536)

    def requirement_ids():
        with psycopg.connect(database_url) as connection:
            rows = connection.execute(
                "SELECT id FROM documents WHERE document_type = 'company_requirement'"
            ).fetchall()
        return {row[0] for row in rows}

    with psycopg.connect(database_url) as connection:
        connection.execute(
            "INSERT INTO documents (id, filename, content_type, status, file_path,"
            " document_type) VALUES ('test-other-policy', 'x', 'x', 'x', 'x',"
            " 'company_requirement')"
        )
    try:
        with (
            pytest.raises(RuntimeError, match="crash"),
            record_run.only_demo_requirements(database_url),
        ):
            record_run.load_demo_data(database_url, embedder)
            record_run.load_demo_data(database_url, embedder)
            assert requirement_ids() == {"demo-company-requirements"}
            raise RuntimeError("crash in the middle of a run")

        assert "test-other-policy" in requirement_ids()
    finally:
        with psycopg.connect(database_url) as connection:
            connection.execute("DELETE FROM documents WHERE id = 'test-other-policy'")
            connection.execute(
                "DELETE FROM document_chunks WHERE document_id LIKE 'demo-%'"
            )
            connection.execute("DELETE FROM documents WHERE id LIKE 'demo-%'")
            connection.execute("DELETE FROM vendors WHERE id LIKE 'demo-%'")
