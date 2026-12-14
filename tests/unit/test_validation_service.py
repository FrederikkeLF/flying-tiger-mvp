from dataclasses import replace

import pytest

from domain.product_data import ProductData
from domain.validation_service import ValidationService


# Opretter et gyldigt produkt til brug i testene
@pytest.fixture
def valid_product():
    return ProductData(
        sku="FT-UNIT-001",
        product_name="Test Mug",
        supplier_id="SUP-001",
        category="Kitchen",
        material="Ceramic",
        weight_g=350,
        height_cm=10,
        width_cm=8,
        length_cm=8
    )


# Kontrollerer, at gyldige produktdata accepteres
def test_valid_product(valid_product):
    assert ValidationService.validate(valid_product) == []


# Tester manglende obligatoriske tekstfelter
@pytest.mark.parametrize("field, expected_error", [
    ("sku", "SKU mangler."),
    ("product_name", "Produktnavn mangler."),
    ("supplier_id", "Leverandør-ID mangler."),
    ("category", "Kategori mangler."),
    ("material", "Materiale mangler.")
])
def test_missing_text_fields(
    valid_product, field, expected_error
):
    product = replace(valid_product, **{field: None})

    assert ValidationService.validate(product) == [
        expected_error
    ]


# Kontrollerer tomme tekstfelter
@pytest.mark.parametrize("value", ["", "   "])
def test_empty_text_fields(valid_product, value):
    product = replace(valid_product, sku=value)

    assert ValidationService.validate(product) == [
        "SKU mangler."
    ]


# Tester manglende numeriske attributter
@pytest.mark.parametrize("field, expected_error", [
    ("weight_g", "Vægt mangler."),
    ("height_cm", "Højde mangler."),
    ("width_cm", "Bredde mangler."),
    ("length_cm", "Længde mangler.")
])
def test_missing_numeric_fields(
    valid_product, field, expected_error
):
    product = replace(valid_product, **{field: None})

    assert ValidationService.validate(product) == [
        expected_error
    ]


# Tester ugyldige numeriske værdier
@pytest.mark.parametrize("field, label", [
    ("weight_g", "Vægt"),
    ("height_cm", "Højde"),
    ("width_cm", "Bredde"),
    ("length_cm", "Længde")
])
@pytest.mark.parametrize("value", [
    0, -1, float("inf"), float("-inf"), float("nan")
])
def test_invalid_numeric_values(
    valid_product, field, label, value
):
    product = replace(valid_product, **{field: value})

    assert ValidationService.validate(product) == [
        f"{label} skal være et positivt tal."
    ]


# Kontrollerer registrering af flere samtidige fejl
def test_multiple_validation_errors(valid_product):
    product = replace(
        valid_product,
        material=None,
        weight_g=-350,
        height_cm=0
    )

    assert ValidationService.validate(product) == [
        "Materiale mangler.",
        "Vægt skal være et positivt tal.",
        "Højde skal være et positivt tal."
    ]


# Kontrollerer et produkt uden nogen oplysninger
def test_completely_empty_product():
    product = ProductData()

    errors = ValidationService.validate(product)

    assert len(errors) == 9
