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
- [ ] Machine Learning
- [ ] Event-Driven Integration
- [ ] Power BI
- [ ] Docker
- [ ] Automatiserede tests
- [ ] CI/CD

## Nuværende begrænsninger

Domænemodellen er foreløbig testet gennem manuelle
funktionstests i Python.

ML-resultater simuleres på nuværende tidspunkt,
og publicering er implementeret som et statusskift.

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