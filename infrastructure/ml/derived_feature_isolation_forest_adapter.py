# Importerer biblioteker til indlæsning og anvendelse af modellerne
import joblib
import pandas as pd
from math import isfinite

from domain.product_data import ProductData
from domain.anomaly_detection_service import (
    AnomalyDetectionService,
    AnomalyAssessment
)
from infrastructure.ml.derived_features import build_features
from infrastructure.ml.train_derived_feature_models import DERIVED_MODEL_PATH


# Implementerer domænets interface med Isolation Forest på afledte features.
#
# per_type=False: én fælles model for alle produkttyper.
# per_type=True: model vælges ud fra ProductData.category. Er kategorien
# ukendt, anvendes den fælles model som fallback.
class DerivedFeatureIsolationForestAdapter(AnomalyDetectionService):

    def __init__(self, per_type: bool = False):
        models = joblib.load(DERIVED_MODEL_PATH)
        self._global = models["global"]
        self._by_type = models["by_type"] if per_type else {}

    # Gennemfører en anomalivurdering af produktdata
    def assess(
        self,
        product_data: ProductData
    ) -> AnomalyAssessment:

        values = {
            "weight_g": product_data.weight_g,
            "height_cm": product_data.height_cm,
            "width_cm": product_data.width_cm,
            "length_cm": product_data.length_cm
        }

        # Afledte features kræver komplette, positive og endelige tal
        for feature, value in values.items():
            if value is None or not isfinite(value) or value <= 0:
                raise ValueError(
                    f"Ugyldig værdi til anomalivurdering: {feature}"
                )

        model = self._by_type.get(product_data.category, self._global)
        features = build_features(pd.DataFrame([values]))

        # 1 = normal observation, -1 = anomali
        prediction = model.predict(features)[0]
        decision_score = float(model.decision_function(features)[0])

        # Fortegnet vendes, så en højere score er mere usædvanlig
        return AnomalyAssessment(
            anomaly_score=-decision_score,
            is_anomaly=bool(prediction == -1)
        )
