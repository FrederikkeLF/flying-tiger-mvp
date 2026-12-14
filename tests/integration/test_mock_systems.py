# Automatiserede integrationstests af AX og Product Tool

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from mock_systems import ax_api, product_tool_api


# Testdata i de to forskellige systemformater
AX_PRODUCT = {
    "ItemId": "FT-14001",
    "ItemName": "Ceramic Mug",
    "VendorId": "SUP-001",
    "ItemGroup": "Kitchen",
    "Material": "Ceramic",
    "NetWeight": 0.35,
    "Height": 10,
    "Width": 8,
    "Length": 8
}

PRODUCT_TOOL_PRODUCT = {
    "sku": "FT-14001",
    "productName": "Ceramic Mug",
    "supplierId": "SUP-001",
    "category": "Kitchen",
    "material": "Ceramic",
    "weightGrams": 350,
    "heightCm": 10,
    "widthCm": 8,
    "lengthCm": 8
}


# Afvikler alle tests mod begge destinationssystemer
# Hver test får sin egen midlertidige SQLite-database
@pytest.fixture(params=["AX", "Product Tool"])
def system(request, tmp_path, monkeypatch):

    if request.param == "AX":
        module = ax_api
        product = AX_PRODUCT.copy()
        weight_field = "NetWeight"

    else:
        module = product_tool_api
        product = PRODUCT_TOOL_PRODUCT.copy()
        weight_field = "weightGrams"

    monkeypatch.setattr(
        module,
        "DB_PATH",
        tmp_path / "test.db"
    )

    with TestClient(module.app) as client:
        yield client, product, weight_field, module


# Test af API og databaseadgang
def test_health(system):

    client, _, _, _ = system

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


# Test af registrering
def test_register_product(system):

    client, product, _, _ = system
    submission_id = str(uuid4())

    response = client.put(
        f"/products/{submission_id}",
        json=product
    )

    assert response.status_code == 200
    assert response.json()["status"] == "succeeded"
    assert response.json()["submission_id"] == submission_id


# Test af hentning og korrekt dataformat
def test_get_product(system):

    client, product, _, _ = system
    submission_id = str(uuid4())

    response = client.put(
        f"/products/{submission_id}",
        json=product
    )

    assert response.status_code == 200

    response = client.get(
        f"/products/{submission_id}"
    )

    assert response.status_code == 200
    assert response.json()["product_data"] == product


# Test af gentagne identiske overførsler
def test_idempotency(system):

    client, product, _, _ = system
    submission_id = str(uuid4())

    for _ in range(3):

        response = client.put(
            f"/products/{submission_id}",
            json=product
        )

        assert response.status_code == 200

    response = client.get("/products")

    assert response.status_code == 200

    products = response.json()

    assert len(products) == 1
    assert products[0]["submission_id"] == submission_id


# Test af beskyttelse mod modstridende data
def test_conflicting_product_data(system):

    client, product, weight_field, _ = system
    submission_id = str(uuid4())

    response = client.put(
        f"/products/{submission_id}",
        json=product
    )

    assert response.status_code == 200

    changed_product = product.copy()
    changed_product[weight_field] *= 2

    response = client.put(
        f"/products/{submission_id}",
        json=changed_product
    )

    assert response.status_code == 409

    response = client.get(
        f"/products/{submission_id}"
    )

    assert response.status_code == 200
    assert response.json()["product_data"] == product


# Test af ukendt produktindsendelse
def test_unknown_product(system):

    client, _, _, _ = system

    response = client.get(
        f"/products/{uuid4()}"
    )

    assert response.status_code == 404


# Test af mangelfulde produktdata
def test_missing_required_field(system):

    client, product, weight_field, _ = system

    del product[weight_field]

    response = client.put(
        f"/products/{uuid4()}",
        json=product
    )

    assert response.status_code == 422


# Test af ugyldig vægt
@pytest.mark.parametrize("weight", [0, -1])
def test_invalid_weight(system, weight):

    client, product, weight_field, _ = system

    product[weight_field] = weight

    response = client.put(
        f"/products/{uuid4()}",
        json=product
    )

    assert response.status_code == 422


# Test af permanent lagring på tværs af API-klienter
def test_persistence(system):

    client, product, _, module = system
    submission_id = str(uuid4())

    response = client.put(
        f"/products/{submission_id}",
        json=product
    )

    assert response.status_code == 200

    with TestClient(module.app) as new_client:

        response = new_client.get(
            f"/products/{submission_id}"
        )

        assert response.status_code == 200
        assert response.json()["product_data"] == product
