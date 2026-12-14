# Evaluering af Isolation Forest-modellen

Formålet er at evaluere anomalidetektionsmodellen på et separat
testdatasæt med kendt facit, så modellens faktiske resultat kan
sammenlignes med det forventede.

## Filer

| Fil | Indhold |
|---|---|
| `data/synthetic_product_data.csv` | Træningsdata (1.000 normale observationer, seed 42) |
| `data/evaluation_product_data.csv` | Testdata (250 indsendelser, seed 2025) med facit |
| `evaluation/generate_evaluation_data.py` | Genererer testdatasættet |
| `evaluation/evaluate_model.py` | Kører modellen og beregner metrikker |
| `evaluation/results/predictions.csv` | Modellens resultat for hver indsendelse |
| `evaluation/results/metrics.json` | Samlede nøgletal |

## Sådan er testdata genereret

Testdata er **syntetisk** og bygger på projektspecifikke antagelser.
Det repræsenterer ikke Flying Tigers faktiske produktdata.

1. **Produktprofiler:** Samme fem produkttyper og gennemsnitsværdier som
   træningsdata (Mug, Candle, Plate, Notebook, Storage Box).
2. **Normale indsendelser:** 40 pr. produkttype (200 i alt). Værdierne er
   normalfordelte omkring gennemsnittet med 10 % standardafvigelse.
3. **Anomalier:** 10 pr. produkttype (50 i alt, 20 %). Der er 5 fejltyper,
   hver brugt 2 gange pr. produkttype:

   | `anomaly_type` | Fejl |
   |---|---|
   | `weight_too_high` | Vægt 3–6 gange for høj |
   | `weight_too_low` | Vægt kun 10–30 % af normalen |
   | `unit_error_mm` | Mål angivet i mm i stedet for cm (x10) |
   | `swapped_dimensions` | Højde og længde er byttet om |
   | `moderate_deviation` | Vægt x1,5–1,8 og længde x1,4–1,7 (svær at opdage) |

4. **Facit:** Kolonnen `expected_anomaly` er 0 (normal) eller 1 (anomali).
   `anomaly_type` er `none` for normale indsendelser.
5. **Uafhængighed af træningsdata:** Fast random seed `2025` (træning
   bruger `42`), så datasættene er forskellige.
6. **Rækkefølge:** Rækkerne blandes med samme seed, så anomalier ikke ligger
   samlet. Alle rækker er gyldige for `ValidationService` (positive tal),
   så testen måler ML-modellen og ikke de regelbaserede valideringer.

Generering er deterministisk: samme seed og pakkeversioner giver samme CSV.

## Reproducér

Fra projektets rodmappe, med aktiveret virtuelt miljø:

```bash
python -m pip install -r requirements.txt
python -m pip install joblib==1.6.0 numpy==2.5.5 pandas==3.1.2 \
    scikit-learn==1.10.0 scipy==1.18.1 threadpoolctl==3.8.0

python -m evaluation.generate_evaluation_data   # laver testdatasættet
python -m evaluation.evaluate_model             # kører evalueringen
```

Evalueringen bruger den committede model `models/anomaly_model.joblib`.
Den kan gentrænes med `python -m infrastructure.ml.train_anomaly_model`.

## Metrikker

Anomalier er sjældne, så accuracy alene er misvisende. Scriptet beregner
derfor også precision, recall, F1, falsk-positiv-rate, ROC-AUC og PR-AUC
samt en confusion matrix. Recall rapporteres pr. fejltype og
falsk-positiv-rate pr. produkttype.

## Resultater (seneste kørsel)

| Metrik | Værdi |
|---|---|
| Accuracy | 0,94 |
| Precision | 0,86 |
| Recall | 0,84 |
| F1 | 0,85 |
| Falsk-positiv-rate | 3,5 % |
| ROC-AUC | 0,97 |
| PR-AUC | 0,93 |

Confusion matrix: TP 42, FP 7, FN 8, TN 193.

Svagheder: Recall for `weight_too_low` er kun 0,50, og Storage Box har
12 % falske positiver. Modellen bruger ikke produkttype som feature og
kan derfor ikke vurdere, hvad der er normalt for den enkelte type.

## Begrænsninger

- Testdata er syntetisk og skrevet af gruppen.
- Testsættet bruger samme produktprofiler som træningsdata, så resultatet
  er et optimistisk scenarie.
- Resultaterne gælder kun den committede model.
