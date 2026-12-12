# Importerer biblioteker til træning og lagring af modellerne
from pathlib import Path
import pandas as pd
import joblib
from sklearn.ensemble import IsolationForest

# Genbruger placering af træningsdata og modellens inputvariabler
from infrastructure.ml.generate_training_data import DATA_PATH
from infrastructure.ml.train_anomaly_model import FEATURES


# Placering af de trænede modeller (én Isolation Forest pr. produkttype)
PER_TYPE_MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "models"
    / "anomaly_models_by_type.joblib"
)


# Træner en separat Isolation Forest for hver produkttype.
#
# Baggrund: Evalueringen viste, at én fælles model ikke kan vurdere,
# hvad der er normalt for den enkelte produkttype. Fx er 100 g
# unormalt for et krus, men normalt for en notesbog. Med en model
# pr. type sammenlignes hvert produkt kun med sine egne typer.
def train_per_type_models() -> dict[str, IsolationForest]:

    # Indlæser det syntetiske træningsdatasæt
    dataset = pd.read_csv(DATA_PATH)

    models: dict[str, IsolationForest] = {}

    for product_type, group in dataset.groupby("product_type"):

        # Samme hyperparametre som den fælles model,
        # så forskellen i resultat skyldes opdelingen pr. type
        model = IsolationForest(
            n_estimators=100,
            contamination=0.05,
            random_state=42
        )
        model.fit(group[FEATURES])
        models[str(product_type)] = model

        print(f"Trænet model for {product_type}: {len(group)} observationer")

    # Gemmer alle modeller i én fil som en ordbog {produkttype: model}
    PER_TYPE_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(models, PER_TYPE_MODEL_PATH)
    print("Modeller gemt i:", PER_TYPE_MODEL_PATH)

    return models


# Træner kun modellerne, når modulet køres direkte
if __name__ == "__main__":
    train_per_type_models()
