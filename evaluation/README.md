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
| `infrastructure/ml/train_per_type_models.py` | Træner én Isolation Forest pr. produkttype |
| `infrastructure/ml/per_type_isolation_forest_adapter.py` | Adapter, der vælger model ud fra `category` |
| `models/anomaly_models_by_type.joblib` | De trænede modeller pr. produkttype |
| `evaluation/results/predictions_baseline.csv` | Fælles models resultat pr. indsendelse |
| `evaluation/results/predictions_per_type.csv` | Model-pr.-type resultat pr. indsendelse |
| `evaluation/results/metrics.json` | Nøgletal for begge modeller |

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

python -m evaluation.generate_evaluation_data         # laver testdatasættet
python -m infrastructure.ml.train_per_type_models     # (valgfri) gentræner modeller pr. type
python -m evaluation.evaluate_model                   # kører evalueringen
```

Evalueringen sammenligner to modeller:
- **Baseline:** én fælles model, `models/anomaly_model.joblib`
  (gentrænes med `python -m infrastructure.ml.train_anomaly_model`).
- **Pr. type:** én model pr. produkttype, `models/anomaly_models_by_type.joblib`.
  Typen aflæses i `ProductData.category`. Ukendt kategori falder tilbage til
  den fælles model.

## Metrikker

Anomalier er sjældne, så accuracy alene er misvisende. Scriptet beregner
derfor også precision, recall, F1, falsk-positiv-rate, ROC-AUC og PR-AUC
samt en confusion matrix. Recall rapporteres pr. fejltype og
falsk-positiv-rate pr. produkttype.

## Resultater (seneste kørsel)

| Metrik | Baseline (fælles model) | Model pr. type |
|---|---|---|
| Accuracy | 0,94 | 0,91 |
| Precision | 0,86 | 0,76 |
| Recall | 0,84 | 0,82 |
| F1 | 0,85 | 0,79 |
| Falsk-positiv-rate | 3,5 % | 6,5 % |
| ROC-AUC | 0,97 | 0,97 |
| PR-AUC | 0,93 | 0,90 |
| TP / FP / FN / TN | 42 / 7 / 8 / 193 | 41 / 13 / 9 / 187 |

Recall pr. fejltype:

| Fejltype | Baseline | Pr. type |
|---|---|---|
| `moderate_deviation` | 1,00 | 1,00 |
| `unit_error_mm` | 1,00 | 1,00 |
| `swapped_dimensions` | 0,80 | 1,00 |
| `weight_too_high` | 0,90 | 0,70 |
| `weight_too_low` | 0,50 | 0,40 |

## Konklusion

Den første evaluering pegede på, at modellen manglede produkttype som
kontekst. Hypotesen var, at en model pr. type ville løfte recall for
vægtfejl. **Det blev ikke bekræftet:**

- Modellen pr. type finder alle ombyttede mål (0,80 til 1,00) og har færre
  falske positiver for Storage Box (12 % til 7 %).
- Til gengæld er recall for vægtfejl uændret eller lavere, og samlet F1 er
  lavere (0,85 til 0,79) på grund af flere falske positiver (7 til 13).
- Forskellen på 6 falske positiver bygger på kun 40 normale indsendelser pr.
  type, så den er behæftet med usikkerhed. Konklusionen er, at modellen pr.
  type **ikke er en klar forbedring**. Den fælles model er fortsat baseline.

En mulig forklaring på de manglende vægtfejl er, at en Isolation Forest
kun kan dele inden for træningsdataenes værdiområde. Et punkt, der afviger
kraftigt i én af fire variable, får derfor ikke en markant højere score end
træningsdataenes mest ekstreme punkter. Det er en hypotese, som ikke er testet.

Mulige næste skridt, som bør vurderes på et **nyt** datasæt (se nedenfor):
afledte features (fx vægt pr. volumen), en lavere tærskel (`contamination`)
eller en kombination med regelbaserede grænser pr. produkttype.

## Begrænsninger

- Testdata er syntetisk og skrevet af gruppen.
- Testsættet bruger samme produktprofiler som træningsdata, så resultatet
  er et optimistisk scenarie.
- Resultaterne gælder kun de committede modeller.
- **Undgå at justere modellen ud fra dette testsæt.** Gør man det, er sættet
  ikke længere uafhængigt, og resultatet bliver for optimistisk. Generér et
  nyt testsæt med en anden seed (`SEED` i `generate_evaluation_data.py`) til
  at validere eventuelle forbedringer.
- Med 40 normale indsendelser pr. type er små forskelle i falske positiver
  inden for tilfældig variation.
