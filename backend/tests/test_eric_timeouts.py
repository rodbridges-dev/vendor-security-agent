import pytest
import requests
from fastapi.testclient import TestClient

from app.clients.eric import EricClient
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fake_setup(monkeypatch):
    monkeypatch.setenv("SHOWCASE_API_KEY", "test-key")
    monkeypatch.setenv("ERIC_BASE_URL", "https://eric.example.com")
    monkeypatch.setenv("ERIC_API_KEY", "test-eric-key")

    # Skip the AI model: this fake agent only asks Eric to run one tool.
    def fake_run(investigation_id):
        EricClient().execute_capability("search_vendor_documents", {})

    monkeypatch.setattr("app.main.run_investigation", fake_run)


def run_investigation():
    return client.post(
        "/api/v1/investigations/test-1/run",
        headers={"Authorization": "Bearer test-key"},
    )


def eric_replies_with(status_code):
    response = requests.Response()
    response.status_code = status_code
    return lambda *args, **kwargs: response


def eric_fails_with(error):
    def fake_post(*args, **kwargs):
        raise error

    return fake_post


def test_cannot_connect_to_eric_returns_503(monkeypatch):
    # ConnectTimeout is both a ConnectionError and a Timeout.
    # The tool never started, so it must count as a connection problem.
    error = requests.exceptions.ConnectTimeout()
    monkeypatch.setattr(requests, "post", eric_fails_with(error))

    assert run_investigation().status_code == 503


def test_our_request_to_eric_times_out_returns_504(monkeypatch):
    error = requests.exceptions.ReadTimeout()
    monkeypatch.setattr(requests, "post", eric_fails_with(error))

    assert run_investigation().status_code == 504


def test_eric_replies_504_returns_504(monkeypatch):
    monkeypatch.setattr(requests, "post", eric_replies_with(504))

    assert run_investigation().status_code == 504


def test_eric_replies_502_returns_502(monkeypatch):
    monkeypatch.setattr(requests, "post", eric_replies_with(502))

    assert run_investigation().status_code == 502
