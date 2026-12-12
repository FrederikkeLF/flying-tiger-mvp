# Flying Tiger – Product Data Quality

## Projektbeskrivelse

Dette projekt er udviklet som en del af eksamensopgaven
på 6. semester af professionsbacheloruddannelsen
i Økonomi og IT.

Formålet er at udvikle en MVP, der demonstrerer,
hvordan Flying Tiger Copenhagen kan automatisere
kvalitetssikring og overførsel af produktdata på tværs
af eksisterende IT-systemer.

Løsningen tager udgangspunkt i Domain-Driven Design
(DDD) og Hexagonal Architecture.

## Projektets afgrænsning

- Business Domain: Consumer Goods Retail
- Supporting Subdomain: Product Data Management
- Bounded Context: Product Data Quality

## Projektstruktur

- `domain/` – Domænemodel og forretningsregler.
- `application/` – Use cases og koordinering.
- `infrastructure/` – Database og eksterne integrationer.
- `main.py` – API-applikation.
- `requirements.txt` – Python-pakker og versionsnumre.
- `api/` – API-modeller og konvertering mellem API og domænemodel.
application/
    assess_product_anomaly.py

data/
    synthetic_product_data.csv

domain/
    anomaly_detection_service.py

infrastructure/
    ml/
        __init__.py
        generate_training_data.py
        train_anomaly_model.py
        isolation_forest_adapter.py

models/
    anomaly_model.joblib

## Installation

### 1. Klon repository

```bash
git clone https://github.com/FrederikkeLF/flying-tiger-mvp.git
cd flying-tiger-mvp
```

### 2. Opret virtuelt Python-miljø

```bash
python3 -m venv .venv
```

Aktivering på macOS:

```bash
source .venv/bin/activate
```

Aktivering på Windows (PowerShell):

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Installér dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Start API

```bash
python -m uvicorn main:app --reload --port 8001
```

Swagger-dokumentation:

http://127.0.0.1:8001/docs

## API-endpoints

| Metode | Endpoint | Formål |
|---|---|---|
| GET | / | API-information |
| GET | /health | Kontrollerer systemets tilgængelighed |
| GET | /submissions | Henter alle produktindsendelser |
| POST | /submissions | Opretter en produktindsendelse |
| GET | /submissions/{submission_id} | Henter en specifik indsendelse |
| POST | /submissions/ax | Modtager simulerede AX-data |
| POST | /submissions/product-tool | Modtager simulerede Product Tool-data |
| POST | /submissions/{submission_id}/validate | Gennemfører regelbaseret kvalitetssikring |
- POST /submissions/{submission_id}/assess-anomaly
  - Gennemfører ML-baseret anomalivurdering af
    regelbaseret validerede produktdata.

    ## Machine Learning og anomalidetektion

Løsningen anvender Isolation Forest fra Scikit-learn
til identificering af statistisk usædvanlige produktdata.

Modellen er trænet på 1.000 syntetiske produktobservationer
med følgende fire inputvariabler:

- Vægt i gram
- Højde i centimeter
- Bredde i centimeter
- Længde i centimeter

Isolation Forest anvendes som en unsupervised
Machine Learning-model, der identificerer afvigelser
uden behov for på forhånd klassificerede anomalier.

Modellen er integreret gennem AnomalyDetectionService,
som fungerer som en Outbound Port i domænelaget.

IsolationForestAdapter fungerer som den konkrete
implementering i Infrastructure-laget.

Application Service AssessProductAnomaly koordinerer
anomalivurderingen, mens ProductSubmission håndhæver
forretningsreglerne og afgør indsendelsens status.

Produkter uden identificerede anomalier godkendes
automatisk, mens identificerede anomalier kræver
manuel gennemgang.

### Generering af træningsdata og træning af modellen

Træningsdata kan genereres med:

    python -m infrastructure.ml.generate_training_data

Modellen kan trænes med:

    python -m infrastructure.ml.train_anomaly_model

Den trænede model gemmes i models/anomaly_model.joblib.

### Evaluering af modellen

Modellen blev indledningsvist afprøvet på seks
konstruerede testobservationer, hvoraf fem blev
klassificeret som forventet.

Efter integration i REST API'et blev syv manuelle
integrationstests gennemført med succes.

Modellen er trænet på syntetiske data, og resultaterne
kan derfor ikke generaliseres til Flying Tigers
faktiske produktdata uden yderligere evaluering.

## Implementeringsstatus

- [x] Projektopsætning
- [x] Git og GitHub
- [x] FastAPI og Swagger
- [x] Grundlæggende arkitekturstruktur
- [x] ProductSubmission – Aggregate Root
- [x] ProductData – Value Object
- [x] SubmissionStatus – Enum
- [x] ValidationService – Domain Service
- [x] Grundlæggende Business Rules og Invariants
- [x] Domænelogik for manuel godkendelse og afvisning
- [x] Encapsulation
- [x] Domain Events
- [x] Repositories og Ports
- [x] In-Memory Repository
- [x] Application Service – SubmitProductData
- [x] API Request og Response Models
- [x] Produktindsendelse via API
- [x] Hentning af produktindsendelser via API
- [x] Teknisk API-validering og HTTP-fejlhåndtering
- [x] Anti-Corruption Layer (ACL)
- [x] Application Service til domænevalidering
- [x] Integration af regelbaseret validering i REST API
- [ ] MySQL
- [x] Machine Learning
- [ ] Event-Driven Integration
- [ ] Power BI
- [ ] Docker
- [ ] Automatiserede tests
- [ ] CI/CD

## Nuværende begrænsninger

Domænemodellen er foreløbig testet gennem manuelle
funktionstests i Python.

Der er endnu ikke etableret integration til AX
eller Product Tool.

Produktattributter og forretningsregler er
projektspecifikke antagelser til brug i MVP'en.

Domain Events registreres automatisk i ProductSubmission
ved betydningsfulde domænehændelser.

Hændelserne opbevares foreløbig i hukommelsen.
Persistent event-lagring og videreformidling gennem
en message broker er endnu ikke implementeret.

Produktindsendelser kan gemmes, hentes og opdateres
gennem et Repository Interface og en In-Memory Adapter.

Lagringen er midlertidig, og data forsvinder,
når applikationen lukkes. Permanent lagring
i MySQL er endnu ikke implementeret.

Produktindsendelser kan oprettes og hentes gennem
REST API'et, som er testet manuelt i Swagger.

Regelbaseret domænevalidering er integreret i REST API'et
gennem Application Service ValidateProductData.

Produktindsendelser oprettes med status RECEIVED.
Valideringen aktiveres foreløbig manuelt gennem et
separat API-endpoint.

Indsendelser med valideringsfejl får status PENDING_REVIEW,
mens fejlfrie indsendelser forbliver i VALIDATING,
indtil anomalivurderingen er gennemført.

Automatisk aktivering af valideringen, Machine Learning
og videreformidling af Domain Events er endnu ikke
integreret i behandlingsflowet.

Anti-Corruption Layer er implementeret med separate
translators til simulerede AX- og Product Tool-data.

Eksterne feltnavne og måleenheder standardiseres til
domænets fælles ProductData Value Object.

Begge systemformater kan modtages gennem REST API'et
og behandles af samme Application Service.

Systemformaterne er projektspecifikke antagelser.
Der er ikke etableret forbindelse til Flying Tigers
faktiske systemer.

Sammenligning af uoverensstemmelser, sammenlægning
af produktdata og automatisk synkronisering mellem
systemerne er endnu ikke implementeret.

ML-baseret anomalivurdering er implementeret med
en trænet Isolation Forest-model og integreret
i REST API'et.

Modellen er trænet på syntetiske produktdata og
er endnu ikke evalueret på faktiske produktdata
fra Flying Tiger.

Regelbaseret validering og anomalivurdering
aktiveres fortsat manuelt gennem separate
API-endpoints.

Automatisk orkestrering af behandlingsflowet
og videreformidling af Domain Events er endnu
ikke implementeret.

API'et er afhængigt af, at den trænede modelfil
er tilgængelig ved initialisering.

## Gruppemedlemmer

- Frederikke
- Samira
- Apurba
- Olivia
- Doha

## Anvendelse af AI

Generativ AI, herunder ChatGPT, anvendes som
støtteværktøj til kodeudvikling, fejlfinding,
faglig sparring og dokumentation.

Gruppen har ansvar for at gennemgå, forstå,
teste og kvalitetssikre den genererede kode.

Dette afsnit opdateres løbende.