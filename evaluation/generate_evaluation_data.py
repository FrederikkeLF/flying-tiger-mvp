# Importerer biblioteker til datagenerering
import numpy as np
import argparse
import pandas as pd
from pathlib import Path


# Placering af evalueringsdatasættet.
# Datasættet er adskilt fra træningsdata (data/synthetic_product_data.csv).
EVALUATION_DATA_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "evaluation_product_data.csv"
)

# Anvender en anden random seed end træningsdata (42),
# så evalueringssættet er uafhængigt af træningssættet
SEED = 2025

# Samme produktprofiler som i træningsdata:
# [vægt_g, højde_cm, bredde_cm, længde_cm]
PRODUCT_PROFILES = {
    "Mug": [350, 10, 8, 8],
    "Candle": [250, 12, 6, 6],
    "Plate": [450, 2, 20, 20],
    "Notebook": [200, 1.5, 15, 21],
    "Storage Box": [500, 15, 20, 25]
}

# 50 indsendelser pr. produkttype = 250 i alt
# Heraf 10 anomalier pr. type = 50 anomalier (20 procent)
NORMAL_PER_TYPE = 40
ANOMALIES_PER_TYPE = 10

# Anomalityper, hver anvendt 2 gange pr. produkttype
ANOMALY_TYPES = [
    "weight_too_high",       # vægt 3-6 gange for høj
    "weight_too_low",        # vægt kun 10-30 procent af normalen
    "unit_error_mm",         # mål angivet i mm i stedet for cm (x10)
    "swapped_dimensions",    # højde og længde er byttet om
    "moderate_deviation"     # moderat afvigelse (svær at opdage)
]


# Genererer en normal observation med 10 procent standardafvigelse
def normal_values(rng, means):
    values = rng.normal(loc=means, scale=np.array(means) * 0.10)
    return np.maximum(values, 0.01)


# Anvender en bestemt fejltype på en ellers normal observation
def apply_anomaly(rng, anomaly_type, values):
    weight, height, width, length = values

    if anomaly_type == "weight_too_high":
        weight *= rng.uniform(3, 6)
    elif anomaly_type == "weight_too_low":
        weight *= rng.uniform(0.1, 0.3)
    elif anomaly_type == "unit_error_mm":
        height, width, length = height * 10, width * 10, length * 10
    elif anomaly_type == "swapped_dimensions":
        height, length = length, height
    elif anomaly_type == "moderate_deviation":
        weight *= rng.uniform(1.5, 1.8)
        length *= rng.uniform(1.4, 1.7)

    return [weight, height, width, length]


# Genererer evalueringsdatasættet med kendt facit (expected_anomaly)
def generate_evaluation_data(seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    records = []

    for product_type, means in PRODUCT_PROFILES.items():

        # Normale produktindsendelser
        for _ in range(NORMAL_PER_TYPE):
            records.append((product_type, normal_values(rng, means), 0, "none"))

        # Anomale produktindsendelser (2 af hver fejltype)
        for i in range(ANOMALIES_PER_TYPE):
            anomaly_type = ANOMALY_TYPES[i % len(ANOMALY_TYPES)]
            values = apply_anomaly(
                rng, anomaly_type, normal_values(rng, means)
            )
            records.append((product_type, values, 1, anomaly_type))

    # Blander rækkefølgen, så anomalier ikke ligger samlet.
    # Samme seed giver altid samme rækkefølge (reproducerbart).
    order = rng.permutation(len(records))

    rows = []
    for n, idx in enumerate(order, start=1):
        product_type, values, expected, anomaly_type = records[idx]

        # Hver række får et løbenummer og facit i expected_anomaly
        rows.append({
            "submission_id": f"EVAL-{n:03d}",
            "sku": f"FT-EVAL-{n:03d}",
            "product_type": product_type,
            "weight_g": round(float(values[0]), 2),
            "height_cm": round(float(values[1]), 2),
            "width_cm": round(float(values[2]), 2),
            "length_cm": round(float(values[3]), 2),
            "expected_anomaly": expected,
            "anomaly_type": anomaly_type
        })

    return pd.DataFrame(rows)


if __name__ == "__main__":

    # Seed og filnavn kan angives, så nye uafhængige testsæt kan genereres.
    # Uden argumenter genereres det oprindelige testsæt (seed 2025).
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--output", type=Path, default=EVALUATION_DATA_PATH)
    args = parser.parse_args()

    dataset = generate_evaluation_data(args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(args.output, index=False)

    print("Evalueringsdatasæt genereret (seed:", args.seed, ")")
    print("Antal indsendelser:", len(dataset))
    print(dataset["expected_anomaly"].value_counts().to_string())
    print("Gemt i:", args.output)
