from types import SimpleNamespace

import pytest

from app.agents.vendor_security_assessment import VendorSecurityAssessmentAgent
from app.models.assessment import Finding, VendorSecurityAssessment
from demo.record_run import COMPANY_TOOL, VENDOR_TOOL
from tests.test_record_run import PREFIX, FakeEric
from tests.test_tool_call_limit import FakeModel

# Rod writes demo/scorer.py. Until it's in, these tests are skipped.
pytest.importorskip("demo.scorer")
from demo import compare_prompts

RIGHT = {
    "Multi\u2011factor authentication for administrative access": "Supported",
    "Data encryption in transit and at rest": "Supported",
    "Annual independent penetration testing": "Supported",
    "Quarterly access reviews": "Not supported",
    "72-hour incident notification": "Cannot be determined",
    "Daily backups and semiannual restore testing": "Cannot be determined",
}


def report(titles, description=""):
    findings = [
        Finding(title=t, description=description, evidence="", status=s, risk="")
        for t, s in titles.items()
    ]
    return VendorSecurityAssessment(summary="", findings=findings, recommendations=[])


def test_real_titles_land_on_the_right_requirement():
    assert compare_prompts.statuses(report(RIGHT)) == compare_prompts.EXPECTED


def test_description_is_used_when_the_title_is_vague():
    vague = report({"Identity and access": "Supported"}, "Admins must use MFA.")

    assert compare_prompts.statuses(vague)["MFA"] == "Supported"


def test_worst_part_counts_and_absent_requirements_are_missing():
    split = report({"Daily backups": "Supported", "Restore tests": "Not supported"})

    actual = compare_prompts.statuses(split)

    assert actual["backups"] == "Not supported"
    assert actual["MFA"] == "Missing"


def test_each_prompt_is_used_and_a_failed_run_is_not_counted(monkeypatch, capsys):
    prompts_used = []

    def assess(messages):
        prompts_used.append(messages[0].content)
        if len(prompts_used) == 2:
            raise ConnectionError("model is down")
        return report(RIGHT)

    def initialize_agent(eric_client):
        return VendorSecurityAssessmentAgent(
            investigation_service=None,
            eric_client=FakeEric(),
            model=FakeModel([[PREFIX + VENDOR_TOOL], [PREFIX + COMPANY_TOOL]]),
            assessment_model=SimpleNamespace(invoke=assess),
        )

    monkeypatch.setattr(compare_prompts, "initialize_agent", initialize_agent)
    monkeypatch.setattr(compare_prompts, "EricClient", lambda: None)
    monkeypatch.setattr(compare_prompts, "RUNS", 3)

    live, earlier = (
        compare_prompts.run_prompt(label, prompt)
        for label, prompt in compare_prompts.PROMPTS.items()
    )

    assert "12 of 12, 2 runs" in live[0]
    assert "18 of 18, 3 runs" in earlier[0]
    assert "run 2: failed" in capsys.readouterr().out
    assert all(p.startswith("Assess each") for p in prompts_used[:3])
    assert prompts_used[3:] == [compare_prompts.EARLIER_PROMPT] * 3
