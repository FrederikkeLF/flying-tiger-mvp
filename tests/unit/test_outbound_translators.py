# Unit Tests af udgående Anti-Corruption Layer

from dataclasses import replace

import pytest

from domain.product_data import ProductData

from infrastructure.acl.ax_translator import AXTranslator
from infrastructure.acl.product_tool_translator import ProductToolTranslator

from infrastructure.acl.ax_outbound_translator import AXOutboundTranslator
from infrastructure.acl.product_tool_outbound_translator import ProductToolOutboundTranslator


# Fælles gyldige produktdata til testene
@pytest.fixture
def product_data():

    return ProductData(
        sku="FT-14001",
        product_name="Ceramic Mug",
        supplier_id="SUP-001",
        category="Kitchen",
        material="Ceramic",
        weight_g=350,
        height_cm=10,
        width_cm=8,
        length_cm=8
    )


# Kontrollerer oversættelse af alle felter til AX
def test_ax_translation(product_data):

    result = AXOutboundTranslator.translate(product_data)

    assert result == {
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


# Kontrollerer oversættelse af alle felter til Product Tool
def test_product_tool_translation(product_data):

    result = ProductToolOutboundTranslator.translate(product_data)

    assert result == {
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


# Kontrollerer konvertering af forskellige vægte
@pytest.mark.parametrize(
    "weight_g, expected_kg",
    [
        (100, 0.1),
        (350, 0.35),
        (1000, 1.0),
        (2500, 2.5)
    ]
)
def test_ax_weight_conversion(
    product_data,
    weight_g,
    expected_kg
):

    product = replace(
        product_data,
        weight_g=weight_g
    )

    result = AXOutboundTranslator.translate(product)

    assert result["NetWeight"] == pytest.approx(expected_kg)


# Round-trip Test: intern model -> AX -> intern model
def test_ax_round_trip(product_data):

    external_data = AXOutboundTranslator.translate(product_data)

    restored_data = AXTranslator.translate(external_data)

    assert restored_data == product_data


# Round-trip Test: intern model -> Product Tool -> intern model
def test_product_tool_round_trip(product_data):

    external_data = ProductToolOutboundTranslator.translate(
        product_data
    )

    restored_data = ProductToolTranslator.translate(
        external_data
    )

    assert restored_data == product_data


# Kontrollerer at begge translators afviser ugyldige data
@pytest.mark.parametrize(
    "translator",
    [
        AXOutboundTranslator,
        ProductToolOutboundTranslator
    ]
)
@pytest.mark.parametrize(
    "field, invalid_value",
    [
        ("sku", None),
        ("product_name", ""),
        ("supplier_id", None),
        ("category", None),
        ("material", None),
        ("weight_g", None),
        ("weight_g", 0),
        ("weight_g", -1),
        ("height_cm", 0),
        ("width_cm", -1),
        ("length_cm", None)
    ]
)
def test_invalid_product_data(
    product_data,
    translator,
    field,
    invalid_value
):

    invalid_product = replace(
        product_data,
        **{field: invalid_value}
    )

    with pytest.raises(ValueError):
        translator.translate(invalid_product)
