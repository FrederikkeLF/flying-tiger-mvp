# Importerer biblioteker til træning og lagring af ML-modellen
from pathlib import Path
import pandas as pd
import joblib
from sklearn.ensemble import IsolationForest

# Importerer placeringen af vores træningsdatasæt
from infrastructure.ml.generate_training_data import DATA_PATH


# Definerer placeringen af den trænede ML-model
MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "models"
    / "anomaly_model.joblib"
)


# Definerer de produktattributter, som modellen anvender
# Rækkefølgen skal være den samme ved træning og anvendelse
FEATURES = [
    "weight_g",
    "height_cm",
    "width_cm",
    "length_cm"
]


# Træner en Isolation Forest-model til anomalidetektion
def train_model() -> IsolationForest:

    # Indlæser det syntetiske træningsdatasæt
    dataset = pd.read_csv(DATA_PATH)

    # Udvælger modellens numeriske inputvariabler
    training_data = dataset[FEATURES]

    # Initialiserer vores Machine Learning-model
    #
    # n_estimators angiver antallet af træer i modellen.
    # contamination fastsætter tærsklen for anomalier
    # ud fra en antaget andel på 5 procent.
    # random_state sikrer reproducerbar træning.
    model = IsolationForest(
        n_estimators=100,
        contamination=0.05,
        random_state=42
    )

    # Træner modellen på de syntetiske produktdata
    model.fit(training_data)

    # Opretter mappen til den trænede model
    MODEL_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Gemmer modellen, så den senere kan anvendes
    # uden at skulle trænes ved hver produktindsendelse
    joblib.dump(model, MODEL_PATH)

    # Viser information om den gennemførte træning
    print("Isolation Forest-model trænet.")
    print("Antal træningsobservationer:", len(training_data))
    print("Antal inputvariabler:", len(FEATURES))
    print("Model gemt i:", MODEL_PATH)

    return model


# Træner kun modellen, når modulet køres direkte
if __name__ == "__main__":
    train_model()