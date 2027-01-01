"""Tests for the tool-call limit in the vendor security assessment agent.

The model, Eric and the investigation lookup are fakes, so these tests run
the real LangGraph workflow without a network connection or an OpenAI key.
"""

from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from app.agents.vendor_security_assessment import VendorSecurityAssessmentAgent

# Eric puts the ID of the MCP connection in front of each tool's name.
VENDOR = "connection-1_search_vendor_documents"
COMPANY = "connection-1_search_company_requirements"
LIMIT = 10

# A looping agent would otherwise run forever, so the fake model gives up here.
RUNAWAY_GUARD = 50


class FakeModel:
    """Requests the scripted tools, one list per turn, then answers in text.

    Each call asks a different question, unless same_question is True.
    """

    def __init__(self, turns, same_question=False):
        self.turns = turns
        self.same_question = same_question
        self.times_called = 0

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        turn = self.times_called
        self.times_called += 1

        if turn >= len(self.turns):
            return AIMessage(content="I have enough evidence.")

        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": name,
                    "args": {"query": "mfa" if self.same_question else f"mfa {turn}-{i}"},
                    "id": f"call-{turn}-{i}",
                }
                for i, name in enumerate(self.turns[turn])
            ],
        )


class FakeEric:
    def __init__(self, denied=(), failing=()):
        self.denied = denied
        self.failing = failing
        self.executed = []

    def get_available_capabilities(self):
        return [
            {
                "name": name,
                "approved_input_schema": {
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
            }
            for name in (VENDOR, COMPANY)
        ]

    def execute_capability(self, capability, inputs):
        self.executed.append(capability)

        if capability in self.denied:
            return {"authorized": False, "reason": "Not assigned to this department."}

        if capability in self.failing:
            return {"authorized": True, "success": False, "error": "Search failed."}

        return {"authorized": True, "success": True, "output": "some evidence"}


class FakeAssessmentModel:
    def __init__(self):
        self.received = None

    def invoke(self, messages):
        self.received = messages
        return "the assessment"


def run_agent(turns, denied=(), failing=(), same_question=False):
    model = FakeModel(turns, same_question)
    eric = FakeEric(denied, failing)
    assessor = FakeAssessmentModel()
    investigation = SimpleNamespace(
        investigation_type="vendor security assessment",
        vendor_id="vendor-1",
        status="open",
    )
    agent = VendorSecurityAssessmentAgent(
        investigation_service=SimpleNamespace(
            get_investigation=lambda investigation_id: investigation
        ),
        eric_client=eric,
        model=model,
        assessment_model=assessor,
    )
    assert agent.MAX_TOOL_ATTEMPTS == LIMIT

    return SimpleNamespace(
        state=agent.run("investigation-1"), model=model, eric=eric, assessor=assessor
    )


def tool_messages(result):
    return [m for m in result.state["messages"] if isinstance(m, ToolMessage)]


def assert_every_tool_call_was_answered(messages):
    """OpenAI rejects a conversation that has an unanswered tool call."""
    requested = [
        call["id"]
        for message in messages
        if isinstance(message, AIMessage)
        for call in message.tool_calls
    ]
    answered = [m.tool_call_id for m in messages if isinstance(m, ToolMessage)]
    assert answered == requested


def test_looping_agent_stops_at_exactly_the_limit():
    result = run_agent([[COMPANY]] + [[VENDOR]] * RUNAWAY_GUARD)

    assert len(result.eric.executed) == LIMIT
    # The agent goes straight to the assessment and doesn't ask the model again.
    assert result.model.times_called == LIMIT
    assert result.state["assessment"] == "the assessment"
    assert result.state["blocked"] is False


def test_agent_below_the_limit_finishes_normally():
    result = run_agent([[COMPANY]] + [[VENDOR]] * (LIMIT - 2))

    assert len(result.eric.executed) == LIMIT - 1
    # The extra call is the model's final answer, so it chose when to stop.
    assert result.model.times_called == LIMIT
    assert result.state["assessment"] == "the assessment"


@pytest.mark.parametrize(
    "turns, not_run",
    [
        pytest.param([[COMPANY] + [VENDOR] * 11], 2, id="one message over the limit"),
        pytest.param([[COMPANY] + [VENDOR] * 3] * 5, 2, id="limit reached mid-message"),
        pytest.param([[COMPANY] + [VENDOR] * 4] * 5, 0, id="limit reached at end of message"),
    ],
)
def test_several_tool_calls_in_one_message_are_each_counted(turns, not_run):
    result = run_agent(turns)

    assert len(result.eric.executed) == LIMIT

    skipped = [m for m in tool_messages(result) if "was not run" in m.content]
    assert len(skipped) == not_run
    assert_every_tool_call_was_answered(result.assessor.received)


def test_denied_call_counts_and_the_limit_still_applies():
    result = run_agent([[COMPANY]] + [[VENDOR]] * RUNAWAY_GUARD, denied=(COMPANY,))

    assert result.eric.executed == [COMPANY] + [VENDOR] * (LIMIT - 1)
    assert result.state["denied_capabilities"] == [COMPANY]
    assert_every_tool_call_was_answered(result.state["messages"])


@pytest.mark.parametrize(
    "turns",
    [
        pytest.param([[COMPANY]] + [[VENDOR]] * RUNAWAY_GUARD, id="denied first"),
        pytest.param([[VENDOR]] * (LIMIT - 1) + [[COMPANY]], id="denied on last call"),
        pytest.param([[COMPANY] + [VENDOR] * 11], id="all in one message"),
    ],
)
def test_reaching_the_limit_after_a_denial_blocks_the_report(turns):
    result = run_agent(turns, denied=(COMPANY,))

    assert result.state["blocked"] is True
    assert "limit of 10 tool calls" in result.state["blocking_reason"]
    assert "denied" in result.state["blocking_reason"]
    assert result.state["assessment"] is None
    # No report was written, so the assessment model was never called.
    assert result.assessor.received is None


def test_reaching_the_limit_without_a_denial_still_writes_the_report():
    result = run_agent([[COMPANY]] + [[VENDOR]] * RUNAWAY_GUARD)

    assert len(result.eric.executed) == LIMIT
    assert result.state["blocked"] is False
    assert result.state["blocking_reason"] is None
    assert result.state["assessment"] == "the assessment"


def test_calls_past_the_limit_do_not_hide_a_block():
    # COMPANY is denied, requested again in the same message, then the
    # message runs past the limit. The run must still end as blocked.
    result = run_agent([[COMPANY, COMPANY] + [VENDOR] * 10], denied=(COMPANY,))

    assert len(result.eric.executed) == LIMIT - 1
    assert result.state["blocked"] is True
    assert result.state["assessment"] is None
    # The specific reason is kept instead of the general limit message.
    assert result.state["blocking_reason"] == (
        f"Capability '{COMPANY}' was requested again after being denied."
    )


def test_each_run_starts_with_a_fresh_count():
    model = FakeModel([[VENDOR]] * RUNAWAY_GUARD)
    eric = FakeEric()
    agent = VendorSecurityAssessmentAgent(
        investigation_service=SimpleNamespace(
            get_investigation=lambda investigation_id: SimpleNamespace(
                investigation_type="assessment", vendor_id="v", status="open"
            )
        ),
        eric_client=eric,
        model=model,
        assessment_model=FakeAssessmentModel(),
    )

    agent.run("first")
    agent.run("second")

    assert len(eric.executed) == LIMIT * 2
