# Importerer biblioteker til træning og lagring af modellerne
from pathlib import Path
import pandas as pd
import joblib
from sklearn.ensemble import IsolationForest

from infrastructure.ml.generate_training_data import DATA_PATH
from infrastructure.ml.derived_features import build_features


# Placering af modellerne med afledte features
DERIVED_MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "models"
    / "anomaly_derived_models.joblib"
)


# Opretter en Isolation Forest med samme hyperparametre som de øvrige
# modeller, så forskelle skyldes features og ikke indstillinger
def new_model() -> IsolationForest:
    return IsolationForest(
        n_estimators=100,
        contamination=0.05,
        random_state=42
    )


# Træner både en fælles model og en model pr. produkttype
# på afledte features og gemmer dem i én fil
def train_derived_feature_models() -> dict:

    dataset = pd.read_csv(DATA_PATH)

    # Fælles model på alle produkttyper
    global_model = new_model().fit(build_features(dataset))

    # Én model pr. produkttype
    by_type = {
        str(product_type): new_model().fit(build_features(group))
        for product_type, group in dataset.groupby("product_type")
    }

    models = {"global": global_model, "by_type": by_type}

    DERIVED_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(models, DERIVED_MODEL_PATH)
    print("Modeller med afledte features gemt i:", DERIVED_MODEL_PATH)

    return models


# Træner kun modellerne, når modulet køres direkte
if __name__ == "__main__":
    train_derived_feature_models()
