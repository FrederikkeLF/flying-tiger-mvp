# Flying Tiger – Product Data Quality

## Projektbeskrivelse

Projektet er udviklet som en del af eksamensopgaven på 6. semester af professionsbacheloruddannelsen i Økonomi og IT.

Formålet er at udvikle en MVP, der demonstrerer, hvordan Flying Tiger Copenhagen kan automatisere kvalitetssikring og overførsel af produktdata på tværs af eksisterende IT-systemer. Løsningen tager udgangspunkt i Domain-Driven Design (DDD), Hexagonal Architecture og en kombination af regelbaseret validering og Machine Learning.

MVP'en anvender simulerede systemformater og syntetiske produktdata. Der er ikke etableret forbindelse til virksomhedens faktiske systemer.

## Projektets afgrænsning

- Business Domain: Consumer Goods Retail
- Supporting Subdomain: Product Data Management
- Bounded Context: Product Data Quality

## Arkitektur og behandlingsflow

Domænelaget indeholder `ProductSubmission` som Aggregate Root, `ProductData` som Value Object, `SubmissionStatus` som Enum og `ValidationService` som Domain Service. Aggregate Root håndhæver forretningsregler, statusskift og registrering af Domain Events.

Application Services koordinerer modtagelse, regelbaseret validering, anomalivurdering, manuel godkendelse, afvisning og publicering. De afhænger af abstrakte Ports frem for konkrete database- og ML-teknologier. Infrastructure-laget implementerer disse Ports gennem Adapters. `main.py` fungerer som Composition Root, hvor de konkrete komponenter tilknyttes gennem Dependency Injection.

```mermaid
flowchart TD
    A[Simuleret AX / Product Tool] --> B[Anti-Corruption Layer]
    B --> C[SubmitProductData]
    C --> D[RECEIVED]
    D -->|ProductDataReceived| E[ValidateProductData]
    E -->|Valideringsfejl| F[PENDING_REVIEW]
    E -->|Ingen fejl| G[VALIDATING]
    G -->|ProductDataValidated| H[AssessProductAnomaly / Isolation Forest]
    H -->|Anomali| F
    H -->|Ingen anomali| I[APPROVED]
    F -->|Manuel godkendelse ved fejlfri validering og ML-vurdering| I
    F -->|Manuel afvisning| K[REJECTED]
    I -->|Automatisk publicering| L[PUBLISHED]
    C -.-> J[(MySQL)]
    E -.-> J
    H -.-> J
    I -.-> J
    K -.-> J
    L -.-> J
```

Validering, anomalivurdering og intern publicering aktiveres automatisk af Event Worker. Manuel godkendelse og afvisning simuleres gennem Swagger. De eksisterende manuelle behandlingsendpoints bevares til kontrollerede tests med worker stoppet.

### Anti-Corruption Layer (ACL)

Separate translators standardiserer simulerede AX- og Product Tool-data til domænets fælles `ProductData` Value Object. Eksterne feltnavne og måleenheder oversættes, eksempelvis AX-vægt i kilogram til gram. Begge formater behandles af samme Application Service.

## Projektstruktur

Nedenstående viser projektets centrale mapper og filer (ikke en udtømmende filoversigt).

```text
flying-tiger-mvp/
├── api/   
├── docker-compose.test.yml
├── docker-compose.deploy.yml
├── requirements-dev.txt                           # API-modeller og konvertering
├── application/                      # Application Services
│   ├── submit_product_data.py
│   ├── validate_product_data.py
│   ├── assess_product_anomaly.py
│   ├── approve_product_submission.py
│   ├── reject_product_submission.py
│   ├── publish_product_data.py
│   └── events/
│       ├── __init__.py
│       ├── event_dispatcher.py
│       ├── event_handlers.py
│       └── event_processor.py
├── data/
│   └── synthetic_product_data.csv
├── database/
│   ├── schema.sql
│   └── migrations/
│       └── 001_event_processing.sql
├── domain/                           # Domænemodel, regler og Ports
│   ├── product_data.py
│   ├── product_submission.py
│   ├── submission_status.py
│   ├── validation_service.py
│   ├── domain_events.py
│   ├── product_submission_repository.py
│   ├── anomaly_detection_service.py
│   └── event_repository.py
├── infrastructure/
│   ├── acl/                          # Translators til eksterne formater
│   ├── database/
│   │   ├── connection.py
│   │   ├── mysql_submission_repository.py
│   │   └── mysql_event_repository.py
│   ├── ml/
│   │   ├── generate_training_data.py
│   │   ├── train_anomaly_model.py
│   │   └── isolation_forest_adapter.py
│   └── in_memory_submission_repository.py
├── models/
│   └── anomaly_model.joblib
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── e2e/
│   ├── __init__.py
│   ├── test_mysql_rollback.py
│   ├── test_mysql_integration.py
│   ├── test_event_retry.py
│   └── test_event_dead_letter.py
├── .env.example
├── .gitignore
├── .dockerignore
├── Dockerfile
├── docker-compose.yml
├── main.py
├── event_worker.py
├── requirements.txt
└── README.md
├── .github/
│   └── workflows/
│       ├── ci.yml
│       └── cd.yml
```

## Installation og lokal opstart

### Forudsætninger

- Git og adgang til det private GitHub-repository.
- Python 3.12 (udviklingen er gennemført med Python 3.12.6).
- Docker Desktop eller tilsvarende Docker Engine med Docker Compose.
- Ledige lokale porte 8001 (API) og 3307 (MySQL), eller tilpasset konfiguration.

### Anbefalet opstart med Docker Compose

Hele applikationen er containeriseret og består af tre services: FastAPI, Event Worker og MySQL.

Klon repositoryet, og anvend `feature/ci-cd`, indtil ændringerne er merget til main.

Kopiér `.env.example` til `.env`, og konfigurér de nødvendige miljøvariabler og adgangskoder.

Start Docker Desktop, og kør følgende fra projektets rodmappe:

```bash
docker compose up -d --build
```

Kontrollér containerne:

```bash
docker compose ps
```

Swagger er tilgængelig på http://127.0.0.1:8001/docs.

Logs kan undersøges med:

```bash
docker compose logs --tail=30 api
docker compose logs --tail=30 worker
```

Hele applikationen kan stoppes med:

```bash
docker compose down
```

Det permanente datavolumen bevares. Anvend ikke `docker compose down -v`, medmindre databasen bevidst skal slettes.

De efterfølgende instruktioner beskriver alternativ lokal Python-afvikling. Lokal afvikling må ikke kombineres med en aktiv containeriseret Event Worker.

### 1. Klon repository

```bash
git clone https://github.com/FrederikkeLF/flying-tiger-mvp.git
cd flying-tiger-mvp
```

Mens Pull Requests afventer merge, skal den relevante feature branch anvendes for at få den nyeste implementering.s For den aktuelle CI/CD-version.:

```bash
git switch feature/ci-cd
```

Når ændringerne er merget, kan den samlede løsning anvendes fra `main`.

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

### 4. Konfigurér miljøvariabler

Kopiér `.env.example` til `.env` i projektets rod.

macOS/Linux:

```bash
cp .env.example .env
```

Windows (PowerShell):

```powershell
Copy-Item .env.example .env
```

Erstat begge adgangskode-placeholders med forskellige stærke, lokale adgangskoder. Behold som udgangspunkt følgende konfiguration:

```dotenv
MYSQL_DATABASE=flying_tiger
MYSQL_USER=flying_tiger_app
MYSQL_PASSWORD=your_password_here
MYSQL_ROOT_PASSWORD=your_root_password_here
DB_HOST=127.0.0.1
DB_PORT=3307
```

`.env` må ikke committes. `.env.example` indeholder kun skabelonværdier. Ændringer af adgangskoder i `.env` ændrer ikke automatisk brugernes adgangskoder i en allerede initialiseret MySQL-database.

### 5. Start MySQL

Start Docker, og kør fra projektets rod:

```bash
docker compose config --quiet
docker compose up -d db
docker compose ps
```

Kontrollér, at databasen er startet og har status `healthy`. MySQL initialiserer tabellerne fra `database/schema.sql` ved første opstart med et tomt datavolumen.

### Opgradering af en eksisterende database

Kun hvis `domain_events` stadig har de oprindelige fire kolonner: stop API og worker, tag en verificeret dump-sikkerhedskopi uden for repositoryet, og afvikl migrationen én gang fra projektets rod:

```bash
docker compose exec -T db sh -c 'mysql -u root -p"$MYSQL_ROOT_PASSWORD" flying_tiger' < database/migrations/001_event_processing.sql
```

Kontrollér `DESCRIBE domain_events`, rækkeantal og event-status før og efter. Historiske events markeres som `processed` for at undgå automatisk genbehandling; dette er ikke dokumentation for faktisk worker-behandling. Nye events får `pending`. Migrationen er ikke idempotent. Nye installationer anvender det opdaterede schema og skal ikke køre migrationen. MySQL DDL kan ikke generelt rulles tilbage med en almindelig transaktionsrollback.

### 6. Klargør ML-modellen

Den trænede model skal være tilgængelig i `models/anomaly_model.joblib`, når API'et startes. Modellen kan genskabes med følgende kommandoer:

```bash
python -m infrastructure.ml.generate_training_data
python -m infrastructure.ml.train_anomaly_model
```

Anvend kun betroede modelfiler, da Joblib deserialiserer Python-objekter.

### 7. Start API

```bash
python -m uvicorn main:app --reload --port 8001
```

Swagger-dokumentation: [http://127.0.0.1:8001/docs](http://127.0.0.1:8001/docs)

### 8. Start Event Worker

Åbn en anden terminal i projektets rod med det virtuelle miljø aktiveret:

```bash
python event_worker.py
```

Kør kun én worker. Den indlæser ML-modellen og poller MySQL med to sekunders pause mellem behandlingsrunder. Stop worker med `Ctrl+C`.

API'et og worker kører lokalt i separate Python-processer, mens databasen kører i Docker. Stop API'et med `Ctrl+C`. Databasen kan stoppes med `docker compose stop db`. Undgå `docker compose down -v`, medmindre det er hensigten at slette projektets datavolumen og indhold.

## API-endpoints

| Metode | Endpoint | Formål |
|---|---|---|
| GET | `/` | API-information |
| GET | `/health` | Grundlæggende health-endpoint (ikke en dokumenteret database-readiness-test) |
| GET | `/submissions` | Henter alle produktindsendelser, nyeste først |
| POST | `/submissions` | Opretter en produktindsendelse i domænets format |
| GET | `/submissions/{submission_id}` | Henter en specifik indsendelse |
| POST | `/submissions/ax` | Modtager simulerede AX-data |
| POST | `/submissions/product-tool` | Modtager simulerede Product Tool-data |
| POST | `/submissions/{submission_id}/validate` | Gennemfører regelbaseret kvalitetssikring |
| POST | `/submissions/{submission_id}/assess-anomaly` | Gennemfører ML-baseret anomalivurdering efter fejlfri validering |
| POST | `/submissions/{submission_id}/approve` | Manuel godkendelse af en regelvalideret anomali |
| POST | `/submissions/{submission_id}/reject` | Manuel afvisning af en indsendelse til gennemgang |
| POST | `/submissions/{submission_id}/publish` | Intern publicering af godkendte produktdata |

### Eksempel på behandlingsflow i Swagger

1. Opret en indsendelse gennem `POST /submissions/ax` med følgende simulerede data:

```json
{
  "ItemId": "FT-DEMO-001",
  "ItemName": "Halloween Mug",
  "VendorId": "SUP-001",
  "ItemGroup": "Kitchen",
  "Material": "Ceramic",
  "NetWeight": 0.35,
  "Height": 10,
  "Width": 8,
  "Length": 8
}
```

2. Kopiér `submission_id` fra HTTP 201-svaret (`received`).
3. Lad worker behandle hændelserne automatisk. Kald ikke `/validate`, `/assess-anomaly` eller `/publish` manuelt.
4. Hent indsendelsen via `GET /submissions/{submission_id}`. Forvent `published` efter nogle sekunder for dette normale produkt. Ved valideringsfejl eller anomali forventes `pending_review`.
5. En regelvalideret anomali kan godkendes via `/approve`, hvorefter worker publicerer internt. Afvisning via `/reject` stopper behandlingen. Obligatoriske valideringsfejl kan ikke tilsidesættes.

HTTP 404 anvendes ved ukendte indsendelser, HTTP 409 ved ugyldige behandlingsforsøg og HTTP 422 ved teknisk ugyldige request-data. Regelbaserede valideringsfejl kan give HTTP 200 med status `pending_review`, fordi selve behandlingen er gennemført korrekt.

## Human-in-the-loop og intern publicering

De tre nye Application Services `ApproveProductSubmission`, `RejectProductSubmission` og `PublishProductData` henter aggregatet gennem Repository Port, aktiverer domænemetoden og gemmer resultatet. Forretningsreglerne ligger fortsat i Aggregate Root.

| Handling | Forudsætning | Ny status | Domain Event |
|---|---|---|---|
| Manuel godkendelse | PENDING_REVIEW, gennemført fejlfri validering og anomaly score | APPROVED | ProductDataApproved |
| Afvisning | PENDING_REVIEW | REJECTED | ProductDataRejected |
| Publicering | APPROVED | PUBLISHED | ProductDataPublished |

Medarbejderen kan acceptere en statistisk anomali, men kan ikke tilsidesætte obligatoriske valideringsfejl. Anomaly score og valideringsfejl bevares. Ugyldige handlinger returnerer HTTP 409, og ukendte indsendelser returnerer HTTP 404. Status og nye hændelser lagres atomisk i MySQL. Publicering er intern frigivelse, ikke overførsel til AX eller Product Tool.

## Machine Learning og anomalidetektion

Løsningen anvender Isolation Forest fra Scikit-learn til identificering af statistisk usædvanlige produktdata. Modellen er trænet på 1.000 syntetiske observationer fordelt på fem produktprofiler. De fire inputvariabler er vægt i gram, højde, bredde og længde i centimeter.

Isolation Forest er en unsupervised Machine Learning-model, der identificerer afvigelser uden behov for på forhånd klassificerede anomalier. Træningen anvender en fast random seed og en contamination-parameter på 0,05 som projektspecifik antagelse, ikke som et estimat af virksomhedens faktiske fejlrate.

`AnomalyDetectionService` fungerer som Outbound Port i domænelaget, mens `IsolationForestAdapter` er den konkrete implementering i Infrastructure-laget. `AssessProductAnomaly` koordinerer vurderingen, og `ProductSubmission` håndhæver forretningsreglerne og afgør indsendelsens status.

Modellens decision score vendes i adapteren, så en højere `anomaly_score` repræsenterer en mere usædvanlig observation. En positiv score svarer til en identificeret anomali. Scoren er ikke en sandsynlighed. `null` betyder, at vurderingen endnu ikke er gennemført.

Fejlfrie indsendelser uden identificerede anomalier godkendes automatisk. Identificerede anomalier sendes til manuel gennemgang. Indsendelser med regelbaserede valideringsfejl må ikke anomalivurderes.

### Evaluering af modellen

Modellen blev afprøvet på seks konstruerede testobservationer, hvoraf fem blev klassificeret som forventet. Én forventet anomali blev ikke identificeret (False Negative). Syv manuelle integrationstests af API-funktionaliteten blev efterfølgende gennemført med succes.

De seks observationer er ikke et repræsentativt testdatasæt. Resultaterne kan derfor ikke anvendes som et generelt mål for modellens præcision eller overføres direkte til Flying Tigers faktiske produktdata. Modellen tager ikke produktkategori med som inputvariabel.

## MySQL og permanent datalagring

MySQL 8.4 fungerer som operationel database (OLTP). Databasen kører i en separat Docker-container med et navngivet volume (`mysql_data`) til permanent datalagring.

### Operationel datamodel

| Tabel | Formål |
|---|---|
| `product_submissions` | Produktdata, identitet, status, valideringstilstand, anomaly score og tidsstempler |
| `validation_errors` | Regelbaserede valideringsfejl i deres oprindelige rækkefølge |
| `domain_events` | Historik over registrerede domænehændelser |

```mermaid
erDiagram
    PRODUCT_SUBMISSIONS ||--o{ VALIDATION_ERRORS : har
    PRODUCT_SUBMISSIONS ||--o{ DOMAIN_EVENTS : registrerer
    PRODUCT_SUBMISSIONS {
        char submission_id PK
        varchar sku
        varchar product_name
        varchar supplier_id
        varchar category
        varchar material
        double weight_g
        double height_cm
        double width_cm
        double length_cm
        enum status
        boolean validation_completed
        double anomaly_score
        datetime created_at
        datetime updated_at
    }
    VALIDATION_ERRORS {
        bigint error_id PK
        char submission_id FK
        varchar error_message
        int error_order
    }
    DOMAIN_EVENTS {
        char event_id PK
        char submission_id FK
        varchar event_type
        datetime occurred_at
        enum processing_status
        datetime processed_at
        int attempt_count
        varchar last_error
        datetime next_retry_at
    }
```

En produktindsendelse kan have nul eller flere valideringsfejl og Domain Events. Mangelfulde produktattributter kan lagres som NULL, så domænets kvalitetsregler kan identificere fejlene. SKU er ikke unik, da flere indsendelser kan vedrøre samme produkt. Tidsstempler gemmes i UTC.

Den operationelle datamodel er ikke det analytiske Star Schema, som senere anvendes til BI.

### Repository Pattern og Data Mapping

`ProductSubmissionRepository` er den fælles Outbound Port. `MySQLSubmissionRepository` implementerer `save()`, `get_by_id()` og `get_all()` og oversætter mellem relationelle data og domæneobjekter. Den tidligere `InMemorySubmissionRepository` bevares til tests uden database.

`ProductSubmission.reconstitute()` genskaber eksisterende Aggregate Roots med deres identitet, tilstand og tidsstempler uden at generere nye Domain Events. Dermed holdes domænet uafhængigt af SQL og MySQL (Persistence Ignorance).

MySQL-adapteren anvendes nu i REST API'et uden ændringer i de eksisterende Application Services. `get_all()` henter produktindsendelser og valideringsfejl gennem to SQL-forespørgsler for at undgå gentagne opslag pr. indsendelse.

### Transaktioner og Domain Events

`save()` anvender UPSERT til oprettelse eller opdatering af en produktindsendelse. Produktdata, valideringsfejl og ventende Domain Events gemmes i én samlet databasetransaktion. Ved fejl foretages rollback, og ventende events bevares i aggregatet. Efter vellykket commit tømmes listen over ventende events.

Event ID er Primary Key og understøtter beskyttelse mod eventdubletter. Hændelser lagres atomisk med aggregatet og fungerer også som en persistent databasebaseret event-kø. Dette er et outbox-lignende mønster, ikke Event Sourcing eller en ekstern message broker.

## Event-Driven Integration

`event_worker.py` fungerer som separat Composition Root. `MySQLEventRepository` implementerer `EventRepository`, `EventProcessor` koordinerer behandling og fejl, og `EventDispatcher` aktiverer registrerede handlers. Handlers genbruger eksisterende Application Services. API og worker kommunikerer indirekte gennem MySQL (Temporal Decoupling).

```mermaid
flowchart TD
    A[REST API] --> B[(MySQL: produktdata og events)]
    B -->|Polling| C[Event Worker]
    C --> D[Event Processor]
    D --> E[Event Dispatcher]
    E --> F[Validation Handler]
    E --> G[Anomaly Handler]
    E --> H[Publication Handler]
    F --> I[Application Services]
    G --> I
    H --> I
    I -->|Atomisk lagring af tilstand og nye events| B
    D -->|Behandlingstilstand| B
```

| Hændelse | Handler / handling |
|---|---|
| ProductDataReceived | ValidationHandler: regelbaseret validering |
| ProductDataValidated | AnomalyHandler: ML ved fejlfri validering |
| ProductDataApproved | PublicationHandler: intern publicering |
| Øvrige hændelser | Ingen automatisk handling; registreres som behandlet |

### Behandlingstilstand og robusthed

| Felt | Betydning |
|---|---|
| processing_status | pending, processed, failed eller dead_letter |
| processed_at | UTC-tidspunkt for afsluttet behandling |
| attempt_count | Antal registrerede mislykkede forsøg |
| last_error | Seneste behandlingsfejl |
| next_retry_at | Tidspunkt for næste forsøg |

Worker henter op til 100 hændelser pr. runde. Handlerfejl medfører retry efter 10 sekunder; efter tre registrerede fejl isoleres eventet som `dead_letter`. Hændelsen bevares til manuel undersøgelse. Succes markeres først efter handlerens gennemførelse. Hvis markeringen fejler, kan samme event leveres igen. Statuskontroller i handlers beskytter mod gentagen sekventiel behandling. Dette er ikke en exactly-once-garanti. Én worker og ingen samtidige manuelle ændringer af samme indsendelse er forudsætninger.

Historiske events fra migrationen kan have `processed` uden `processed_at`. De er undtaget fra automatisk behandling. Der er ikke implementeret automatisk genbehandling af dead letters eller en separat broker.

### Teknisk automatiseringsgrad

| Scenarie | Manuelle POST-requests før | Efter | Reduktion |
|---|---:|---:|---:|
| Normalt produkt | 4 | 1 | 75 % |
| Accepteret anomali | 5 | 2 | 60 % |

Tallene beskriver MVP'ens API-flow, ikke målte tids- eller omkostningsbesparelser i Flying Tigers faktiske proces.

### Sikkerhed

- Databaseoplysninger indlæses fra miljøvariabler med `python-dotenv`.
- Lokale adgangskoder udelades fra Git gennem `.gitignore`.
- Applikationen anvender en separat databasebruger frem for root (Principle of Least Privilege på databaseniveau).
- MySQL-porten eksponeres kun på lokal loopback-adresse, som standard `127.0.0.1:3307`.
- Parameteriserede SQL-forespørgsler reducerer risikoen for SQL Injection.
- Foreign Keys understøtter referentiel integritet, og transaktioner understøtter atomisk lagring.

Dette er en lokal udviklingsopsætning og ikke en fuldstændig produktionssikkerhedsløsning.

## Containerisering og Docker Architecture

Applikationen anvender Docker Compose til koordinering af tre separate containere.

| Service | Container | Formål |
|---|---|---|
| api | flying-tiger-api | FastAPI og REST API |
| worker | flying-tiger-worker | Automatisk event-behandling |
| db | flying-tiger-db | MySQL og permanent datalagring |

API og Event Worker anvender samme Docker Image baseret på Python 3.12-slim, men afvikles som separate processer med forskellige startkommandoer.

```mermaid
flowchart TD
    U[Swagger / API Client]
    subgraph Docker Compose
        A[FastAPI Container]
        W[Event Worker Container]
        D[(MySQL Container)]
        A -->|db:3306| D
        W -->|db:3306| D
    end
    U -->|127.0.0.1:8001| A
    D --> V[(Persistent Volume)]
```

### Docker Networking

API og Event Worker kommunikerer med MySQL gennem Docker Compose-netværket. Servicenavnet `db` fungerer som internt hostname.

Den eksisterende databaseadapter understøtter både lokal og containeriseret afvikling gennem miljøvariabler uden ændringer i applikationskoden.

### Sikkerhed og drift

- API og Event Worker afvikles med en bruger uden root-rettigheder.
- `.dockerignore` udelader lokale miljøvariabler, Git-historik og udviklingsfiler fra build context.
- Databaseoplysninger tilføres ved opstart gennem miljøvariabler.
- API og Worker modtager ikke MySQLs root-adgangskode.
- API og MySQL eksponeres kun på computerens lokale loopback-adresse.
- API og Worker afventer MySQLs health check ved opstart.
- API og MySQL har health checks.
- Containerne anvender restart-politikken `unless-stopped`.
- MySQL-data bevares i det navngivne Docker Volume `mysql_data`.

Containeriseringen understøtter Separation of Concerns, Infrastructure as Code, Reproducibility, Portability og Recoverability.

### Verificerede containertests

| Test | Resultat |
|---|---|
| Docker Compose-konfiguration | Bestået |
| Build af Docker Image | Bestået |
| Opstart af alle tre containere | Bestået |
| Kommunikation gennem Docker Network | Bestået |
| Adgang til Swagger | Bestået |
| Hentning af eksisterende produktdata | Bestået |
| Automatisk behandlingsflow for FT-13001 | Bestået, published |
| Fjernelse og genskabelse af containere | Bestået |
| Permanent datalagring efter genskabelse | Bestået |

Testene er gennemført i det lokale udviklingsmiljø. Containerisering er ikke i sig selv dokumentation for ekstern deployment eller produktionsparathed.

## Test og kvalitetssikring

Der er gennemført manuelle domæne-, mapping-, Repository- og Swagger-tests samt scriptbaserede integrationstests i det lokale udviklingsmiljø.

| Testområde | Resultat |
|---|---|
| ML-modellens seks konstruerede observationer | 5/6 klassificeret som forventet |
| ML-integration i REST API | 7/7 manuelle tests bestået |
| Reconstitution og Data Mapping | Bestået |
| Repository: gem, hent og opdatér | Bestået |
| Permanent lagring af valideringsfejl og Domain Events | Bestået |
| Gentagen lagring uden ekstra events og oprydning efter commit | Bestået |
| Rollback ved simuleret databasefejl (Fault Injection) | Bestået |
| Samlet integration af Application Services, MySQL og ML | Bestået |
| Datalagring efter genstart af FastAPI og MySQL | Bestået |

### Human-in-the-loop: manuelle API-tests

| Testområde | Resultat |
|---|---|
| Manuel godkendelse af anomali (FT-11001) | HTTP 200, approved |
| Afvisning af mangelfulde data (FT-11002) | HTTP 200, rejected |
| Intern publicering (FT-11001) | HTTP 200, published |
| Fem ugyldige handlinger på publicerede/afviste indsendelser | HTTP 409 |
| Godkendelse af ukendt ID | HTTP 404 |
| Godkendelse og publicering ved obligatoriske fejl (FT-11003) | HTTP 409, fortsat pending_review |
| Kontrol af hændelseshistorik i MySQL | 7 + 5 + 4 = 16 forventede events, ingen ekstra events fra ugyldige handlinger |

Resultaterne er verificeret manuelt i udviklingsmiljøet via Swagger og SQL. De udgør ikke en fuldstændig test af alle statustransitioner. En tidligere testindsendelse uden SKU blev bevaret som eksempel på mangelfulde data og indgår ikke i optællingen.

### Event-drevet behandling: verificerede scenarier

| Test | Resultat i lokalt udviklingsmiljø |
|---|---|
| FT-12001: mangelfulde data | Automatisk pending_review, 4 events |
| FT-12002: anomali og manuel godkendelse | Automatisk publicering efter godkendelse, 7 events |
| FT-12003: normalt produkt | Automatisk published, 5 events |
| Samlet kontrol i MySQL | 16 forventede behandlede events |
| FT-12004: worker stoppet og genstartet | Pending bevaret, derefter published |
| Gentagen levering af tre events på FT-12004 | Fortsat 5 events, ingen ekstra domænehændelser |
| Simuleret midlertidig handlerfejl | Retry efter 10 sekunder, processed efter andet forsøg |
| Simuleret permanent handlerfejl | Dead letter efter tre fejl, ingen fjerde behandling |
| Database-migration | Eksisterende rækkeantal bevaret; nye kolonner og indeks verificeret |

Testresultater er baseret på gennemførte lokale tests. RetryTestEvent og DeadLetterTestEvent er syntetiske tekniske testhændelser og skal udelades fra almindelige forretnings-KPI'er. Tidsforskellen mellem created_at og updated_at kan inkludere manuel ventetid.

### Afvikling af integrationstests

MySQL skal køre, `.env` skal være konfigureret, dependencies installeret og ML-modellen tilgængelig. Kør fra projektets rod i det virtuelle Python-miljø:

```bash
python -m tests.test_mysql_rollback
python -m tests.test_mysql_integration
```

Stop den almindelige worker under disse tests for at undgå samtidige statusændringer. Event-testene kræver en tom aktiv event-kø og de lokale testdata (herunder FT-12004). Anvend kun udviklingsdatabasen. Kør:

```bash
python -m tests.test_event_retry
python -m tests.test_event_dead_letter
```

Testene fremprovokerer bevidst handlerfejl og bevarer tekniske testevents. Kontrollér forudsætningerne i testfilerne før afvikling; de er endnu ikke en selvstændig CI-testpakke.

Rollback-testen anvender en rigtig databaseforbindelse og simulerer en fejl under event-lagring med mocking. Den kontrollerer tilbageførsel af produktindsendelsen, valideringsfejl og hændelser samt bevarelse af ventende events.

Integrationstesten gennemfører modtagelse, validering, faktisk ML-baseret anomalivurdering og hentning gennem en ny Repository-instans. Den opretter en ny syntetisk testindsendelse ved hver afvikling; anvend derfor kun udviklings-/testdatabasen.

Python-syntaks kan kontrolleres med:

```bash
python -m compileall domain application infrastructure api tests main.py event_worker.py
```

Den udvidede automatiserede testpakke er integreret i GitHub Actions. De tidligere scriptbaserede tests bevares som supplerende lokale tests. Testresultaterne dokumenterer de afprøvede scenarier, ikke fuldstændig testdækning.

## Continuous Integration, Continuous Delivery og DevSecOps

Projektet anvender GitHub Actions til automatiseret kvalitetssikring, sikkerhedsscanning, containerisering, publicering og deployment.

### Automatiseret teststrategi

Teststrategien tager udgangspunkt i Test Pyramid med flest isolerede Unit Tests og færre omfattende End-to-End Tests.

| Testområde | Antal tests | Resultat |
|---|---:|---|
| Domain Unit Tests | 70 | Bestået |
| Application Service Tests | 20 | Bestået |
| API Integration Tests | 24 | Bestået |
| MySQL Integration Tests | 10 | Bestået |
| Machine Learning Tests | 31 | Bestået |
| Event Processing Tests | 7 | Bestået |
| End-to-End Tests | 5 | Bestået |
| **Samlet** | **167** | **Bestået** |

Den automatiserede testpakke er verificeret både lokalt og på GitHubs Linux-baserede runners. Statement Coverage udgør 92,47 % af 717 målte statements, hvoraf 663 er afviklet under testene.

Coverage-målingen omfatter ikke kodeafvikling i separate containere under End-to-End Tests. Høj testdækning er ikke ensbetydende med fuldstændig funktionel korrekthed.

### Lokal afvikling af automatiserede tests

Installér udviklings- og testafhængigheder i det virtuelle Python-miljø:

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
```

Start den isolerede MySQL-testdatabase:

```bash
docker compose -p flying-tiger-test -f docker-compose.test.yml up -d --wait
```

Afvikl Unit og Integration Tests:

```bash
python -m pytest tests/unit/ tests/integration/ --cov=domain --cov=application --cov=api --cov=infrastructure --cov=main --cov-report=term-missing
```

Generér eventuelt en HTML-baseret coverage-rapport:

```bash
python -m coverage html
```

End-to-End Tests kræver en kørende API, Event Worker og MySQL-database:

```bash
python -m pytest tests/e2e/ -v
```

E2E-testene opretter syntetiske produktindsendelser i det valgte miljø. De må ikke afvikles mod en produktionsdatabase.

Den isolerede testdatabase kan fjernes med:

```bash
docker compose -p flying-tiger-test -f docker-compose.test.yml down
```

### DevSecOps og Security Scanning

Projektet integrerer sikkerhedskontroller tidligt i udviklingsprocessen efter Shift Left Security-princippet.

| Værktøj | Formål | Verificeret resultat |
|---|---|---|
| Bandit 1.9.4 | Static Application Security Testing (SAST) | Ingen rapporterede fund |
| pip-audit 2.10.1 | Software Composition Analysis (SCA) | Ingen kendte sårbarheder fundet |
| pip check | Kontrol af dependency-kompatibilitet | Ingen konflikter |
| Container Security Verification | Kontrol af non-root-bruger og fravær af `.env` | Bestået |

Bandit har undersøgt 1.481 kodelinjer uden rapporterede fund.

Resultaterne er øjebliksbilleder fra gennemførte scanninger og udgør ikke en fuldstændig sikkerhedsrevision.

### Continuous Integration

Workflowet `.github/workflows/ci.yml` aktiveres ved push til main og feature branches samt ved Pull Requests.

Pipelinen består af to jobs:

1. Tests and Security Scanning
2. Docker Build and End-to-End Tests

Det andet job er afhængigt af, at det første job gennemføres med succes.

Følgende Quality Gates er implementeret:

- Kompatible dependencies.
- Gyldig Python-syntaks.
- Beståede Unit og Integration Tests.
- Minimum 85 % Statement Coverage.
- Beståede sikkerhedsscanninger.
- Vellykket Docker Build.
- Beståede End-to-End Tests.

Testresultater og coverage-rapporter gemmes som GitHub Actions Artifacts i 14 dage.

### Container Registry og versionsstyring

GitHub Container Registry (GHCR) anvendes til opbevaring af verificerede Docker Images.

```text
ghcr.io/frederikkelf/flying-tiger-mvp
```

Images publiceres efter beståede tests og sikkerhedskontroller. Det samme image, som gennemgår End-to-End Tests, publiceres til registry.

Versionsstyringen anvender SHA-baserede tags. Tagget `latest` publiceres kun fra main. Deployment anvender et konkret image-digest efter opslag af det relevante SHA-tag.

Dette understøtter Traceability og reproducerbar deployment. Automatisk rollback er ikke implementeret.

### Miljøstruktur

| Miljø | Konfiguration | Port |
|---|---|---|
| Development | docker-compose.yml | API: 8001 |
| Test | docker-compose.test.yml | MySQL: 3308 |
| CI | Midlertidigt GitHub Actions-miljø | API: 8001 |
| Manuel staging | docker-compose.deploy.yml | API: 8002 |
| Automatiseret staging | docker-compose.deploy.yml | API: 8003 |

Development, Test og Staging anvender separate databaser. Staging henter det publicerede image fra GHCR frem for at bygge applikationen lokalt.

### Deployment og Continuous Delivery

Workflowet `.github/workflows/cd.yml` automatiserer deployment til et selvstændigt staging-miljø.

Deployment udløses manuelt ved oprettelse og push af et Git-tag med præfikset `deploy-staging-`. Workflowet verificerer først, at CI er bestået for den pågældende commit.

```mermaid
flowchart TD
    A[Git Push] --> B[Unit og Integration Tests]
    B --> C[Coverage og Security Gates]
    C --> D[Docker Build]
    D --> E[End-to-End Tests]
    E --> F[GitHub Container Registry]
    G[Manuelt Deployment Tag] --> H[Verify successful CI]
    H --> I[Self-Hosted Runner]
    F --> I
    I --> J[Deployment til Staging]
    J --> K[Health Check og Smoke Tests]
```

Deployment gennemføres af en midlertidig macOS ARM64 Self-Hosted Runner under den separate standardbruger `ftdeployment`. Runneren er registreret som ephemeral og afregistreres efter ét job.

Selve deployment-processen omfatter:

- Verificering af deployment-bruger og lokal konfiguration.
- Autentifikation til GHCR med GitHub Actions-token.
- Download af verificeret Docker Image.
- Identifikation af image-digest.
- Opstart eller opdatering af API, Event Worker og MySQL.
- API Health Check og databasebaseret Smoke Test.
- Registrering af det deployede image.

Processen demonstrerer Continuous Delivery med manuel release-beslutning og automatiseret deployment. Deployment-miljøet er lokalt og ikke en ekstern cloud-server.

### Secrets Management

Databaseadgangskoder opbevares i lokale miljøfiler med begrænsede filtilladelser. Miljøfilerne udelades fra Git og Docker Build Context.

GitHub Actions anvender midlertidige tokens med afgrænsede rettigheder til publicering og download af container-images.

Den separate macOS-bruger og det separate Docker-miljø reducerer risikoen for påvirkning af udviklingsmiljøet. Dette er dog ikke en fuldstændig sikkerhedsisolering.

### Verificerede CI/CD-resultater

| Kontrol | Resultat |
|---|---|
| Automatiserede tests på GitHub | 167/167 bestået |
| Statement Coverage | 92,47 % |
| Bandit | Ingen rapporterede fund |
| pip-audit | Ingen kendte sårbarheder fundet |
| Docker Build | Bestået |
| Publicering til GHCR | Bestået |
| Manuel staging-deployment | Bestået |
| E2E Tests mod manuel staging | 5/5 bestået |
| Automatiseret staging-deployment | Bestået ved andet forsøg |
| API Health Check | Bestået |
| Database Smoke Test | Bestået |

Den første automatiserede deployment mislykkedes, fordi runneren ikke kunne etablere forbindelse til Docker Engine. Efter opstart af Docker Desktop og genregistrering af den midlertidige runner blev deployment gennemført uden ændringer i applikationskoden.

### Dokumentation af gennemførte pipelines

- [Continuous Integration med Docker Build og End-to-End Tests](https://github.com/FrederikkeLF/flying-tiger-mvp/actions/runs/48853956841)
- [Continuous Integration med GHCR-publicering](https://github.com/FrederikkeLF/flying-tiger-mvp/actions/runs/48856256033)
- [Continuous Integration før staging-deployment](https://github.com/FrederikkeLF/flying-tiger-mvp/actions/runs/48864460968)
- [Automatiseret staging-deployment](https://github.com/FrederikkeLF/flying-tiger-mvp/actions/runs/48865360115)

De gennemførte pipelines demonstrerer teknisk gennemførlighed i et kontrolleret MVP-miljø og dokumenterer ikke produktionsparathed.

## Implementeringsstatus

- [x] Projektopsætning, Git og GitHub
- [x] FastAPI og Swagger
- [x] Hexagonal Architecture og Tactical DDD
- [x] Aggregate Root, Value Object, Enum og Domain Service
- [x] Business Rules, Invariants og Encapsulation
- [x] Domænelogik for manuel godkendelse, afvisning og publicering
- [x] Domain Events
- [x] Repository Port og In-Memory Repository
- [x] Application Services til modtagelse, validering og anomalivurdering
- [x] API Request/Response Models og HTTP-fejlhåndtering
- [x] Anti-Corruption Layer til simulerede AX- og Product Tool-formater
- [x] Regelbaseret domænevalidering i REST API
- [x] Machine Learning med Isolation Forest
- [x] MySQL, relationelt schema og permanent datalagring
- [x] Docker Compose til MySQL
- [x] Reconstitution og MySQL Repository Adapter
- [x] Permanent lagring af valideringsfejl og Domain Events
- [x] Transaktioner, rollback og scriptbaserede MySQL-integrationstests
- [x] MySQL integreret i REST API og genstartstest
- [x] Application Services og API til manuel godkendelse, afvisning og publicering
- [x] Manuelle positive og negative tests af statustransitioner og eventhistorik
- [x] Event-Driven Integration og automatisk orkestrering
- [x] Database-migration, Event Repository og separat Event Worker
- [x] Test af genstart, sekventiel idempotency, retry og dead letter
- [ ] Power BI og analytisk datamodel
- [x] Containerisering af hele applikationen
- [x] Docker Networking og miljøvariabler
- [x] Containeriseret integrationstest
- [x] Permanent datalagring efter genskabelse af containere
- [x] Udvidet automatiseret testdækning
- [x] 167 automatiserede Unit, Integration og End-to-End Tests
- [x] Statement Coverage på 92,47 %
- [x] DevSecOps med Bandit og pip-audit
- [x] Continuous Integration med GitHub Actions
- [x] Automatiseret Docker Build
- [x] GitHub Container Registry og versionsstyrede images
- [x] Separate Development-, Test- og Staging-miljøer
- [x] Continuous Delivery med automatiseret deployment
- [x] Self-Hosted Ephemeral Runner
- [x] Health Checks og Smoke Tests
- [x] Dokumentation af CI/CD-implementering

## Nuværende begrænsninger

- Produktattributter, systemformater og forretningsregler er projektspecifikke antagelser. Faktiske AX- og Product Tool-integrationer, sammenligning/sammenlægning af produktdata og automatisk synkronisering er ikke implementeret.
- ML-modellen er trænet på syntetiske data og er ikke evalueret på virksomhedens faktiske produktdata. Modelfilen skal være tilgængelig ved initialisering af API'et.
- Validering, anomalivurdering og intern publicering aktiveres automatisk af worker. Manuel gennemgang simuleres gennem Swagger; der er endnu ingen særskilt brugergrænseflade, medarbejderautentifikation, registrering af medarbejderidentitet eller begrundelse. ProductDataApproved skelner ikke mellem manuel og automatisk godkendelse. Afviste handlingsforsøg registreres ikke som Domain Events, og afvisning sender endnu ikke en besked til leverandøren. Publicering i domænet er et internt statusskift, ikke faktisk overførsel til eksterne systemer.
- Domain Events distribueres gennem database-polling og lokal dispatcher. Ekstern message broker, exactly-once-levering, parallelle workers og automatisk dead-letter-genbehandling er ikke implementeret. Historiske testindsendelser fra før event-lagringen har ikke nødvendigvis en komplet hændelseshistorik.
- `get_all()` henter hele datasættet uden pagination. Samtidige ændringer af samme indsendelse, produktionsmæssig adgangskontrol, automatiserede database-migrations og gendannelse fra backup er ikke verificeret som del af den nuværende MVP.
- Hele applikationen er containeriseret, testet lokalt og i GitHub Actions samt deployet automatisk til et separat lokalt staging-miljø.
- Deployment er ikke gennemført på en ekstern cloud-server.
- Deployment udløses manuelt via Git-tags, hvorefter processen afvikles automatisk.
- Den midlertidige Self-Hosted Runner kræver manuel registrering og en aktiv Docker Engine.
- Den separate macOS-bruger reducerer sikkerhedsrisikoen, men udgør ikke fuldstændig sikkerhedsisolering.
- Datalagring er verificeret ved genskabelse af containere med bevaret datavolumen, men ikke ved tab af datavolumen.
- API-health check verificerer tilgængelighed. Databaseadgang verificeres separat gennem Smoke Tests. Worker har ikke selvstændig health check.
- Automatiseret rollback, scanning af Docker Images på OS-niveau og centraliseret produktionsmonitorering er ikke implementeret.
- Sikkerhedsscanningerne har ikke identificeret kendte sårbarheder, men udgør ikke en fuldstændig sikkerhedsrevision. Tidligere eksponerede udviklingsadgangskoder skal udskiftes.
- Power BI og den analytiske datamodel er endnu ikke verificeret som del af den samlede løsning.

## Gruppemedlemmer

- Frederikke
- Samira
- Apurba
- Olivia
- Doha

## Anvendelse af AI

Generativ AI, herunder ChatGPT, anvendes som støtteværktøj til kodeudvikling, fejlfinding, faglig sparring og dokumentation. Gruppen har ansvar for at gennemgå, forstå, teste og kvalitetssikre den genererede kode og de faglige beslutninger.

Dette afsnit opdateres løbende i overensstemmelse med projektets faktiske anvendelse af AI.
