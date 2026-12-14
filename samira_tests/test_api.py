from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_health_endpoint_svarer():
    # Act: send en GET-forespørgsel til /health
    svar = client.get("/health")

    # Assert: API'et svarer OK
    assert svar.status_code == 200
    assert svar.json() == {"status": "healthy"}


def test_review_koe_kraever_login():
    # Act: forsøg at hente review-køen uden login
    svar = client.get("/submissions")

    # Assert: adgang nægtes (401 Unauthorized)
    assert svar.status_code == 401
