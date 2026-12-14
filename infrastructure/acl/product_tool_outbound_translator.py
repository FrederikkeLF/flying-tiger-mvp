# Oversætter interne produktdata til Product Tool-format

from domain.product_data import ProductData
from domain.validation_service import ValidationService


class ProductToolOutboundTranslator:

    @staticmethod
    def translate(product_data: ProductData) -> dict:

        # Mangelfulde produktdata må ikke overføres
        errors = ValidationService().validate(product_data)

        if errors:
            raise ValueError(
                "Invalid product data cannot be transferred to Product Tool"
            )

        # Product Tool anvender gram og centimeter
        return {
            "sku": product_data.sku,
            "productName": product_data.product_name,
            "supplierId": product_data.supplier_id,
            "category": product_data.category,
            "material": product_data.material,
            "weightGrams": product_data.weight_g,
            "heightCm": product_data.height_cm,
            "widthCm": product_data.width_cm,
            "lengthCm": product_data.length_cm
        }
