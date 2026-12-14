import pytest
from fastapi.testclient import TestClient

import main
from infrastructure.in_memory_submission_repository import InMemorySubmissionRepository
from application.submit_product_data import SubmitProductData


# Fiktive loginoplysninger, som kun anvendes til tests.
USERNAME = "test_employee"
PASSWORD = "test-only-password"
SUBMISSION_ID = "00000000-0000-4000-8000-000000000001"

PROTECTED_ENDPOINTS = [
    ("GET", "/submissions"),
    ("GET", f"/submissions/{SUBMISSION_ID}"),
    ("POST", f"/submissions/{SUBMISSION_ID}/validate"),
    ("POST", f"/submissions/{SUBMISSION_ID}/assess-anomaly"),
    ("POST", f"/submissions/{SUBMISSION_ID}/approve"),
    ("POST", f"/submissions/{SUBMISSION_ID}/reject"),
    ("POST", f"/submissions/{SUBMISSION_ID}/publish"),
]


@pytest.fixture
def client(monkeypatch):
    # Isolerer testene fra udviklingsdatabasen og lokale adgangskoder.
    repository = InMemorySubmissionRepository()
    monkeypatch.setattr(main, "repository", repository)
    monkeypatch.setattr(main, "submit_product_data", SubmitProductData(repository))
    monkeypatch.setenv("REVIEW_USERNAME", USERNAME)
    monkeypatch.setenv("REVIEW_PASSWORD", PASSWORD)
    with TestClient(main.app) as api:
        yield api


# Alle beskyttede endpoints skal afvise adgang uden login.
@pytest.mark.parametrize("method,path", PROTECTED_ENDPOINTS)
def test_protected_endpoint_without_credentials(client, method, path):
    response = client.request(method, path)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"].startswith("Basic")


# Alle beskyttede endpoints skal afvise ugyldige loginoplysninger.
@pytest.mark.parametrize("method,path", PROTECTED_ENDPOINTS)
def test_protected_endpoint_with_invalid_credentials(client, method, path):
    response = client.request(method, path, auth=(USERNAME, "incorrect"))
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"].startswith("Basic")


def test_invalid_username(client):
    response = client.get("/submissions", auth=("unknown", PASSWORD))
    assert response.status_code == 401


def test_valid_credentials(client):
    response = client.get("/submissions", auth=(USERNAME, PASSWORD))
    assert response.status_code == 200
    assert response.json() == []


# Adgang skal afvises, hvis en konfigurationsværdi mangler.
@pytest.mark.parametrize("variable", ["REVIEW_USERNAME", "REVIEW_PASSWORD"])
@pytest.mark.parametrize("empty", [False, True])
def test_missing_security_configuration(client, monkeypatch, variable, empty):
    if empty:
        monkeypatch.setenv(variable, "")
    else:
        monkeypatch.delenv(variable, raising=False)
    response = client.get("/submissions", auth=(USERNAME, PASSWORD))
    assert response.status_code == 503


@pytest.mark.parametrize("path", ["/", "/health"])
def test_public_read_endpoint(client, path):
    response = client.get(path)
    assert response.status_code == 200


# Alle tre indsendelsesformater skal fortsat fungere uden login.
@pytest.mark.parametrize("path,payload", [
    ("/submissions", {
        "sku": "SEC-001", "product_name": "Test Mug", "supplier_id": "TEST",
        "category": "Kitchen", "material": "Ceramic", "weight_g": 350,
        "height_cm": 10, "width_cm": 8, "length_cm": 8,
    }),
    ("/submissions/ax", {
        "ItemId": "SEC-002", "ItemName": "Test Mug", "VendorId": "TEST",
        "ItemGroup": "Kitchen", "Material": "Ceramic", "NetWeight": 0.35,
        "Height": 10, "Width": 8, "Length": 8,
    }),
    ("/submissions/product-tool", {
        "sku": "SEC-003", "productName": "Test Mug", "supplierId": "TEST",
        "category": "Kitchen", "material": "Ceramic", "weightGrams": 350,
        "heightCm": 10, "widthCm": 8, "lengthCm": 8,
    }),
])
def test_public_submission_without_credentials(client, path, payload):
    response = client.post(path, json=payload)
    assert response.status_code == 201
    assert response.json()["status"] == "received"
