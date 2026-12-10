# Importerer dataclass til oprettelse af vores Value Object
from dataclasses import dataclass


# ProductData repræsenterer de produktoplysninger,
# som leverandøren indsender til kvalitetssikring.
#
# Objektet er et Value Object i Tactical DDD, da det
# identificeres gennem sine værdier frem for et unikt ID.
#
# frozen=True gør objektet immutable, så oplysningerne
# ikke kan ændres direkte efter oprettelse.
@dataclass(frozen=True)
class ProductData:

    # Grundlæggende produkt- og leverandøroplysninger
    sku: str | None = None
    product_name: str | None = None
    supplier_id: str | None = None
    category: str | None = None
    material: str | None = None

    # Fysiske produktattributter, som senere anvendes
    # til regelbaseret validering og anomalidetektion
    weight_g: float | None = None
    height_cm: float | None = None
    width_cm: float | None = None
    length_cm: float | None = None