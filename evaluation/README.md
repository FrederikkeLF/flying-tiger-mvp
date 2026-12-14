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
| `data/evaluation_product_data_v2.csv` | Nyt, uafhængigt testsæt (250 indsendelser, seed 3001) |
| `infrastructure/ml/derived_features.py` | Afledte features (log, volumen, densitet, proportioner) |
| `infrastructure/ml/train_derived_feature_models.py` | Træner fælles model og model pr. type på afledte features |
| `infrastructure/ml/derived_feature_isolation_forest_adapter.py` | Adapter til modeller med afledte features |
| `models/anomaly_derived_models.joblib` | De trænede modeller med afledte features |
| `data/evaluation_product_data_v3.csv` | Nyt testsæt til endelig validering (250 indsendelser, seed 4002) |
| `infrastructure/ml/range_rules.py` | Regelbaserede grænser pr. produkttype (gennemsnit ± k standardafvigelser) |
| `evaluation/tune_threshold_and_rules.py` | Vælger tærskel og regelgrænse ud fra omkostninger og validerer på testsæt 3 |
| `evaluation/results/v3/` | Resultater af tærskel- og regeljustering |
| `infrastructure/ml/train_per_type_models.py` | Træner én Isolation Forest pr. produkttype |
| `infrastructure/ml/per_type_isolation_forest_adapter.py` | Adapter, der vælger model ud fra `category` |
| `models/anomaly_models_by_type.joblib` | De trænede modeller pr. produkttype |
| `evaluation/results/predictions_baseline.csv` | Fælles models resultat pr. indsendelse |
| `evaluation/results/predictions_per_type.csv` | Model-pr.-type resultat pr. indsendelse |
| `evaluation/results/metrics.json` | Nøgletal for alle fire modeller (testsæt 1) |
| `evaluation/results/v2/` | Resultater for alle fire modeller på testsæt 2 |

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
python -m infrastructure.ml.train_derived_feature_models  # (valgfri) gentræner modeller med afledte features
python -m evaluation.evaluate_model                   # evaluerer på testsæt 1 (seed 2025)

# Nyt, uafhængigt testsæt (seed 3001) og evaluering heraf
python -m evaluation.generate_evaluation_data --seed 3001 --output data/evaluation_product_data_v2.csv
python -m evaluation.evaluate_model --data data/evaluation_product_data_v2.csv --results-dir evaluation/results/v2

# Tærskel- og regeljustering, valideret på testsæt 3 (seed 4002)
python -m evaluation.generate_evaluation_data --seed 4002 --output data/evaluation_product_data_v3.csv
python -m evaluation.tune_threshold_and_rules            # standard: FN koster 10 x FP
python -m evaluation.tune_threshold_and_rules --cost-fn 20
```

Evalueringen sammenligner fire modeller:
- **Baseline:** én fælles model, `models/anomaly_model.joblib`
  (gentrænes med `python -m infrastructure.ml.train_anomaly_model`).
- **Pr. type:** én model pr. produkttype, `models/anomaly_models_by_type.joblib`.
  Typen aflæses i `ProductData.category`. Ukendt kategori falder tilbage til
  den fælles model.
- **Afledte features:** Fælles model på log-transformerede mål samt volumen,
  densitet (vægt/volumen) og proportioner (højde/længde, bredde/længde).
- **Afledte features pr. type:** Samme features med én model pr. produkttype.

Alle modeller bruger samme hyperparametre (100 træer, `contamination=0.05`,
`random_state=42`) og samme træningsdata, så forskelle skyldes features og
opdeling pr. type.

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

### Testsæt 2 (nyt, seed 3001)

Afledte features blev valgt på forhånd ud fra observationerne fra testsæt 1
og er ikke justeret efter resultaterne. Alle fire modeller blev evalueret på
det nye sæt.

| Metrik | Baseline | Pr. type | Afledte | Afledte pr. type |
|---|---|---|---|---|
| Accuracy | 0,94 | 0,93 | 0,93 | 0,92 |
| Precision | 0,88 | 0,81 | 0,82 | 0,80 |
| Recall | 0,84 | 0,84 | 0,84 | 0,82 |
| F1 | 0,86 | 0,82 | 0,83 | 0,81 |
| Falsk-positiv-rate | 3,0 % | 5,0 % | 4,5 % | 5,0 % |
| ROC-AUC | 0,975 | 0,973 | 0,978 | 0,976 |
| PR-AUC | 0,94 | 0,92 | 0,94 | 0,92 |
| TP / FP / FN / TN | 42 / 6 / 8 / 194 | 42 / 10 / 8 / 190 | 42 / 9 / 8 / 191 | 41 / 10 / 9 / 190 |

F1 på testsæt 1 for sammenligning: baseline 0,85, pr. type 0,79,
afledte 0,85, afledte pr. type 0,74.

Recall pr. fejltype på testsæt 2:

| Fejltype | Baseline | Pr. type | Afledte | Afledte pr. type |
|---|---|---|---|---|
| `moderate_deviation` | 0,90 | 1,00 | 0,90 | 1,00 |
| `unit_error_mm` | 1,00 | 1,00 | 1,00 | 1,00 |
| `swapped_dimensions` | 0,90 | 1,00 | 0,90 | 1,00 |
| `weight_too_high` | 0,90 | 0,70 | 0,70 | 0,50 |
| `weight_too_low` | 0,50 | 0,50 | 0,70 | 0,60 |

## Konklusion

Hypoteserne var, at produkttype og afledte features ville løfte recall for
vægtfejl. **Ingen af dem blev bekræftet, og resultatet er det samme på begge
testsæt:**

- Den fælles baseline-model har højest eller næsthøjest F1 på begge sæt
  (0,85 og 0,86). Ingen variant er konsekvent bedre.
- Model pr. type finder alle ombyttede mål, men giver flere falske positiver.
- Afledte features giver ingen stabil gevinst: F1 er 0,85 på sæt 1 og 0,83 på
  sæt 2, mod baseline 0,85 og 0,86. `weight_too_low` stiger (0,50 til 0,70),
  men `weight_too_high` falder (0,90 til 0,70) på sæt 2.
- ROC-AUC er 0,97–0,98 for alle modeller. Modellernes rangering af
  anomalier er altså god, og forskellene ligger i tærskelværdien og i
  tilfælde tæt på grænsen.
- Forskellene er små (få indsendelser) og ligger inden for tilfældig
  variation. De bør ikke fortolkes som, at en variant er dårligere, men
  kun som, at ingen er påviseligt bedre.

**Anbefaling:** Behold den fælles baseline-model. En mulig forklaring på de
manglende vægtfejl er, at en Isolation Forest kun kan dele inden for
træningsdataenes værdiområde, så et punkt langt uden for området ikke får en
markant højere score end træningsdataenes mest ekstreme punkter. Det er en
hypotese, som ikke er testet.

Næste skridt, som skal valideres på et **tredje** nyt testsæt: justering af
tærskelværdien (`contamination`) ud fra forretningens pris for falske
positiver og negativer, eller regelbaserede grænser pr. produkttype oven på
modellen.

## Justering af tærskel og regelgrænser (testsæt 3)

Anbefalingen fra den forrige konklusion var at justere tærskelværdien ud fra
forretningens omkostninger eller lægge regelbaserede grænser oven på modellen.
Begge dele er afprøvet.

**Fremgangsmåde:** Tærskel og regelgrænse er valgt på testsæt 1 og 2
(kalibrering, 500 rækker) og målt én gang på det nye testsæt 3 (seed 4002).
Testsæt 3 er ikke brugt til valg af noget.

**Omkostningsantagelse (projektspecifik, ikke Flying Tigers tal):**
- Falsk positiv = manuel gennemgang af en korrekt indsendelse: omkostning 1.
- Overset anomali = fejlbehæftet data sendes til AX og Product Tool og skal
  rettes senere: omkostning 10.

Omkostning = 1 x FP + 10 x FN. Forholdet kan ændres med `--cost-fp` og `--cost-fn`.

**Regler:** For hver produkttype og attribut (vægt, højde, bredde, længde)
beregnes grænserne som gennemsnit ± k standardafvigelser i træningsdata.
Et produkt uden for grænserne markeres som anomali, uanset modellens vurdering.
k vælges blandt 3, 4 og 5 på kalibreringssættet.

| Strategi | Tærskel | k | FP | FN | Recall | Precision | F1 | Omkostning |
|---|---|---|---|---|---|---|---|---|
| A. Standardtærskel (baseline) | 0,000 | – | 15 | 9 | 0,82 | 0,73 | 0,77 | 105 |
| B. Omkostningsoptimal tærskel | −0,027 | – | 35 | 2 | 0,96 | 0,58 | 0,72 | 55 |
| C. Kun regler | – | 3 | 3 | 2 | 0,96 | 0,94 | 0,95 | **23** |
| D. Regler + standardtærskel | 0,000 | 3 | 17 | 1 | 0,98 | 0,74 | 0,84 | 27 |
| E. Regler + optimal tærskel | 0,071 | 3 | 3 | 2 | 0,96 | 0,94 | 0,95 | **23** |

Følsomhed for tærsklen alene (strategi B) ved forskelligt forhold mellem
omkostning for overset anomali og falsk positiv (testsæt 3):

| FN : FP | Optimal tærskel | FP | FN | Omkostning | Baseline-omkostning |
|---|---|---|---|---|---|
| 1 : 1 | 0,001 | 14 | 9 | 23 | 24 |
| 5 : 1 | −0,027 | 35 | 2 | 45 | 60 |
| 10 : 1 | −0,027 | 35 | 2 | 55 | 105 |
| 20 : 1 | −0,032 | 35 | 2 | 75 | 195 |

**Observationer:**
- **Tærskeljustering alene** (B) halverer omkostningen (105 til 55), men
  kun ved at flagge langt flere korrekte indsendelser (35 mod 15 falske
  positiver). Det er en afvejning, ikke en gratis forbedring, og det
  kræver, at FN virkelig er ca. 10 gange dyrere end FP.
- Ved 1 : 1 er den optimale tærskel næsten identisk med standardtærsklen
  (0,001 mod 0). Modellens standardindstilling er altså rimelig, hvis de to
  fejltyper er lige dyre.
- **Regler** (C) giver lavest omkostning (23) og fanger alle vægtfejl.
  De overser kun to ombyttede mål for krus. Højde 8 og længde 10 ligger
  inden for kruset normale grænser, så kun modellen kan opdage dem.
- Regler + tærskel (E) giver samme resultat som regler alene, fordi den
  optimale tærskel på kalibreringssættet bliver så høj, at modellen næsten
  ikke tilføjer noget. D (regler + standardtærskel) fanger ét ekstra tilfælde
  (FN 1) på bekostning af 14 ekstra falske positiver.
- k = 3 er kanten af det afprøvede interval (3, 4, 5). Et lavere k kunne
  muligvis være bedre, men er ikke afprøvet.
- Testsæt 3 er støjfuldt: baseline har 15 falske positiver (7,5 %) mod 7 og 6
  på sæt 1 og 2. Absolutte tal bør derfor ikke sammenlignes på tværs af sæt.

**Vigtigt forbehold, som afgør, hvordan resultatet må bruges:** Reglerne er
skabt ud fra den samme antagelse som testdata: normale produkter varierer
med 10 % standardafvigelse omkring kendte gennemsnit, og anomalierne er
konstrueret som store afvigelser fra dem. Reglerne kender derfor i praksis
den proces, der har skabt testdata, og resultatet (F1 0,95) er **et
øvre estimat**. Det viser, at regelgrænser pr. type kan supplere modellen
godt i princippet, men ikke hvor godt det virker på Flying Tigers faktiske
data. Dér skal grænserne baseres på rigtige produktspecifikationer og
valideres på rigtige, labelede data.

**Anbefaling:**
1. Brug regelgrænser pr. produkttype som første filter og modellen som
   supplement til fejl, der ligger inden for normale grænser, fx ombyttede
   mål.
2. Fastsæt tærsklen ud fra forretningens faktiske omkostninger. Standardtærsklen
   er fornuftig, hvis falske positiver og oversete anomalier er lige dyre.
3. Valider på reelle data, før løsningen bruges.

## Samlet konklusion: vi ændrer ikke main-koden

Ud fra de tre testsæt konkluderer vi, at **den eksisterende model i main
(én fælles Isolation Forest på de fire rå mål) ikke ændres**:

| Variant | Resultat sammenlignet med den eksisterende model |
|---|---|
| Model pr. produkttype | Lavere F1 på begge testsæt, flere falske positiver |
| Afledte features | Ingen stabil gevinst: F1 0,85 / 0,83 mod 0,85 / 0,86 |
| Afledte features pr. type | Lavest F1 på begge testsæt |
| Justeret tærskel | Færre oversete anomalier, men 35 mod 15 falske positiver. Kun relevant, hvis en overset anomali er langt dyrere end en falsk alarm. |

Ingen modelvariant er påviseligt bedre end den eksisterende model, og den er
samtidig den enkleste at forklare og vedligeholde. Den har høj ROC-AUC
(0,97) på alle tre sæt, så den adskiller normale og afvigende produkter godt.

Regelgrænser pr. produkttype gav den laveste omkostning, men vi indfører dem
ikke endnu. Resultatet er et øvre estimat, fordi reglerne bygger på samme
antagelser som de syntetiske testdata (se forbeholdet ovenfor). Det bør
først vurderes igen, når grænserne kan baseres på Flying Tigers egne
produktspecifikationer og valideres på rigtige, labelede data.

Denne gren **tilføjer kun** evaluering, testdata, resultater og alternative
modeller. Den ændrer ikke eksisterende kode i main.

## Begrænsninger

- Testdata er syntetisk og skrevet af gruppen.
- Testsættet bruger samme produktprofiler som træningsdata, så resultatet
  er et optimistisk scenarie.
- Resultaterne gælder kun de committede modeller.
- **Undgå at justere modellen ud fra et testsæt.** Gør man det, er sættet
  ikke længere uafhængigt, og resultatet bliver for optimistisk. Testsæt 1
  og 2 er brugt til sammenligning og kalibrering, testsæt 3 kun til endelig måling. Generér et nyt sæt med en anden
  seed (`--seed`), før eventuelle justeringer valideres.
- Med 40 normale indsendelser pr. type er små forskelle i falske positiver
  inden for tilfældig variation.
