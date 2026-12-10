# Importerer domænets Value Object
from domain.product_data import ProductData


# ProductToolTranslator er en del af vores Anti-Corruption Layer.
#
# Formålet er at oversætte produktdata fra Product Tool
# til vores interne domænemodel i Product Data Quality.
#
# Dermed kan domænet anvende samme forretningslogik,
# uanset hvilket eksternt system oplysningerne kommer fra.
class ProductToolTranslator:

    @staticmethod
    def translate(product_tool_data: dict) -> ProductData:

        # Oversætter Product Tools feltnavne til
        # vores interne Ubiquitous Language.
        #
        # I vores simulerede Product Tool-format angives
        # vægt allerede i gram og dimensioner i centimeter.
        # Derfor er konvertering af måleenheder ikke nødvendig.

        # Manglende oplysninger bevares som None,
        # så domænets valideringsregler senere kan
        # identificere mangelfulde produktdata.
        return ProductData(
            sku=product_tool_data.get("sku"),
            product_name=product_tool_data.get("productName"),
            supplier_id=product_tool_data.get("supplierId"),
            category=product_tool_data.get("category"),
            material=product_tool_data.get("material"),
            weight_g=product_tool_data.get("weightGrams"),
            height_cm=product_tool_data.get("heightCm"),
            width_cm=product_tool_data.get("widthCm"),
            length_cm=product_tool_data.get("lengthCm")
        )