# Importerer domænets Value Object
from domain.product_data import ProductData


# AXTranslator er en del af vores Anti-Corruption Layer.
#
# Formålet er at oversætte produktdata fra AX til vores
# interne domænemodel i Product Data Quality.
#
# Domænet beskyttes dermed mod afhængigheder til
# eksterne systemers feltnavne og datastrukturer.
class AXTranslator:

    @staticmethod
    def translate(ax_data: dict) -> ProductData:

        # Henter produktets vægt fra AX.
        # I vores simulerede AX-format angives vægten i kilogram.
        weight_kg = ax_data.get("NetWeight")

        # Konverterer kilogram til gram, som anvendes
        # i vores interne domænemodel.
        weight_g = (
            weight_kg * 1000
            if weight_kg is not None
            else None
        )

        # Oversætter AX-felter til vores interne Ubiquitous Language.
        # Manglende oplysninger bevares som None, så de senere
        # kan identificeres gennem domænets valideringsregler.
        return ProductData(
            sku=ax_data.get("ItemId"),
            product_name=ax_data.get("ItemName"),
            supplier_id=ax_data.get("VendorId"),
            category=ax_data.get("ItemGroup"),
            material=ax_data.get("Material"),
            weight_g=weight_g,
            height_cm=ax_data.get("Height"),
            width_cm=ax_data.get("Width"),
            length_cm=ax_data.get("Length")
        )