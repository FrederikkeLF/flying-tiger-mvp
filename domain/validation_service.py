# Importerer produktdata og funktionalitet til kontrol af tal
from domain.product_data import ProductData
from math import isfinite


# ValidationService fungerer som en Domain Service i Tactical DDD.
# Den indeholder forretningsregler for kvalitetssikring af produktdata.
#
# Servicen er uafhængig af API, database og eksterne systemer.
class ValidationService:

    @staticmethod
    def validate(product_data: ProductData) -> list[str]:

        # Opretter en liste til identificerede valideringsfejl
        errors: list[str] = []

        # Definerer obligatoriske tekstbaserede produktattributter
        required_fields = {
            "SKU": product_data.sku,
            "Produktnavn": product_data.product_name,
            "Leverandør-ID": product_data.supplier_id,
            "Kategori": product_data.category,
            "Materiale": product_data.material
        }

        # Kontrollerer, om obligatoriske oplysninger mangler
        for field, value in required_fields.items():
            if value is None or not value.strip():
                errors.append(f"{field} mangler.")

        # Definerer de numeriske produktattributter
        numeric_fields = {
            "Vægt": product_data.weight_g,
            "Højde": product_data.height_cm,
            "Bredde": product_data.width_cm,
            "Længde": product_data.length_cm
        }

        # Kontrollerer, at numeriske værdier findes,
        # er endelige tal og er større end nul
        for field, value in numeric_fields.items():
            if value is None:
                errors.append(f"{field} mangler.")
            elif not isfinite(value) or value <= 0:
                errors.append(f"{field} skal være et positivt tal.")

        # Returnerer alle identificerede valideringsfejl.
        # En tom liste betyder, at alle disse regler er opfyldt.
        return errors