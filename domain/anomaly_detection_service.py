# Importerer komponenter til definition af et abstrakt interface
from abc import ABC, abstractmethod
from dataclasses import dataclass

# Importerer domænets Value Object
from domain.product_data import ProductData


# Repræsenterer resultatet af en anomalivurdering.
# Resultatet er uafhængigt af den anvendte ML-teknologi.
@dataclass(frozen=True)
class AnomalyAssessment:

    anomaly_score: float
    is_anomaly: bool


# Definerer domænets interface til anomalidetektion.
#
# Interfacet fungerer som en Outbound Port i vores
# Hexagonal Architecture og gør domænet uafhængigt
# af den konkrete Machine Learning-model.
class AnomalyDetectionService(ABC):

    # Vurderer produktdata og returnerer resultatet
    # af anomalidetektionen.
    @abstractmethod
    def assess(
        self,
        product_data: ProductData
    ) -> AnomalyAssessment:

        pass