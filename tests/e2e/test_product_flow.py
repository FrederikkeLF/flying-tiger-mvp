import os
import time
from uuid import uuid4
from dotenv import load_dotenv

import httpx
import pytest

# Indlæser lokale miljøvariabler uden at overskrive CI-konfigurationen.
load_dotenv()

# API-adresser kan konfigureres til udvikling, CI og staging
BASE_URL = os.getenv("E2E_BASE_URL", "http://127.0.0.1:8001")
AX_URL = os.getenv("E2E_AX_URL", "http://127.0.0.1:8004")
PRODUCT_TOOL_URL = os.getenv(
    "E2E_PRODUCT_TOOL_URL", "http://127.0.0.1:8005"
)


@pytest.fixture
def client():
    # Indlæser medarbejderens loginoplysninger.
    username = os.environ["REVIEW_USERNAME"]
    password = os.environ["REVIEW_PASSWORD"]

    # Autentificerer testklienten ved API-kald.
    with httpx.Client(
        base_url=BASE_URL,
        timeout=10.0,
        auth=(username, password)
    ) as api:
        yield api


@pytest.fixture
def destinations():
    with httpx.Client(base_url=AX_URL, timeout=10.0) as ax:
        with httpx.Client(base_url=PRODUCT_TOOL_URL, timeout=10.0) as pt:
            yield ax, pt


# Unikke syntetiske produktdata i AX-format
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


def submit_product(client, product):
    response = client.post("/submissions/ax", json=product)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "received"
    return data["submission_id"]


# Afventer automatisk behandling i Event Worker
def wait_for_status(client, submission_id, expected_status, timeout=30):
    deadline = time.monotonic() + timeout
    last_status = None
    while time.monotonic() < deadline:
        response = client.get(f"/submissions/{submission_id}")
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


# Publiceret betyder ikke nødvendigvis leveret endnu.
# Afventer derfor den faktiske registrering i destinationssystemet.
def wait_for_registration(client, submission_id, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/products/{submission_id}")
        if response.status_code == 200:
            data = response.json()
            assert data["submission_id"] == submission_id
            assert data["registered_at"]
            return data["product_data"]
        assert response.status_code == 404, response.text
        time.sleep(0.5)
    pytest.fail(f"Ingen registrering i {client.base_url}: {submission_id}")


# Verificerer alle ni attributter i begge eksterne formater.
def assert_transferred(destinations, submission_id, product):
    ax, pt = destinations
    assert wait_for_registration(ax, submission_id) == product
    assert wait_for_registration(pt, submission_id) == {
        "sku": product["ItemId"],
        "productName": product["ItemName"],
        "supplierId": product["VendorId"],
        "category": product["ItemGroup"],
        "material": product["Material"],
        "weightGrams": product["NetWeight"] * 1000,
        "heightCm": product["Height"],
        "widthCm": product["Width"],
        "lengthCm": product["Length"]
    }


# Observerer fravær af registrering over flere worker-runder.
# En enkelt 404 er ikke tilstrækkelig i et asynkront system.
def assert_not_transferred(destinations, submission_id, duration=5):
    deadline = time.monotonic() + duration
    while True:
        for destination in destinations:
            response = destination.get(f"/products/{submission_id}")
            assert response.status_code == 404, response.text
        if time.monotonic() >= deadline:
            return
        time.sleep(0.5)


# Kontrollerer alle tre API'er
def test_api_health(client, destinations):
    for api in (client, *destinations):
        response = api.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"


def test_normal_product_flow(client, product, destinations):
    submission_id = submit_product(client, product)
    result = wait_for_status(client, submission_id, "published")
    assert result["validation_errors"] == []
    assert result["anomaly_score"] < 0
    assert result["product_data"]["weight_g"] == 350
    assert_transferred(destinations, submission_id, product)


def test_invalid_product_flow(client, product, destinations):
    product["Material"] = None
    submission_id = submit_product(client, product)
    result = wait_for_status(client, submission_id, "pending_review")
    assert "Materiale mangler." in result["validation_errors"]
    assert result["anomaly_score"] is None
    response = client.post(f"/submissions/{submission_id}/approve")
    assert response.status_code == 409
    assert_not_transferred(destinations, submission_id)


def test_anomaly_approval_flow(client, product, destinations):
    product["NetWeight"] = 15
    submission_id = submit_product(client, product)
    result = wait_for_status(client, submission_id, "pending_review")
    assert result["validation_errors"] == []
    assert result["anomaly_score"] > 0
    assert_not_transferred(destinations, submission_id)
    response = client.post(f"/submissions/{submission_id}/approve")
    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    result = wait_for_status(client, submission_id, "published")
    assert result["anomaly_score"] > 0
    assert_transferred(destinations, submission_id, product)


def test_rejection_flow(client, product, destinations):
    product["Material"] = None
    submission_id = submit_product(client, product)
    wait_for_status(client, submission_id, "pending_review")
    response = client.post(f"/submissions/{submission_id}/reject")
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    response = client.post(f"/submissions/{submission_id}/publish")
    assert response.status_code == 409
    response = client.get(f"/submissions/{submission_id}")
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert_not_transferred(destinations, submission_id)
