import pytest
import requests
from app.clients.eric import (
    EricAPIError,
    EricClient,
    EricInvalidResponseError,
    EricUnavailableError,
)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ERIC_BASE_URL", "https://eric.example.com")
    monkeypatch.setenv("ERIC_API_KEY", "test-api-key")
    return EricClient()


@pytest.mark.parametrize(
    "method",
    ["get_available_capabilities", "execute_capability"],
)
def test_connection_error_raises_unavailable(client, monkeypatch, method):
    def mock_request(*args, **kwargs):
        raise requests.exceptions.ConnectionError()

    monkeypatch.setattr(requests, "get", mock_request)
    monkeypatch.setattr(requests, "post", mock_request)

    with pytest.raises(EricUnavailableError):
        if method == "get_available_capabilities":
            client.get_available_capabilities()
        else:
            client.execute_capability("summarize_document", {})


@pytest.mark.parametrize(
    "method",
    ["get_available_capabilities", "execute_capability"],
)
def test_http_error_raises_api_error(client, monkeypatch, method):
    response = requests.Response()
    response.status_code = 500

    def mock_request(*args, **kwargs):
        return response

    monkeypatch.setattr(requests, "get", mock_request)
    monkeypatch.setattr(requests, "post", mock_request)

    with pytest.raises(EricAPIError, match="HTTP 500"):
        if method == "get_available_capabilities":
            client.get_available_capabilities()
        else:
            client.execute_capability("summarize_document", {})


@pytest.mark.parametrize(
    "method",
    ["get_available_capabilities", "execute_capability"],
)
def test_invalid_json_raises_invalid_response(client, monkeypatch, method):
    def mock_request(*args, **kwargs):
        response = requests.Response()
        response.status_code = 200
        response._content = b"not valid json"
        response.headers["Content-Type"] = "application/json"
        return response

    monkeypatch.setattr(requests, "get", mock_request)
    monkeypatch.setattr(requests, "post", mock_request)

    with pytest.raises(EricInvalidResponseError):
        if method == "get_available_capabilities":
            client.get_available_capabilities()
        else:
            client.execute_capability("summarize_document", {})
