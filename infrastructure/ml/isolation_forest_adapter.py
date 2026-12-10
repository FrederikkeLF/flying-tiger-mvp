# Importerer biblioteker til indlæsning og anvendelse af ML-modellen
import joblib
import pandas as pd
from math import isfinite

# Importerer domænets Value Object og interface
from domain.product_data import ProductData
from domain.anomaly_detection_service import (
    AnomalyDetectionService,
    AnomalyAssessment
)

# Importerer modellens placering og inputvariabler
from infrastructure.ml.train_anomaly_model import (
    MODEL_PATH,
    FEATURES
)


# IsolationForestAdapter implementerer domænets
# interface til anomalidetektion.
#
# Adapteren håndterer den konkrete ML-teknologi,
# så domænelaget forbliver uafhængigt af Scikit-learn.
class IsolationForestAdapter(AnomalyDetectionService):

    def __init__(self):

        # Indlæser den lokalt trænede ML-model én gang
        # ved oprettelse af adapteren.
        self._model = joblib.load(MODEL_PATH)

    # Gennemfører en anomalivurdering af produktdata
    def assess(
        self,
        product_data: ProductData
    ) -> AnomalyAssessment:

        # Udtrækker de produktattributter,
        # som modellen er trænet på
        values = {
            "weight_g": product_data.weight_g,
            "height_cm": product_data.height_cm,
            "width_cm": product_data.width_cm,
            "length_cm": product_data.length_cm
        }

        # Kontrollerer, at modellen modtager komplette
        # og gyldige numeriske inputværdier
        for feature, value in values.items():

            if value is None or not isfinite(value) or value <= 0:
                raise ValueError(
                    f"Ugyldig værdi til anomalivurdering: {feature}"
                )

        # Konverterer domænets produktdata til det format,
        # som Isolation Forest forventer
        input_data = pd.DataFrame(
            [values],
            columns=FEATURES
        )

        # Anvender modellen til at klassificere observationen
        # 1 = normal observation
        # -1 = anomali
        prediction = self._model.predict(input_data)[0]

        # Beregner modellens beslutningsscore
        decision_score = float(
            self._model.decision_function(input_data)[0]
        )

        # Oversætter resultatet til domænets fælles model.
        # Fortegnet vendes, så en højere anomaly_score
        # indikerer en mere usædvanlig observation.
        return AnomalyAssessment(
            anomaly_score=-decision_score,
            is_anomaly=bool(prediction == -1)
        )