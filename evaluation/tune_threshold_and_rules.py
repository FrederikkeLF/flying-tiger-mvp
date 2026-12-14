# Justerer tærskelværdien og regelgrænser ud fra forretningens omkostninger
# og validerer resultatet på et nyt, uafhængigt testsæt.
#
# Fremgangsmåde (for at undgå, at testsættet bliver brugt til tuning):
#   1. Kalibreringssæt = testsæt 1 og 2 (bruges til at VÆLGE tærskel og k).
#   2. Testsæt 3 (seed 4002) er nyt og bruges KUN til at måle det endelige
#      resultat.
#
# Kørsel fra projektets rodmappe:
#   python -m evaluation.generate_evaluation_data --seed 4002 \
#       --output data/evaluation_product_data_v3.csv
#   python -m evaluation.tune_threshold_and_rules
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from domain.product_data import ProductData
from infrastructure.ml.isolation_forest_adapter import IsolationForestAdapter
from infrastructure.ml.range_rules import ProductRangeRules

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
RESULTS_DIR = Path(__file__).resolve().parent / "results" / "v3"

# Kandidater til regelgrænsen k (antal standardafvigelser)
K_GRID = [3.0, 4.0, 5.0]


# Scorer alle rækker med den fælles ML-model og beregner,
# om reglerne er overtrådt, for hver værdi af k
def score(dataset: pd.DataFrame) -> pd.DataFrame:
    adapter = IsolationForestAdapter()
    result = dataset.copy()
    result["anomaly_score"] = [
        adapter.assess(ProductData(
            sku=row.sku, category=row.product_type,
            weight_g=row.weight_g, height_cm=row.height_cm,
            width_cm=row.width_cm, length_cm=row.length_cm
        )).anomaly_score
        for row in dataset.itertuples()
    ]

    for k in K_GRID:
        rules = ProductRangeRules(k=k)
        result[f"rule_k{k:g}"] = [
            bool(rules.violations(row.product_type, {
                "weight_g": row.weight_g, "height_cm": row.height_cm,
                "width_cm": row.width_cm, "length_cm": row.length_cm
            }))
            for row in dataset.itertuples()
        ]
    return result


# Beregner antal FP og FN for en beslutningsregel
def errors(expected: pd.Series, predicted: pd.Series) -> tuple[int, int]:
    fp = int(((predicted == 1) & (expected == 0)).sum())
    fn = int(((predicted == 0) & (expected == 1)).sum())
    return fp, fn


# Forudsiger anomali ud fra en strategi.
# threshold=None betyder, at ML-modellen ikke bruges.
# k=None betyder, at reglerne ikke bruges.
def decide(df: pd.DataFrame, threshold, k) -> pd.Series:
    flagged = pd.Series(False, index=df.index)
    if threshold is not None:
        flagged |= df["anomaly_score"] >= threshold
    if k is not None:
        flagged |= df[f"rule_k{k:g}"]
    return flagged.astype(int)


# Vælger tærskel (og k) med lavest samlet omkostning på kalibreringssættet.
# Ved ens omkostning vælges den tærskel, der ligger tættest på modellens
# standardtærskel (0).
def choose(df, cost_fp, cost_fn, use_threshold, k_options):
    # Kandidattærskler: midtpunkter mellem observerede scores
    scores = np.sort(df["anomaly_score"].unique())
    candidates = (scores[:-1] + scores[1:]) / 2 if use_threshold else [None]

    best = None
    for k in k_options:
        for t in candidates:
            fp, fn = errors(df["expected_anomaly"], decide(df, t, k))
            cost = cost_fp * fp + cost_fn * fn
            distance = abs(t) if t is not None else 0
            key = (cost, distance)
            if best is None or key < best[0]:
                best = (key, t, k)
    return best[1], best[2]


# Måler omkostning og nøgletal for en strategi på et datasæt
def measure(df, threshold, k, cost_fp, cost_fn) -> dict:
    predicted = decide(df, threshold, k)
    fp, fn = errors(df["expected_anomaly"], predicted)
    tp = int(((predicted == 1) & (df["expected_anomaly"] == 1)).sum())
    tn = int(len(df) - tp - fp - fn)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "threshold": None if threshold is None else round(float(threshold), 4),
        "k": k, "TP": tp, "FP": fp, "FN": fn, "TN": tn,
        "precision": round(precision, 3), "recall": round(recall, 3),
        "f1": round(2 * precision * recall / (precision + recall), 3)
        if precision + recall else 0.0,
        "cost": cost_fp * fp + cost_fn * fn
    }


def main() -> None:
    parser = argparse.ArgumentParser()

    # Omkostninger er PROJEKTSPECIFIKKE ANTAGELSER, ikke Flying Tigers tal.
    # Falsk positiv = manuel gennemgang af en korrekt indsendelse.
    # Overset anomali = fejlbehæftet produktdata sendes videre til AX og
    # Product Tool og skal rettes senere, hvilket antages at være dyrere.
    parser.add_argument("--cost-fp", type=float, default=1.0)
    parser.add_argument("--cost-fn", type=float, default=10.0)
    args = parser.parse_args()

    # Kalibreringssæt = testsæt 1 og 2, endeligt testsæt = testsæt 3
    calibration = score(pd.concat([
        pd.read_csv(DATA_DIR / "evaluation_product_data.csv"),
        pd.read_csv(DATA_DIR / "evaluation_product_data_v2.csv")
    ], ignore_index=True))
    test = score(pd.read_csv(DATA_DIR / "evaluation_product_data_v3.csv"))

    # Vælger tærskel og regelgrænse k, der giver lavest omkostning på
    # kalibreringssættet. Testsæt 3 bruges ikke til valget.
    #   t_only: kun tærskel, k_only: kun regler, t_both/k_both: begge dele
    cf, cn = args.cost_fp, args.cost_fn
    t_only, _ = choose(calibration, cf, cn, True, [None])
    _, k_only = choose(calibration, cf, cn, False, K_GRID)
    t_both, k_both = choose(calibration, cf, cn, True, K_GRID)

    # De fem strategier, der sammenlignes. Hver er et par (tærskel, k):
    # tærskel 0 er modellens standard, None betyder "ikke brugt".
    strategies = {
        "A. Standardtærskel (baseline)": (0.0, None),
        "B. Omkostningsoptimal tærskel": (t_only, None),
        "C. Kun regler": (None, k_only),
        "D. Regler + standardtærskel": (0.0, k_only),
        "E. Regler + optimal tærskel": (t_both, k_both)
    }

    # Måler hver strategi på både kalibreringssættet (hvor valget er truffet)
    # og på testsæt 3 (den uafhængige validering)
    results = {}
    for name, (t, k) in strategies.items():
        results[name] = {
            "kalibrering": measure(calibration, t, k, cf, cn),
            "test3": measure(test, t, k, cf, cn)
        }

    # Følsomhed: hvordan ændrer den optimale tærskel sig med omkostningsforholdet?
    # Tærsklen vælges på kalibreringssættet for hvert forhold og måles
    # derefter på testsæt 3. Baseline bruger altid standardtærsklen (0).
    sensitivity = []
    for ratio in [1, 5, 10, 20]:
        t, _ = choose(calibration, 1.0, ratio, True, [None])
        m = measure(test, t, None, 1.0, ratio)
        base = measure(test, 0.0, None, 1.0, ratio)
        sensitivity.append({"ratio_fn_til_fp": ratio, **m,
                            "baseline_cost": base["cost"]})

    # Gemmer resultater og de scorede testdata, så de kan versionsstyres
    # og bruges i rapporten
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out = {"cost_fp": cf, "cost_fn": cn, "strategier": results,
           "foelsomhed_tærskel": sensitivity}
    (RESULTS_DIR / "threshold_and_rules.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    test.to_csv(RESULTS_DIR / "scored_test3.csv", index=False)

    # Udskriver resultater
    print(f"Omkostninger: FP={cf:g}, FN={cn:g} (antagelse)")
    print(f"Kalibrering: {len(calibration)} rækker, test 3: {len(test)} rækker\n")
    print(f"{'Strategi':<34}{'tærskel':>9}{'k':>5}{'FP':>5}{'FN':>5}"
          f"{'recall':>8}{'prec.':>7}{'F1':>6}{'omk.':>7}")
    # Hovedtabel: resultat på testsæt 3 for hver strategi
    for name, r in results.items():
        m = r["test3"]
        t = "-" if m["threshold"] is None else f"{m['threshold']:.3f}"
        k = "-" if m["k"] is None else f"{m['k']:g}"
        print(f"{name:<34}{t:>9}{k:>5}{m['FP']:>5}{m['FN']:>5}"
              f"{m['recall']:>8.2f}{m['precision']:>7.2f}"
              f"{m['f1']:>6.2f}{m['cost']:>7.0f}")

    # Viser også kalibreringssættet, så man kan se, om valget er overtilpasset
    print("\nKalibreringssæt (hvor valget er truffet):")
    for name, r in results.items():
        m = r["kalibrering"]
        print(f"{name:<34}FP={m['FP']:>3} FN={m['FN']:>3} omk.={m['cost']:.0f}")

    print("\nFølsomhed: optimal tærskel ved forskelligt FN:FP-forhold (test 3)")
    print(f"{'FN:FP':>6}{'tærskel':>9}{'FP':>5}{'FN':>5}{'omk.':>7}{'baseline':>10}")
    for s in sensitivity:
        print(f"{s['ratio_fn_til_fp']:>6}{s['threshold']:>9.3f}{s['FP']:>5}"
              f"{s['FN']:>5}{s['cost']:>7.0f}{s['baseline_cost']:>10.0f}")


if __name__ == "__main__":
    main()
