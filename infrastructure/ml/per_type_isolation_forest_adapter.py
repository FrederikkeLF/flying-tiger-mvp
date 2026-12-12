# Importerer biblioteker til indlæsning og anvendelse af modellerne
import joblib
import pandas as pd
from math import isfinite

# Importerer domænets Value Object og interface
from domain.product_data import ProductData
from domain.anomaly_detection_service import (
    AnomalyDetectionService,
    AnomalyAssessment
)

# Importerer modellernes placering, inputvariabler og den fælles adapter
from infrastructure.ml.train_anomaly_model import FEATURES
from infrastructure.ml.train_per_type_models import PER_TYPE_MODEL_PATH
from infrastructure.ml.isolation_forest_adapter import IsolationForestAdapter


# Implementerer domænets interface med en Isolation Forest pr. produkttype.
#
# Produkttypen aflæses i ProductData.category. Er kategorien ukendt
# for modellen, anvendes den fælles model som fallback, så adapteren
# aldrig fejler på nye kategorier.
class PerTypeIsolationForestAdapter(AnomalyDetectionService):

    def __init__(self):

        # Indlæser modellerne pr. produkttype og den fælles fallback-model
        self._models = joblib.load(PER_TYPE_MODEL_PATH)
        self._fallback = IsolationForestAdapter()

    # Gennemfører en anomalivurdering af produktdata
    def assess(
        self,
        product_data: ProductData
    ) -> AnomalyAssessment:

        model = self._models.get(product_data.category)

        # Ukendt kategori: brug den fælles model (som også validerer input)
        if model is None:
            return self._fallback.assess(product_data)

        # Udtrækker de produktattributter, som modellen er trænet på
        values = {
            "weight_g": product_data.weight_g,
            "height_cm": product_data.height_cm,
            "width_cm": product_data.width_cm,
            "length_cm": product_data.length_cm
        }

        # Kontrollerer, at modellen modtager komplette og gyldige værdier
        for feature, value in values.items():
            if value is None or not isfinite(value) or value <= 0:
                raise ValueError(
                    f"Ugyldig værdi til anomalivurdering: {feature}"
                )

        input_data = pd.DataFrame([values], columns=FEATURES)

        # 1 = normal observation, -1 = anomali
        prediction = model.predict(input_data)[0]
        decision_score = float(model.decision_function(input_data)[0])

        # Fortegnet vendes, så en højere score er mere usædvanlig
        return AnomalyAssessment(
            anomaly_score=-decision_score,
            is_anomaly=bool(prediction == -1)
        )
