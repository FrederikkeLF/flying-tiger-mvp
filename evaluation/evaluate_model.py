# Evaluerer Isolation Forest-modellen mod evalueringsdatasættet
# med kendt facit (kolonnen expected_anomaly).
#
# Kørsel fra projektets rodmappe:
#   python -m evaluation.evaluate_model
import argparse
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
from infrastructure.ml.per_type_isolation_forest_adapter import (
    PerTypeIsolationForestAdapter
)
from infrastructure.ml.derived_feature_isolation_forest_adapter import (
    DerivedFeatureIsolationForestAdapter
)


DEFAULT_RESULTS_DIR = Path(__file__).resolve().parent / "results"


# Kører modellen på hver række og tilføjer modellens resultat
def predict(dataset: pd.DataFrame, adapter) -> pd.DataFrame:
    scores, flags = [], []

    for row in dataset.itertuples():

        # Opretter domænets Value Object og beder modellen vurdere det
        assessment = adapter.assess(ProductData(
            sku=row.sku,
            category=row.product_type,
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


# Evaluerer én model og returnerer resultater og nøgletal
def evaluate(name: str, adapter, dataset: pd.DataFrame,
             results_dir: Path) -> dict:
    result = predict(dataset, adapter)
    metrics = compute_metrics(result)

    # Recall pr. fejltype (andel af anomalier, modellen fandt)
    metrics["recall_by_anomaly_type"] = (
        result[result["expected_anomaly"] == 1]
        .groupby("anomaly_type")["predicted_anomaly"].mean()
        .round(3).to_dict()
    )
    # Falsk-positiv-rate pr. produkttype (blandt normale produkter)
    metrics["false_positive_rate_by_product_type"] = (
        result[result["expected_anomaly"] == 0]
        .groupby("product_type")["predicted_anomaly"].mean()
        .round(3).to_dict()
    )

    # Gemmer rækkeniveau-resultater, så de kan versionsstyres
    result.to_csv(results_dir / f"predictions_{name}.csv", index=False)
    return metrics


# Modeller, der sammenlignes. Navnet bruges i filnavne og tabeller.
def model_candidates() -> dict:
    return {
        "baseline": IsolationForestAdapter(),
        "per_type": PerTypeIsolationForestAdapter(),
        "derived": DerivedFeatureIsolationForestAdapter(per_type=False),
        "derived_per_type": DerivedFeatureIsolationForestAdapter(per_type=True)
    }


def main() -> None:
    # Datafil og resultatmappe kan angives, så nye testsæt kan evalueres
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=EVALUATION_DATA_PATH)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    args = parser.parse_args()

    # Indlæser testdata med facit
    dataset = pd.read_csv(args.data)
    args.results_dir.mkdir(parents=True, exist_ok=True)

    # Evaluerer alle modeller på det samme testsæt, så sammenligningen er fair.
    # Hver model får de samme rækker og bedømmes mod det samme facit.
    all_metrics = {
        name: evaluate(name, adapter, dataset, args.results_dir)
        for name, adapter in model_candidates().items()
    }
    (args.results_dir / "metrics.json").write_text(
        json.dumps(all_metrics, indent=2), encoding="utf-8"
    )

    # Opbygger tabeloverskrift med ét navn pr. model
    names = list(all_metrics)
    header = "".join(f"{n:>18}" for n in names)

    # Udskriver sammenligningen i terminalen
    print("=== Evaluering af Isolation Forest ===")
    print(f"Datasæt: {args.data.name}, indsendelser: {len(dataset)} "
          f"(forventede anomalier: {int(dataset['expected_anomaly'].sum())})\n")
    print(f"{'Metrik':<22}{header}")
    # Én række pr. nøgletal, én kolonne pr. model
    for key in ["accuracy", "precision", "recall", "f1",
                "false_positive_rate", "roc_auc", "pr_auc"]:
        print(f"{key:<22}" + "".join(
            f"{all_metrics[n][key]:>18.3f}" for n in names))
    # Confusion matrix: antal rigtige og forkerte afgørelser
    for label in ["TP", "FP", "FN", "TN"]:
        print(f"{label:<22}" + "".join(
            f"{all_metrics[n]['confusion_matrix'][label]:>18}" for n in names))

    print("\nRecall pr. fejltype:")
    for t in all_metrics[names[0]]["recall_by_anomaly_type"]:
        print(f"{t:<22}" + "".join(
            f"{all_metrics[n]['recall_by_anomaly_type'][t]:>18.2f}"
            for n in names))

    print("\nFalsk-positiv-rate pr. produkttype:")
    for t in all_metrics[names[0]]["false_positive_rate_by_product_type"]:
        print(f"{t:<22}" + "".join(
            f"{all_metrics[n]['false_positive_rate_by_product_type'][t]:>18.2f}"
            for n in names))
    print("\nResultater gemt i:", args.results_dir)


if __name__ == "__main__":
    main()
