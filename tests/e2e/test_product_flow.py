import os
import time
from uuid import uuid4

import httpx
import pytest


# API-adressen kan konfigureres til forskellige miljøer
BASE_URL = os.getenv(
    "E2E_BASE_URL",
    "http://127.0.0.1:8001"
)


# Opretter en rigtig HTTP-klient
@pytest.fixture
def client():
    with httpx.Client(
        base_url=BASE_URL,
        timeout=10.0
    ) as api:
        yield api


# Opretter unikke syntetiske produktdata
@pytest.fixture
def product():
    return {
        "ItemId": f"E2E-{uuid4().hex[:12]}",
        "ItemName": "End-to-End Test Mug",
        "VendorId": "TEST-SUP",
        "ItemGroup": "Kitchen",
        "Material": "Ceramic",
        "NetWeight": 0.35,
        "Height": 10,
        "Width": 8,
        "Length": 8
    }


# Indsender produktdata gennem det faktiske API
def submit_product(client, product):
    response = client.post(
        "/submissions/ax",
        json=product
    )

    assert response.status_code == 201

    data = response.json()

    assert data["status"] == "received"

    return data["submission_id"]


# Afventer automatisk behandling i Event Worker
def wait_for_status(
    client,
    submission_id,
    expected_status,
    timeout=30
):
    deadline = time.monotonic() + timeout
    last_status = None

    while time.monotonic() < deadline:

        response = client.get(
            f"/submissions/{submission_id}"
        )

        assert response.status_code == 200

        data = response.json()
        last_status = data["status"]

        if last_status == expected_status:
            return data

        time.sleep(0.5)

    pytest.fail(
        f"Forventede status: {expected_status}. "
        f"Seneste status: {last_status}."
    )


# Kontrollerer at applikationen er tilgængelig
def test_api_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


# Tester fuldautomatisk behandling og publicering
def test_normal_product_flow(client, product):
    submission_id = submit_product(
        client, product
    )

    result = wait_for_status(
        client,
        submission_id,
        "published"
    )

    assert result["validation_errors"] == []
    assert result["anomaly_score"] < 0

    assert result["product_data"]["weight_g"] == 350


# Tester automatisk håndtering af mangelfulde data
def test_invalid_product_flow(client, product):
    product["Material"] = None

    submission_id = submit_product(
        client, product
    )

    result = wait_for_status(
        client,
        submission_id,
        "pending_review"
    )

    assert "Materiale mangler." in (
        result["validation_errors"]
    )

    assert result["anomaly_score"] is None

    # Obligatoriske valideringsfejl må ikke tilsidesættes
    response = client.post(
        f"/submissions/{submission_id}/approve"
    )

    assert response.status_code == 409


# Tester Human-in-the-loop og automatisk publicering
def test_anomaly_approval_flow(client, product):
    product["NetWeight"] = 15

    submission_id = submit_product(
        client, product
    )

    result = wait_for_status(
        client,
        submission_id,
        "pending_review"
    )

    assert result["validation_errors"] == []
    assert result["anomaly_score"] > 0

    response = client.post(
        f"/submissions/{submission_id}/approve"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "approved"

    result = wait_for_status(
        client,
        submission_id,
        "published"
    )

    assert result["anomaly_score"] > 0


# Tester manuel afvisning af en produktindsendelse
def test_rejection_flow(client, product):
    product["Material"] = None

    submission_id = submit_product(
        client, product
    )

    wait_for_status(
        client,
        submission_id,
        "pending_review"
    )

    response = client.post(
        f"/submissions/{submission_id}/reject"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"

    response = client.post(
        f"/submissions/{submission_id}/publish"
    )

    assert response.status_code == 409

    response = client.get(
        f"/submissions/{submission_id}"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
