"""Tests that a report is only written when both required searches worked."""

import pytest
from test_tool_call_limit import COMPANY, VENDOR, run_agent


def test_report_is_written_when_both_searches_worked():
    result = run_agent([[COMPANY], [VENDOR]])

    assert result.state["blocked"] is False
    assert result.state["assessment"] == "the assessment"


@pytest.mark.parametrize(
    "turns, missing",
    [
        pytest.param([[VENDOR]], "company requirements", id="no company search"),
        pytest.param([[COMPANY]], "vendor evidence", id="no vendor search"),
    ],
)
def test_no_report_when_a_required_search_was_never_made(turns, missing):
    result = run_agent(turns)

    assert result.state["blocked"] is True
    assert missing in result.state["blocking_reason"]
    # The assessment model was never called.
    assert result.assessor.received is None


def test_a_search_that_failed_does_not_count():
    result = run_agent([[COMPANY], [VENDOR]], failing=(COMPANY,))

    assert result.state["blocked"] is True
    assert "company requirements" in result.state["blocking_reason"]
    assert result.assessor.received is None
