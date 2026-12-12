# Importerer biblioteker til beregning af regelgrænser
import pandas as pd

from infrastructure.ml.generate_training_data import DATA_PATH
from infrastructure.ml.train_anomaly_model import FEATURES


# Regelbaserede grænser pr. produkttype, som lægges oven på ML-modellen.
#
# Grænserne beregnes ud fra træningsdata som gennemsnit ± k standardafvigelser
# for hver produktattribut. Et produkt uden for grænserne er en anomali,
# uanset hvad ML-modellen vurderer.
#
# Baggrund: Isolation Forest kan kun dele inden for træningsdataenes
# værdiområde og overser derfor nogle kraftige afvigelser i én attribut.
class ProductRangeRules:

    def __init__(self, k: float = 4.0, training_path=DATA_PATH):
        self.k = k

        # Beregner grænser pr. produkttype og attribut
        training = pd.read_csv(training_path)
        self._bounds: dict[str, dict[str, tuple[float, float]]] = {}

        for product_type, group in training.groupby("product_type"):
            self._bounds[str(product_type)] = {
                feature: (
                    group[feature].mean() - k * group[feature].std(),
                    group[feature].mean() + k * group[feature].std()
                )
                for feature in FEATURES
            }

    # Returnerer de attributter, der er uden for grænserne.
    # Ukendt produkttype giver ingen regelovertrædelser (kun ML vurderer).
    def violations(self, category: str | None, values: dict) -> list[str]:
        bounds = self._bounds.get(category)
        if bounds is None:
            return []

        return [
            feature
            for feature, (low, high) in bounds.items()
            if not low <= values[feature] <= high
        ]
