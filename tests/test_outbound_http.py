# Manuel smoke test af udgående HTTP-integration
# Kræver at begge mock-systemer kører lokalt

from uuid import uuid4

from domain.product_data import ProductData

from domain.product_integration_service import (
    IntegrationDestination
)

from infrastructure.integration.http_integration_adapter import (
    HTTPIntegrationAdapter
)


def main():

    # Opretter et unikt ID til test af begge systemer
    submission_id = str(uuid4())

    # Produktdata i vores interne domæneformat
    product_data = ProductData(
        sku="FT-14002",
        product_name="Integration Test Mug",
        supplier_id="SUP-001",
        category="Kitchen",
        material="Ceramic",
        weight_g=350,
        height_cm=10,
        width_cm=8,
        length_cm=8
    )

    adapter = HTTPIntegrationAdapter()

    print(f"Submission ID: {submission_id}")

    # Overfører produktdata til AX
    adapter.transfer(
        submission_id,
        product_data,
        IntegrationDestination.AX
    )

    print("AX: SUCCESS")

    # Overfører samme produktdata til Product Tool
    adapter.transfer(
        submission_id,
        product_data,
        IntegrationDestination.PRODUCT_TOOL
    )

    print("Product Tool: SUCCESS")

    print("\nBoth integrations completed successfully!")


if __name__ == "__main__":
    main()
