"""Tests that the same tool with the same inputs only runs once."""

from test_tool_call_limit import COMPANY, VENDOR, run_agent, tool_messages


def test_a_repeated_call_is_not_sent_to_eric_again():
    result = run_agent([[COMPANY], [VENDOR], [VENDOR]], same_question=True)

    assert result.eric.executed == [COMPANY, VENDOR]
    assert "already executed" in tool_messages(result)[-1].content
    # A repeat doesn't stop the run, so the report is still written.
    assert result.state["assessment"] == "the assessment"


def test_a_failed_call_can_be_tried_again():
    result = run_agent([[VENDOR], [VENDOR]], failing=(VENDOR,), same_question=True)

    assert result.eric.executed == [VENDOR, VENDOR]
