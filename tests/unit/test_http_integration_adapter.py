# Unit tests af HTTP Integration Adapter
# Netværkskommunikation simuleres, så testene kan køre isoleret i CI.

import json
from dataclasses import replace
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError
from uuid import uuid4
from email.message import Message

import pytest

from domain.product_data import ProductData
from domain.product_integration_service import IntegrationDestination
from infrastructure.integration.http_integration_adapter import (
    HTTPIntegrationAdapter,
    IntegrationError,
)

PATCH_PATH = "infrastructure.integration.http_integration_adapter.urlopen"


@pytest.fixture
def product_data():
    return ProductData(
        sku="FT-14002",
        product_name="Integration Test Mug",
        supplier_id="SUP-001",
        category="Kitchen",
        material="Ceramic",
        weight_g=350,
        height_cm=10,
        width_cm=8,
        length_cm=8,
    )


@pytest.fixture
def adapter():
    return HTTPIntegrationAdapter(
        ax_url="http://ax-mock:8004",
        product_tool_url="http://product-tool-mock:8005",
        timeout=5.0,
    )


def mock_response(mock_open, payload, status=200):
    # Simulerer HTTP-responsens context manager
    response = MagicMock()
    response.status = status
    response.read.return_value = json.dumps(payload).encode("utf-8")
    mock_open.return_value.__enter__.return_value = response
    return response


@pytest.mark.parametrize(
    "destination, base_url, weight_field, expected_weight",
    [
        (IntegrationDestination.AX, "http://ax-mock:8004", "NetWeight", 0.35),
        (IntegrationDestination.PRODUCT_TOOL, "http://product-tool-mock:8005", "weightGrams", 350),
    ],
)
def test_successful_transfer(adapter, product_data, destination, base_url, weight_field, expected_weight):
    submission_id = str(uuid4())
    with patch(PATCH_PATH) as mock_open:
        mock_response(mock_open, {"submission_id": submission_id, "status": "succeeded"})
        adapter.transfer(submission_id, product_data, destination)
        mock_open.assert_called_once()
        request = mock_open.call_args.args[0]
        assert request.full_url == f"{base_url}/products/{submission_id}"
        assert request.get_method() == "PUT"
        assert request.get_header("Content-type") == "application/json"
        assert request.get_header("Accept") == "application/json"
        assert request.data is not None
        assert json.loads(request.data)[weight_field] == expected_weight
        assert mock_open.call_args.kwargs["timeout"] == 5.0


@pytest.mark.parametrize("status", [400, 409, 422, 500, 503])
def test_http_error(adapter, product_data, status):
    with patch(PATCH_PATH) as mock_open:
        mock_open.side_effect = HTTPError("http://ax-mock:8004", status, "Test error", Message(), None)
        with pytest.raises(IntegrationError, match=f"HTTP {status}"):
            adapter.transfer(str(uuid4()), product_data, IntegrationDestination.AX)
        mock_open.assert_called_once()


@pytest.mark.parametrize("error", [URLError("Connection refused"), TimeoutError("Timeout"), OSError("Network unavailable")])
def test_connection_error(adapter, product_data, error):
    with patch(PATCH_PATH, side_effect=error) as mock_open:
        with pytest.raises(IntegrationError, match="Connection failed"):
            adapter.transfer(str(uuid4()), product_data, IntegrationDestination.AX)
        mock_open.assert_called_once()


@pytest.mark.parametrize("case", ["wrong_id", "wrong_status", "missing_id", "not_object"])
def test_invalid_confirmation(adapter, product_data, case):
    submission_id = str(uuid4())
    payload = {"submission_id": submission_id, "status": "succeeded"}
    if case == "wrong_id":
        payload["submission_id"] = str(uuid4())
    elif case == "wrong_status":
        payload["status"] = "failed"
    elif case == "missing_id":
        del payload["submission_id"]
    with patch(PATCH_PATH) as mock_open:
        mock_response(mock_open, [] if case == "not_object" else payload)
        with pytest.raises(IntegrationError, match="Invalid registration confirmation"):
            adapter.transfer(submission_id, product_data, IntegrationDestination.AX)


@pytest.mark.parametrize("body", [b"not json", b"\xff"])
def test_invalid_response_body(adapter, product_data, body):
    with patch(PATCH_PATH) as mock_open:
        response = mock_response(mock_open, {})
        response.read.return_value = body
        with pytest.raises(IntegrationError, match="Invalid API response"):
            adapter.transfer(str(uuid4()), product_data, IntegrationDestination.AX)


def test_unexpected_status(adapter, product_data):
    with patch(PATCH_PATH) as mock_open:
        mock_response(mock_open, {}, status=201)
        with pytest.raises(IntegrationError, match="Unexpected HTTP status 201"):
            adapter.transfer(str(uuid4()), product_data, IntegrationDestination.AX)


def test_invalid_submission_id(adapter, product_data):
    with patch(PATCH_PATH) as mock_open:
        with pytest.raises(ValueError):
            adapter.transfer("invalid-id", product_data, IntegrationDestination.AX)
        mock_open.assert_not_called()


def test_invalid_product_data(adapter, product_data):
    with patch(PATCH_PATH) as mock_open:
        with pytest.raises(ValueError):
            adapter.transfer(str(uuid4()), replace(product_data, weight_g=None), IntegrationDestination.AX)
        mock_open.assert_not_called()


def test_environment_configuration(monkeypatch):
    monkeypatch.setenv("AX_API_URL", "http://ax-test:8004/")
    monkeypatch.setenv("PRODUCT_TOOL_API_URL", "http://pt-test:8005/")
    adapter = HTTPIntegrationAdapter()
    assert adapter.ax_url == "http://ax-test:8004"
    assert adapter.product_tool_url == "http://pt-test:8005"

# Kontrollerer at usikre URL-protokoller afvises
@pytest.mark.parametrize(
    "invalid_url",
    [
        "file:///etc/passwd",
        "ftp://example.com",
        "http://",
        "invalid-url"
    ]
)
@pytest.mark.parametrize(
    "destination",
    ["ax_url", "product_tool_url"]
)
def test_invalid_integration_url(invalid_url, destination):

    ax_url = "http://127.0.0.1:8004"
    product_tool_url = "http://127.0.0.1:8005"

    if destination == "ax_url":
        ax_url = invalid_url
    else:
        product_tool_url = invalid_url

    with pytest.raises(
        ValueError,
        match="Integration URL must use HTTP or HTTPS"
    ):
        HTTPIntegrationAdapter(
            ax_url=ax_url,
            product_tool_url=product_tool_url
        )
