from dataclasses import FrozenInstanceError

import pytest

from domain.product_data import ProductData


def test_product_data_kan_ikke_aendres():
    # Arrange
    produkt = ProductData(
        sku="FT-1001",
        product_name="Kop",
        supplier_id="SUP-01",
        category="Køkken",
        material="Keramik",
        weight_g=250,
        height_cm=10,
        width_cm=8,
        length_cm=8,
    )

    # Act + Assert: forsøg på at ændre SKU skal afvises
    with pytest.raises(FrozenInstanceError):
        produkt.sku = "ÆNDRET"

    # SKU er uændret
    assert produkt.sku == "FT-1001"
