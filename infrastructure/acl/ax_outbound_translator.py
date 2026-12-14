# Oversætter interne produktdata til det simulerede AX-format

from domain.product_data import ProductData
from domain.validation_service import ValidationService


class AXOutboundTranslator:

    @staticmethod
    def translate(product_data: ProductData) -> dict:

        # Mangelfulde produktdata må ikke overføres
        errors = ValidationService().validate(product_data)

        if errors:
            raise ValueError(
                "Invalid product data cannot be transferred to AX"
            )

        # Sikrer at vægten er tilgængelig før konvertering
        weight_g = product_data.weight_g

        if weight_g is None:
            raise ValueError("Product weight is missing")

        # Konverterer domænets gram til AX's kilogram
        return {
            "ItemId": product_data.sku,
            "ItemName": product_data.product_name,
            "VendorId": product_data.supplier_id,
            "ItemGroup": product_data.category,
            "Material": product_data.material,
            "NetWeight": weight_g / 1000,
            "Height": product_data.height_cm,
            "Width": product_data.width_cm,
            "Length": product_data.length_cm
        }
