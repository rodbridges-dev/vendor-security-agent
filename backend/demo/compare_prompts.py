"""Run the agent 10 times with each report prompt and score the reports.

    docker compose exec backend uv run --no-sync python -m demo.compare_prompts

It needs demo/scorer.py. It uses the made-up vendor and the same local-only
check as record_run.py, and it saves no files. All 20 runs cost about $0.17.
"""

import os
import re
import sys
from collections import Counter

from langchain_core.callbacks import get_usage_metadata_callback
from langchain_core.messages import SystemMessage

from app.agents.langgraph_agent import initialize_agent
from app.clients.eric import EricClient
from app.factories import get_embedding_provider
from demo.record_run import (
    DemoInvestigation,
    load_demo_data,
    only_demo_requirements,
    require_local_setup,
    summarize_usage,
)
from demo.scorer import EXPECTED, score

RUNS = 10

# The prompt used before the live one. The live one stays in the agent.
EARLIER_PROMPT = (
    "Compare each company security requirement against the available "
    "vendor evidence. Mark a requirement as Supported only when the "
    "evidence demonstrates the specific requirement, including its "
    "important conditions. If the evidence is related to the "
    "requirement but does not establish an important condition, "
    "mark it Cannot be determined rather than inferring that the "
    "requirement is satisfied. Do not mark a requirement Not supported "
    "merely because the available evidence does not address it. "
    "Lack of evidence alone means Cannot be determined. "
    "Mark a requirement Not supported when the available evidence "
    "contradicts the requirement or demonstrates that the required "
    "control is absent."
)

# None means: leave the agent's own prompt alone.
PROMPTS = {"live prompt (ordered questions)": None, "earlier prompt": EARLIER_PROMPT}

# The model words its titles differently each time, so look for these words.
# The first match wins: "Encryption of backups" is about encryption.
KEYWORDS = {
    "MFA": ["mfa", "multi factor", "multifactor", "two factor", "authentication"],
    "encryption": ["encrypt"],
    "penetration test": ["penetration", "pen test", "pentest"],
    "incident notification": ["incident", "breach", "notif"],
    "backups": ["backup", "back up", "restor", "recover"],
    "access reviews": ["review"],
}

# If the report splits one requirement into parts, the worst part counts.
WORST_FIRST = ["Not supported", "Cannot be determined", "Supported"]


class SwappedPrompt:
    """Passes everything to the real model, but with a different prompt."""

    def __init__(self, model, prompt):
        self.model = model
        self.prompt = prompt

    def invoke(self, messages):
        # The agent puts its report prompt first.
        return self.model.invoke([SystemMessage(self.prompt), *messages[1:]])


def short_name(finding):
    """Return which of the six requirements a finding is about."""
    for text in (finding.title, finding.description):
        text = re.sub(r"[^a-z0-9]+", " ", text.lower())  # any kind of hyphen
        for name, words in KEYWORDS.items():
            if any(word in text for word in words):
                return name
    return None


def statuses(report):
    """Turn a report into {short name: status}, always with all six names."""
    actual = dict.fromkeys(KEYWORDS, "Missing")
    for finding in report.findings:
        name = short_name(finding)
        status = finding.status.value
        if name is None:
            print(f"  Skipped a finding that matches nothing: {finding.title}")
        elif actual[name] == "Missing":
            actual[name] = status
        else:
            actual[name] = min(actual[name], status, key=WORST_FIRST.index)
    return actual


def run_once(prompt):
    agent = initialize_agent(eric_client=EricClient())
    agent.investigation_service = DemoInvestigation()
    if prompt:
        agent.assessment_model = SwappedPrompt(agent.assessment_model, prompt)
    result = agent.run("demo-compare")
    if result["assessment"] is None:
        reason = result["error"] or result["blocking_reason"]
        raise RuntimeError(f"no report was written. {reason}")
    return statuses(result["assessment"])


def run_prompt(label, prompt):
    """Do all the runs for one prompt and return the lines of its summary."""
    print(f"\n{label}")
    scores = []
    seen = {name: Counter() for name in EXPECTED}
    for number in range(1, RUNS + 1):
        try:
            actual = run_once(prompt)
        except Exception as exc:  # noqa: BLE001 - don't lose the other runs
            print(f"  run {number}: failed, not counted ({type(exc).__name__}: {exc})")
            continue
        scores.append(score(actual))
        print(f"  run {number}: {scores[-1]} of {len(EXPECTED)}")
        for name, status in actual.items():
            seen[name][status] += 1

    runs = len(scores)
    summary = [f"\n{label}: {sum(scores)} of {runs * len(EXPECTED)}, {runs} runs"]
    for name, right_status in EXPECTED.items():
        others = [f"{s} {n}x" for s, n in seen[name].items() if s != right_status]
        line = f"  {name}: right {seen[name][right_status]} of {runs}"
        summary.append(line + (f" (also {', '.join(others)})" if others else ""))
    return summary


def check_scorer():
    """Catch a mistake in scorer.py before spending money on runs."""
    if set(EXPECTED) != set(KEYWORDS):
        sys.exit(f"EXPECTED in scorer.py needs these names: {', '.join(KEYWORDS)}")
    if not set(EXPECTED.values()) <= set(WORST_FIRST):
        sys.exit(f"EXPECTED in scorer.py can only use: {', '.join(WORST_FIRST)}")
    all_right = score(dict(EXPECTED))
    all_wrong = score(dict.fromkeys(EXPECTED, "Missing"))
    if (all_right, all_wrong) != (6, 0):
        sys.exit(
            "score() should return 6 when all are right and 0 when all are wrong. "
            f"It returned {all_right} and {all_wrong}."
        )


def main():
    check_scorer()
    require_local_setup()
    database_url = os.environ["MIGRATION_DATABASE_URL"]
    summary = []
    with get_usage_metadata_callback() as usage:
        try:
            with only_demo_requirements(database_url):
                load_demo_data(database_url, get_embedding_provider())
                for label, prompt in PROMPTS.items():
                    summary += run_prompt(label, prompt)
        finally:
            print("\n".join(summary))
            cost = summarize_usage(usage.usage_metadata)["estimated_cost_usd"]
            print(f"\nTotal cost: {'unknown' if cost is None else f'${cost:.2f}'}")


if __name__ == "__main__":
    main()
