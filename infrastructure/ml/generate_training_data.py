# Importerer biblioteker til datagenerering og databehandling
import numpy as np
import pandas as pd
from pathlib import Path


# Definerer placeringen af vores syntetiske træningsdatasæt
DATA_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "synthetic_product_data.csv"
)


# Genererer syntetiske produktdata til træning af ML-modellen.
# Data er projektspecifikke antagelser og repræsenterer
# ikke Flying Tigers faktiske produktdata.
def generate_training_data() -> pd.DataFrame:

    # Anvender en fast random seed, så datasættet
    # kan reproduceres af andre gruppemedlemmer
    rng = np.random.default_rng(42)

    # Definerer forventede gennemsnitsværdier
    # for fem forskellige produkttyper
    product_profiles = {
        "Mug": [350, 10, 8, 8],
        "Candle": [250, 12, 6, 6],
        "Plate": [450, 2, 20, 20],
        "Notebook": [200, 1.5, 15, 21],
        "Storage Box": [500, 15, 20, 25]
    }

    # Opretter en liste til produktobservationerne
    records = []

    # Genererer 200 observationer for hver produkttype
    for product_type, means in product_profiles.items():

        for _ in range(200):

            # Skaber variation omkring gennemsnitsværdierne
            # med en standardafvigelse på 10 procent
            values = rng.normal(
                loc=means,
                scale=np.array(means) * 0.10
            )

            # Sikrer positive numeriske produktværdier
            values = np.maximum(values, 0.01)

            # Registrerer den syntetiske produktobservation
            records.append({
                "product_type": product_type,
                "weight_g": round(float(values[0]), 2),
                "height_cm": round(float(values[1]), 2),
                "width_cm": round(float(values[2]), 2),
                "length_cm": round(float(values[3]), 2)
            })

    # Konverterer observationerne til en Pandas DataFrame
    return pd.DataFrame(records)


# Gennemføres kun, når filen køres direkte som modul
if __name__ == "__main__":

    # Genererer træningsdatasættet
    dataset = generate_training_data()

    # Opretter datamappen, hvis den ikke allerede findes
    DATA_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Gemmer datasættet som CSV
    dataset.to_csv(DATA_PATH, index=False)

    # Viser information om det genererede datasæt
    print("Syntetisk træningsdatasæt genereret.")
    print("Antal observationer:", len(dataset))
    print("Antal kolonner:", len(dataset.columns))
    print(dataset.head())
    print("Datasæt gemt i:", DATA_PATH)