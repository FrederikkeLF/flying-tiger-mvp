from domain.product_data import ProductData
from domain.validation_service import ValidationService


def test_gyldigt_produkt_giver_ingen_fejl():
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

    # Act
    fejl = ValidationService.validate(produkt)

    # Assert
    assert fejl == []

def test_manglende_sku_giver_fejl():
    # Arrange
    produkt = ProductData(
        sku=None,
        product_name="Kop",
        supplier_id="SUP-01",
        category="Køkken",
        material="Keramik",
        weight_g=250,
        height_cm=10,
        width_cm=8,
        length_cm=8,
    )

    # Act
    fejl = ValidationService.validate(produkt)

    # Assert
    assert "SKU mangler." in fejl


def test_vaegt_nul_giver_fejl():
    # Arrange
    produkt = ProductData(
        sku="FT-1001",
        product_name="Kop",
        supplier_id="SUP-01",
        category="Køkken",
        material="Keramik",
        weight_g=0,
        height_cm=10,
        width_cm=8,
        length_cm=8,
    )

    # Act
    fejl = ValidationService.validate(produkt)

    # Assert
    assert "Vægt skal være et positivt tal." in fejl
