# Evaluerer Isolation Forest-modellen mod evalueringsdatasættet
# med kendt facit (kolonnen expected_anomaly).
#
# Kørsel fra projektets rodmappe:
#   python -m evaluation.evaluate_model
import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score
)

from domain.product_data import ProductData
from evaluation.generate_evaluation_data import EVALUATION_DATA_PATH
from infrastructure.ml.isolation_forest_adapter import IsolationForestAdapter


RESULTS_DIR = Path(__file__).resolve().parent / "results"


# Kører modellen på hver række og tilføjer modellens resultat
def predict(dataset: pd.DataFrame) -> pd.DataFrame:
    # Indlæser den trænede model via adapteren (samme vej som i API'et)
    adapter = IsolationForestAdapter()
    scores, flags = [], []

    for row in dataset.itertuples():

        # Opretter domænets Value Object og beder modellen vurdere det
        assessment = adapter.assess(ProductData(
            sku=row.sku,
            weight_g=row.weight_g,
            height_cm=row.height_cm,
            width_cm=row.width_cm,
            length_cm=row.length_cm
        ))
        # Gemmer score (højere = mere usædvanlig) og modellens beslutning
        scores.append(assessment.anomaly_score)
        flags.append(int(assessment.is_anomaly))

    # Tilføjer modellens resultat og markerer, om det matcher facit
    result = dataset.copy()
    result["anomaly_score"] = scores
    result["predicted_anomaly"] = flags
    result["correct"] = (
        result["expected_anomaly"] == result["predicted_anomaly"]
    )
    return result


# Beregner nøgletal for anomali-klassen
def compute_metrics(result: pd.DataFrame) -> dict:
    # y_true er det forventede facit, y_pred er modellens resultat
    y_true = result["expected_anomaly"]
    y_pred = result["predicted_anomaly"]
    # TP: anomali fundet, FP: falsk alarm, FN: anomali overset, TN: korrekt normal
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()

    return {
        "n": int(len(result)),
        "n_expected_anomalies": int(y_true.sum()),
        "confusion_matrix": {
            "TP": int(tp), "FP": int(fp), "FN": int(fn), "TN": int(tn)
        },
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "false_positive_rate": fp / (fp + tn) if (fp + tn) else 0.0,
        # ROC-AUC og PR-AUC bruger scoren og er uafhængige af tærskelværdien
        "roc_auc": roc_auc_score(y_true, result["anomaly_score"]),
        "pr_auc": average_precision_score(y_true, result["anomaly_score"])
    }


def main() -> None:
    # Indlæser testdata med facit, kører modellen og beregner nøgletal
    dataset = pd.read_csv(EVALUATION_DATA_PATH)
    result = predict(dataset)
    metrics = compute_metrics(result)

    # Recall pr. fejltype (andel af anomalier, modellen fandt)
    by_type = (
        result[result["expected_anomaly"] == 1]
        .groupby("anomaly_type")["predicted_anomaly"].mean()
        .round(3).to_dict()
    )
    # Falsk-positiv-rate pr. produkttype (blandt normale produkter)
    fp_by_product = (
        result[result["expected_anomaly"] == 0]
        .groupby("product_type")["predicted_anomaly"].mean()
        .round(3).to_dict()
    )
    metrics["recall_by_anomaly_type"] = by_type
    metrics["false_positive_rate_by_product_type"] = fp_by_product

    # Gemmer resultater, så de kan bruges i rapporten og versionsstyres
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    result.to_csv(RESULTS_DIR / "predictions.csv", index=False)
    (RESULTS_DIR / "metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )

    # Udskriver rapporten i terminalen
    cm = metrics["confusion_matrix"]
    print("=== Evaluering af Isolation Forest ===")
    print(f"Indsendelser: {metrics['n']} "
          f"(forventede anomalier: {metrics['n_expected_anomalies']})")
    print(f"\n                 Forudsagt normal   Forudsagt anomali")
    print(f"Forventet normal {cm['TN']:>12}   {cm['FP']:>16}")
    print(f"Forventet anomali{cm['FN']:>12}   {cm['TP']:>16}")
    for key in ["accuracy", "precision", "recall", "f1",
                "false_positive_rate", "roc_auc", "pr_auc"]:
        print(f"{key:>22}: {metrics[key]:.3f}")
    print("\nRecall pr. fejltype:")
    for name, value in by_type.items():
        print(f"{name:>22}: {value:.2f}")
    print("\nFalsk-positiv-rate pr. produkttype:")
    for name, value in fp_by_product.items():
        print(f"{name:>22}: {value:.2f}")
    print("\nResultater gemt i:", RESULTS_DIR)


if __name__ == "__main__":
    main()
