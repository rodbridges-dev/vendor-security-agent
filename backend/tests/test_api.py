from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_document_service

API_KEY = "test-showcase-key"
AUTH_HEADERS = {"Authorization": f"Bearer {API_KEY}"}

client = TestClient(app, headers=AUTH_HEADERS)


@pytest.fixture(autouse=True)
def configured_api_key(monkeypatch):
    monkeypatch.setenv("SHOWCASE_API_KEY", API_KEY)


class FakeEmbeddingProvider:
    def embed(self, text: str) -> list[float]:
        return [0.1] * 1536


def test_create_vendor(cleanup_test_data):
    vendor_ids, _, _ = cleanup_test_data

    response = client.post(
        "/api/v1/vendors",
        json={"name": "Acme Analytics"},
    )

    assert response.status_code == 200

    data = response.json()
    vendor_ids.append(data["id"])

    assert data["name"] == "Acme Analytics"
    assert "id" in data


def test_create_document(monkeypatch, cleanup_test_data):
    get_document_service.cache_clear()

    monkeypatch.setattr(
        "app.main.get_embedding_provider",
        lambda: FakeEmbeddingProvider(),
    )

    vendor_ids, document_ids, _ = cleanup_test_data

    response = client.post(
        "/api/v1/vendors",
        json={"name": "Acme Analytics"},
    )

    data = response.json()
    vendor_ids.append(data["id"])

    assert "id" in data

    pdf_path = Path("tests/fixtures/test_document.pdf")

    response = client.post(
        f"/api/v1/vendors/{data['id']}/documents",
        files={
            "file": (
                "Acme_SOC2.pdf",
                pdf_path.read_bytes(),
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200

    document_data = response.json()
    document_ids.append(document_data["id"])

    assert document_data["filename"] == "Acme_SOC2.pdf"
    assert document_data["vendor_id"] == data["id"]
    assert document_data["content_type"] == "application/pdf"
    assert document_data["status"] == "uploaded"
    assert "id" in document_data


def test_get_existing_vendor(cleanup_test_vendor_by_name):
    response = client.post(
        "/api/v1/vendors",
        json={"name": cleanup_test_vendor_by_name},
    )
    assert response.status_code == 200

    data = response.json()
    assert "id" in data

    get_response = client.get(f"/api/v1/vendors/{data['id']}")
    get_data = get_response.json()

    assert get_response.status_code == 200
    assert get_data["id"] == data["id"]
    assert get_data["name"] == cleanup_test_vendor_by_name


def test_get_non_existing_vendor():
    get_response = client.get("/api/v1/vendors/none-existant-company")

    assert get_response.status_code == 404


def test_get_document(monkeypatch, cleanup_test_data):
    get_document_service.cache_clear()

    monkeypatch.setattr(
        "app.main.get_embedding_provider",
        lambda: FakeEmbeddingProvider(),
    )

    vendor_ids, document_ids, _ = cleanup_test_data

    response = client.post(
        "/api/v1/vendors",
        json={"name": "Acme Analytics"},
    )

    data = response.json()
    vendor_ids.append(data["id"])

    pdf_path = Path("tests/fixtures/test_document.pdf")

    response = client.post(
        f"/api/v1/vendors/{data['id']}/documents",
        files={
            "file": (
                "Acme_SOC2.pdf",
                pdf_path.read_bytes(),
                "application/pdf",
            )
        },
    )

    document_data = response.json()
    document_ids.append(document_data["id"])

    get_response = client.get(
        f"/api/v1/vendors/{document_data['vendor_id']}/documents/{document_data['id']}"
    )

    assert get_response.status_code == 200

    get_data = get_response.json()

    assert get_data["id"] == document_data["id"]
    assert get_data["vendor_id"] == document_data["vendor_id"]
    assert get_data["filename"] == "Acme_SOC2.pdf"
    assert get_data["content_type"] == "application/pdf"
    assert get_data["status"] == "uploaded"


def test_get_non_existing_document():
    get_response = client.get("/api/v1/vendors/does-not-exist/documents/does-not-exist")

    assert get_response.status_code == 404


def test_create_document_for_non_existing_vendor():
    pdf_path = Path("tests/fixtures/test_document.pdf")

    response = client.post(
        "/api/v1/vendors/does-not-exist/documents",
        files={
            "file": (
                "Acme_SOC2.pdf",
                pdf_path.read_bytes(),
                "application/pdf",
            )
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Vendor not found"


def test_unexpected_error_returns_generic_500(monkeypatch):
    def raise_unexpected_error(investigation_id: str):
        raise RuntimeError("Sensitive internal details")

    monkeypatch.setattr(
        "app.main.run_investigation",
        raise_unexpected_error,
    )

    error_client = TestClient(app, headers=AUTH_HEADERS, raise_server_exceptions=False)

    response = error_client.post("/api/v1/investigations/test-investigation/run")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "Sensitive internal details" not in response.text


def test_missing_investigation_returns_404(monkeypatch):
    def raise_not_found(investigation_id: str):
        raise ValueError("Investigation was not found.")

    monkeypatch.setattr(
        "app.main.run_investigation",
        raise_not_found,
    )

    response = client.post("/api/v1/investigations/invalid-id/run")

    assert response.status_code == 404
    assert response.json() == {"detail": "Investigation not found."}


def test_eric_unavailable_returns_503(monkeypatch):
    from app.clients.eric import EricUnavailableError

    def raise_eric_unavailable(investigation_id: str):
        raise EricUnavailableError("Eric is currently unavailable.")

    monkeypatch.setattr(
        "app.main.run_investigation",
        raise_eric_unavailable,
    )

    response = client.post("/api/v1/investigations/test-investigation/run")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "The investigation service is temporarily unavailable."
    }


def test_blocked_investigation_returns_403(monkeypatch):
    def return_blocked_investigation(investigation_id: str):
        return {
            "assessment": None,
            "blocked": True,
            "blocking_reason": (
                "Required capability 'search_company_requirements' "
                "was denied: Capability not permitted."
            ),
            "error": None,
        }

    monkeypatch.setattr(
        "app.main.run_investigation",
        return_blocked_investigation,
    )

    response = client.post("/api/v1/investigations/test-investigation/run")

    assert response.status_code == 403
    assert response.json() == {
        "detail": "The investigation could not be completed because required evidence was not available."
    }
