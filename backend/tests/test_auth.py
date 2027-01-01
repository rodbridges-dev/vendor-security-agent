import pytest
from fastapi.testclient import TestClient

from app.main import app

API_KEY = "test-showcase-key"
client = TestClient(app)

# The live demo has its own limits, tested in test_live_demo.py.
PUBLIC_PATHS = {"/health", "/api/v1/demo/run"}

# Taken from the app itself, so an endpoint added later is checked too.
PROTECTED_ENDPOINTS = [
    (method.upper(), path)
    for path, operations in app.openapi()["paths"].items()
    for method in operations
    if path not in PUBLIC_PATHS
]


@pytest.fixture(autouse=True)
def configured_api_key(monkeypatch):
    monkeypatch.setenv("SHOWCASE_API_KEY", API_KEY)


@pytest.fixture
def agent_runs(monkeypatch):
    """Replace the agent with a fake that records each time it is started."""
    runs = []

    def fake_run(investigation_id):
        runs.append(investigation_id)
        return {"error": None, "blocked": False, "assessment": None}

    monkeypatch.setattr("app.main.run_investigation", fake_run)
    return runs


def run_investigation_with(headers):
    return client.post("/api/v1/investigations/test-1/run", headers=headers)


def test_the_endpoint_list_is_not_empty():
    assert ("POST", "/api/v1/investigations/{investigation_id}/run") in (
        PROTECTED_ENDPOINTS
    )


@pytest.mark.parametrize("method, path", PROTECTED_ENDPOINTS)
def test_every_other_endpoint_requires_the_key(method, path):
    assert client.request(method, path).status_code == 401


def test_health_check_stays_open():
    assert client.get("/health").status_code == 200


def test_correct_key_is_accepted(agent_runs):
    response = run_investigation_with({"Authorization": f"Bearer {API_KEY}"})

    assert response.status_code == 200
    assert agent_runs == ["test-1"]


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({}, id="no header"),
        pytest.param({"Authorization": "Bearer wrong-key"}, id="wrong key"),
        pytest.param({"Authorization": "Bearer "}, id="empty key"),
        pytest.param({"Authorization": f"Basic {API_KEY}"}, id="wrong scheme"),
        pytest.param({"Authorization": API_KEY}, id="key without Bearer"),
    ],
)
def test_bad_key_is_refused_before_the_agent_runs(agent_runs, headers):
    response = run_investigation_with(headers)

    assert response.status_code == 401
    assert agent_runs == []


@pytest.mark.parametrize("configured", [None, "", "  \n"])
def test_missing_configuration_refuses_every_request(
    monkeypatch, agent_runs, configured
):
    if configured is None:
        monkeypatch.delenv("SHOWCASE_API_KEY")
    else:
        monkeypatch.setenv("SHOWCASE_API_KEY", configured)

    for headers in ({}, {"Authorization": "Bearer "}, {"Authorization": "Bearer x"}):
        assert run_investigation_with(headers).status_code == 503

    assert agent_runs == []


def test_trailing_newline_in_the_stored_key_is_ignored(monkeypatch, agent_runs):
    # Easy to add by accident when saving a secret from the command line.
    monkeypatch.setenv("SHOWCASE_API_KEY", f"{API_KEY}\n")

    response = run_investigation_with({"Authorization": f"Bearer {API_KEY}"})

    assert response.status_code == 200
