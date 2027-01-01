"""Tests for retrying when Eric can't be reached for the tool list."""

from app.agents import vendor_security_assessment
from app.agents.vendor_security_assessment import VendorSecurityAssessmentAgent
from app.clients.eric import EricAPIError, EricUnavailableError


class FakeEric:
    """Raises each error in the list, one per call, then returns the tools."""

    def __init__(self, errors):
        self.errors = errors
        self.calls = 0

    def get_available_capabilities(self):
        self.calls += 1
        if self.calls <= len(self.errors):
            raise self.errors[self.calls - 1]
        return [{"name": "search"}]


def get_tools(monkeypatch, eric):
    monkeypatch.setattr(vendor_security_assessment.time, "sleep", lambda seconds: None)
    agent = VendorSecurityAssessmentAgent(None, eric, None, None)
    return agent._get_available_capabilities({})


def test_second_try_gets_the_tools(monkeypatch):
    eric = FakeEric([EricUnavailableError()])

    result = get_tools(monkeypatch, eric)

    assert result == {"available_capabilities": [{"name": "search"}]}
    assert eric.calls == 2


def test_gives_up_after_two_tries(monkeypatch):
    eric = FakeEric([EricUnavailableError(), EricUnavailableError()])

    result = get_tools(monkeypatch, eric)

    assert result["error_type"] == "EricUnavailableError"
    assert eric.calls == 2


def test_department_error_is_not_retried(monkeypatch):
    eric = FakeEric([EricAPIError("Eric returned HTTP 404.")])

    result = get_tools(monkeypatch, eric)

    assert result["error_type"] == "EricAPIError"
    assert eric.calls == 1
