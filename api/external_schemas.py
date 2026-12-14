# Importerer Pydantic til teknisk validering af API-data
from pydantic import BaseModel, FiniteFloat


# AXProductRequest repræsenterer det simulerede dataformat
# fra AX (ERP).
#
# Feltnavne og måleenheder er projektspecifikke antagelser
# og ikke verificerede systemoplysninger fra Flying Tiger.
#
# Alle felter er valgfrie, så mangelfulde produktdata
# kan modtages og senere kvalitetssikres i domænelaget.
class AXProductRequest(BaseModel):

    # Grundlæggende produkt- og leverandøroplysninger
    ItemId: str | None = None
    ItemName: str | None = None
    VendorId: str | None = None
    ItemGroup: str | None = None
    Material: str | None = None

    # Vægt angives i kilogram og dimensioner i centimeter
    NetWeight: FiniteFloat | None = None
    Height: FiniteFloat | None = None
    Width: FiniteFloat | None = None
    Length: FiniteFloat | None = None


# ProductToolRequest repræsenterer det simulerede
# dataformat fra Product Tool.
#
# Modellen kontrollerer de tekniske datatyper,
# inden oplysningerne sendes til vores ACL.
class ProductToolRequest(BaseModel):

    # Grundlæggende produkt- og leverandøroplysninger
    sku: str | None = None
    productName: str | None = None
    supplierId: str | None = None
    category: str | None = None
    material: str | None = None

    # Vægt angives i gram og dimensioner i centimeter
    weightGrams: FiniteFloat | None = None
    heightCm: FiniteFloat | None = None
    widthCm: FiniteFloat | None = None
    lengthCm: FiniteFloat | None = None