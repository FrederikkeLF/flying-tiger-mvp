from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient

from domain.anomaly_detection_service import (
    AnomalyDetectionService,
    AnomalyAssessment
)

from infrastructure.in_memory_submission_repository import (
    InMemorySubmissionRepository
)

from application.submit_product_data import SubmitProductData
from application.assess_product_anomaly import AssessProductAnomaly
from application.approve_product_submission import ApproveProductSubmission
from application.reject_product_submission import RejectProductSubmission
from application.publish_product_data import PublishProductData


# Erstatter den konkrete ML-adapter ved import af API'et,
# så testene ikke afhænger af den trænede model
with patch(
    "infrastructure.ml.isolation_forest_adapter.IsolationForestAdapter"
):
    import main


# Opretter et isoleret API-testmiljø til hver test
@pytest.fixture
def client(monkeypatch):
    repository = InMemorySubmissionRepository()

    anomaly_service = Mock(spec=AnomalyDetectionService)

    anomaly_service.assess.return_value = AnomalyAssessment(
        anomaly_score=-0.12,
        is_anomaly=False
    )

    # Erstatter API'ets konkrete afhængigheder
    monkeypatch.setattr(main, "repository", repository)

    monkeypatch.setattr(
        main,
        "submit_product_data",
        SubmitProductData(repository)
    )

    monkeypatch.setattr(
        main,
        "assess_product_anomaly_service",
        AssessProductAnomaly(repository, anomaly_service)
    )

    monkeypatch.setattr(
        main,
        "approve_product_submission",
        ApproveProductSubmission(repository)
    )

    monkeypatch.setattr(
        main,
        "reject_product_submission",
        RejectProductSubmission(repository)
    )

    monkeypatch.setattr(
        main,
        "publish_product_data",
        PublishProductData(repository)
    )

    # Konfigurerer fiktive loginoplysninger til testmiljøet.
    monkeypatch.setenv("REVIEW_USERNAME", "test_employee")
    monkeypatch.setenv("REVIEW_PASSWORD", "test_password")

    # Autentificerer testklienten som medarbejder.
    with TestClient(main.app) as test_client:
        test_client.auth = ("test_employee", "test_password")
        yield test_client, anomaly_service

# Opretter gyldige produktdata
@pytest.fixture
def product():
    return {
        "sku": "FT-API-001",
        "product_name": "Test Mug",
        "supplier_id": "SUP-001",
        "category": "Kitchen",
        "material": "Ceramic",
        "weight_g": 350,
        "height_cm": 10,
        "width_cm": 8,
        "length_cm": 8
    }


# Kontrollerer API'ets root-endpoint
def test_root(client):
    api, _ = client

    response = api.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "running"


# Kontrollerer API'ets health-endpoint
def test_health(client):
    api, _ = client

    response = api.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


# Kontrollerer produktindsendelse
def test_create_submission(client, product):
    api, _ = client

    response = api.post("/submissions", json=product)

    assert response.status_code == 201

    data = response.json()

    assert data["submission_id"]
    assert data["status"] == "received"
    assert data["product_data"] == product
    assert data["validation_errors"] == []
    assert data["anomaly_score"] is None


# Kontrollerer hentning af en produktindsendelse
def test_get_submission(client, product):
    api, _ = client

    created = api.post(
        "/submissions", json=product
    ).json()

    response = api.get(
        f"/submissions/{created['submission_id']}"
    )

    assert response.status_code == 200
    assert response.json() == created


# Kontrollerer hentning af alle indsendelser
def test_get_all_submissions(client, product):
    api, _ = client

    api.post("/submissions", json=product)
    api.post("/submissions", json=product)

    response = api.get("/submissions")

    assert response.status_code == 200
    assert len(response.json()) == 2


# Kontrollerer oversættelse af AX-data
def test_ax_translation(client):
    api, _ = client

    response = api.post("/submissions/ax", json={
        "ItemId": "FT-AX-001",
        "ItemName": "AX Mug",
        "VendorId": "SUP-001",
        "ItemGroup": "Kitchen",
        "Material": "Ceramic",
        "NetWeight": 0.35,
        "Height": 10,
        "Width": 8,
        "Length": 8
    })

    assert response.status_code == 201

    data = response.json()["product_data"]

    assert data["sku"] == "FT-AX-001"
    assert data["weight_g"] == 350
    assert data["product_name"] == "AX Mug"
    assert data["supplier_id"] == "SUP-001"


# Kontrollerer oversættelse af Product Tool-data
def test_product_tool_translation(client):
    api, _ = client

    response = api.post(
        "/submissions/product-tool",
        json={
            "sku": "FT-PT-001",
            "productName": "Product Tool Mug",
            "supplierId": "SUP-001",
            "category": "Kitchen",
            "material": "Ceramic",
            "weightGrams": 350,
            "heightCm": 10,
            "widthCm": 8,
            "lengthCm": 8
        }
    )

    assert response.status_code == 201

    data = response.json()["product_data"]

    assert data["sku"] == "FT-PT-001"
    assert data["weight_g"] == 350
    assert data["product_name"] == "Product Tool Mug"


# Kontrollerer teknisk ugyldige datatyper
@pytest.mark.parametrize("endpoint, payload", [
    ("/submissions", {"weight_g": "invalid"}),
    ("/submissions/ax", {"NetWeight": "invalid"}),
    ("/submissions/product-tool", {"weightGrams": "invalid"})
])
def test_invalid_request(client, endpoint, payload):
    api, _ = client

    response = api.post(endpoint, json=payload)

    assert response.status_code == 422


# Kontrollerer regelbaseret validering
def test_incomplete_product(client, product):
    api, anomaly_service = client

    product["material"] = None

    created = api.post(
        "/submissions", json=product
    ).json()

    submission_id = created["submission_id"]

    response = api.post(
        f"/submissions/{submission_id}/validate"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "pending_review"
    assert "Materiale mangler." in (
        response.json()["validation_errors"]
    )

    response = api.post(
        f"/submissions/{submission_id}/assess-anomaly"
    )

    assert response.status_code == 409
    anomaly_service.assess.assert_not_called()


# Kontrollerer det normale behandlingsflow
# gennem API'ets manuelle behandlingsendpoints
def test_normal_product_flow(client, product):
    api, _ = client

    created = api.post(
        "/submissions", json=product
    ).json()

    base = f"/submissions/{created['submission_id']}"

    response = api.post(f"{base}/validate")
    assert response.status_code == 200
    assert response.json()["status"] == "validating"

    response = api.post(f"{base}/assess-anomaly")
    assert response.status_code == 200
    assert response.json()["status"] == "approved"

    response = api.post(f"{base}/publish")
    assert response.status_code == 200
    assert response.json()["status"] == "published"

    response = api.get(base)
    assert response.json()["status"] == "published"


# Kontrollerer Human-in-the-loop
def test_manual_approval(client, product):
    api, anomaly_service = client

    anomaly_service.assess.return_value = AnomalyAssessment(
        anomaly_score=0.25,
        is_anomaly=True
    )

    created = api.post(
        "/submissions", json=product
    ).json()

    base = f"/submissions/{created['submission_id']}"

    api.post(f"{base}/validate")

    response = api.post(f"{base}/assess-anomaly")

    assert response.status_code == 200
    assert response.json()["status"] == "pending_review"

    response = api.post(f"{base}/approve")

    assert response.status_code == 200
    assert response.json()["status"] == "approved"

    response = api.post(f"{base}/publish")

    assert response.status_code == 200
    assert response.json()["status"] == "published"


# Kontrollerer manuel afvisning
def test_rejection(client, product):
    api, _ = client

    product["material"] = None

    created = api.post(
        "/submissions", json=product
    ).json()

    base = f"/submissions/{created['submission_id']}"

    api.post(f"{base}/validate")

    response = api.post(f"{base}/reject")

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"

    response = api.post(f"{base}/publish")

    assert response.status_code == 409


# Kontrollerer ukendte Submission IDs
def test_unknown_submission(client):
    api, _ = client

    response = api.get("/submissions/unknown-id")

    assert response.status_code == 404


# Kontrollerer ukendte IDs ved behandlingsforsøg
@pytest.mark.parametrize("action", [
    "validate",
    "assess-anomaly",
    "approve",
    "reject",
    "publish"
])
def test_unknown_submission_action(client, action):
    api, _ = client

    response = api.post(
        f"/submissions/unknown-id/{action}"
    )

    assert response.status_code == 404


# Kontrollerer ulovlige handlinger
@pytest.mark.parametrize("action", [
    "assess-anomaly",
    "approve",
    "reject",
    "publish"
])
def test_invalid_status_transition(
    client, product, action
):
    api, _ = client

    created = api.post(
        "/submissions", json=product
    ).json()

    base = f"/submissions/{created['submission_id']}"

    response = api.post(f"{base}/{action}")

    assert response.status_code == 409
    assert api.get(base).json()["status"] == "received"

# Kontrollerer filtrering af produktindsendelser efter status.
def test_filter_submissions_by_status(client, product):
    api, _ = client

    # Opretter en indsendelse med status received.
    received = api.post(
        "/submissions", json=product
    ).json()

    # Opretter en mangelfuld indsendelse.
    incomplete = {**product, "material": None}

    pending = api.post(
        "/submissions", json=incomplete
    ).json()

    # Sender den mangelfulde indsendelse til manuel gennemgang.
    response = api.post(
        f"/submissions/{pending['submission_id']}/validate"
    )
    assert response.status_code == 200
    assert response.json()["status"] == "pending_review"

    # Kontrollerer review-køen.
    response = api.get(
        "/submissions", params={"status": "pending_review"}
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["submission_id"] == pending["submission_id"]
    assert response.json()[0]["status"] == "pending_review"

    # Kontrollerer filtrering efter received.
    response = api.get(
        "/submissions", params={"status": "received"}
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["submission_id"] == received["submission_id"]


# Kontrollerer filtrering uden matchende indsendelser.
def test_filter_submissions_without_matches(client, product):
    api, _ = client

    api.post("/submissions", json=product)

    response = api.get(
        "/submissions", params={"status": "published"}
    )

    assert response.status_code == 200
    assert response.json() == []


# Kontrollerer afvisning af en ugyldig statusparameter.
def test_filter_submissions_invalid_status(client):
    api, _ = client

    response = api.get(
        "/submissions", params={"status": "invalid"}
    )

    assert response.status_code == 422