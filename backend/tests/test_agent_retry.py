"""Tests for retrying a tool call when Eric can't be reached."""

import pytest

from app.agents import vendor_security_assessment
from app.agents.vendor_security_assessment import VendorSecurityAssessmentAgent
from app.clients.eric import EricTimeoutError, EricUnavailableError


class FakeEric:
    """Raises each error in the list, one per call, then succeeds."""

    def __init__(self, errors):
        self.errors = errors
        self.calls = 0

    def execute_capability(self, capability, inputs):
        self.calls += 1
        if self.calls <= len(self.errors):
            raise self.errors[self.calls - 1]
        return {"authorized": True, "output": "some evidence"}


@pytest.fixture
def waits(monkeypatch):
    """Replace time.sleep, so tests record each wait instead of waiting."""
    seconds = []
    monkeypatch.setattr(vendor_security_assessment.time, "sleep", seconds.append)
    return seconds


def make_agent(eric):
    return VendorSecurityAssessmentAgent(
        investigation_service=None,
        eric_client=eric,
        model=None,
        assessment_model=None,
    )


def test_succeeds_after_two_failed_connections(waits):
    eric = FakeEric([EricUnavailableError(), EricUnavailableError()])

    result = make_agent(eric)._execute_with_retry("search", {"query": "mfa"})

    assert result["output"] == "some evidence"
    assert eric.calls == 3
    assert waits == [1, 2]


def test_gives_up_after_three_failed_connections(waits):
    eric = FakeEric([EricUnavailableError()] * 3)

    with pytest.raises(EricUnavailableError):
        make_agent(eric)._execute_with_retry("search", {"query": "mfa"})

    assert eric.calls == 3
    assert waits == [1, 2]


def test_timeout_is_not_retried(waits):
    eric = FakeEric([EricTimeoutError()])

    with pytest.raises(EricTimeoutError):
        make_agent(eric)._execute_with_retry("search", {"query": "mfa"})

    assert eric.calls == 1
    assert waits == []
