# Abstrakt kontrakt for overførsel af produktdata
# til eksterne destinationssystemer

from abc import ABC, abstractmethod
from enum import Enum

from domain.product_data import ProductData


# Understøttede destinationssystemer
class IntegrationDestination(str, Enum):

    AX = "ax"
    PRODUCT_TOOL = "product_tool"


# Integration Port i vores hexagonale arkitektur
#
# Kontrakten definerer, hvad applikationen har brug for,
# uden at kende den tekniske implementering.
class ProductIntegrationService(ABC):

    @abstractmethod
    def transfer(
        self,
        submission_id: str,
        product_data: ProductData,
        destination: IntegrationDestination
    ) -> None:

        # Implementeringen skal overføre produktdata
        # eller rejse en exception, hvis overførslen fejler.
        pass
