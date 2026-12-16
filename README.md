# Flying Tiger – Product Data Quality

## Projektbeskrivelse

Projektet er udviklet som en del af eksamensopgaven på 6. semester af professionsbacheloruddannelsen i Økonomi og IT.

Formålet er at udvikle en MVP, der demonstrerer, hvordan Flying Tiger Copenhagen kan automatisere kvalitetssikring og overførsel af produktdata på tværs af eksisterende IT-systemer. Løsningen tager udgangspunkt i Domain-Driven Design (DDD), Hexagonal Architecture og en kombination af regelbaseret validering og Machine Learning.

MVP'en anvender simulerede systemformater og syntetiske produktdata. Der er ikke etableret forbindelse til virksomhedens faktiske systemer.

## Projektets afgrænsning

- Business Domain: Consumer Goods Retail
- Supporting Subdomain: Product Data Management
- Bounded Context: Product Data Quality

## Quick Start og installation

### Forudsætninger

- Git og adgang til det private GitHub-repository.
- Python 3.12 (udviklingen er gennemført med Python 3.12.6).
- Docker Desktop eller tilsvarende Docker Engine med Docker Compose.
- Ledige lokale porte 8001 (API), 3307 (MySQL), 8004 (AX) og 8005 (Product Tool), eller tilpasset konfiguration.

### Konfiguration

Klon repositoryet og vælg `main`:

```bash
git clone https://github.com/FrederikkeLF/flying-tiger-mvp.git
cd flying-tiger-mvp
git switch main
git pull --ff-only
```

Hvis projektet allerede er klonet, anvendes kun de sidste to kommandoer fra projektets rod.

Kopiér `.env.example` til `.env` i projektets rod.

macOS/Linux:

```bash
cp .env.example .env
```

Windows (PowerShell):

```powershell
Copy-Item .env.example .env
```

Erstat adgangskode-placeholders med forskellige stærke, lokale adgangskoder. Behold som udgangspunkt følgende konfiguration:

```dotenv
MYSQL_DATABASE=flying_tiger
MYSQL_USER=flying_tiger_app
MYSQL_PASSWORD=your_password_here
MYSQL_ROOT_PASSWORD=your_root_password_here
DB_HOST=127.0.0.1
DB_PORT=3307
AX_API_URL=http://127.0.0.1:8004
PRODUCT_TOOL_API_URL=http://127.0.0.1:8005
REVIEW_USERNAME=employee
REVIEW_PASSWORD=
```

Generér en unik medarbejderadgangskode med `python -c "import secrets; print(secrets.token_urlsafe(24))"` og indsæt den i `.env` uden at dele den. Brug ASCII-loginoplysninger til HTTP Basic. Kun API-containeren modtager medarbejderens loginoplysninger. Ved lokal Python-afvikling indlæses `.env` gennem den eksisterende konfiguration.

`.env` må ikke committes. `.env.example` indeholder kun skabelonværdier. Ændringer af adgangskoder i `.env` ændrer ikke automatisk brugernes adgangskoder i en allerede initialiseret MySQL-database.

### Anbefalet opstart med Docker Compose

Start Docker Desktop og kør fra projektets rod:

```bash
docker compose build api
docker compose up -d --no-build --wait
docker compose ps
```

| Service | Formål | Lokal port |
|---|---|---|
| db | MySQL | 3307 |
| api | [Central Swagger](http://127.0.0.1:8001/docs) | 8001 |
| worker | Event Worker | Intern |
| ax-mock | [AX Swagger](http://127.0.0.1:8004/docs) | 8004 |
| product-tool-mock | [Product Tool Swagger](http://127.0.0.1:8005/docs) | 8005 |

```bash
docker compose logs --tail=30 api
docker compose logs --tail=30 worker
docker compose down
```

Den sidste kommando stopper applikationen uden at slette data. Brug ikke `docker compose down -v`, medmindre alle projektets datavolumes bevidst skal slettes. Nye databaser initialiseres fra `database/schema.sql`. Ved ældre volumes skal relevante migrationer gennemføres før fuld opstart.

### Opgradering af en eksisterende database

Kun hvis `domain_events` stadig har de oprindelige fire kolonner: stop API og worker, tag en verificeret dump-sikkerhedskopi uden for repositoryet, og afvikl migrationen én gang fra projektets rod:

```bash
docker compose exec -T db sh -c 'mysql -u root -p"$MYSQL_ROOT_PASSWORD" flying_tiger' < database/migrations/001_event_processing.sql
```

Kontrollér `DESCRIBE domain_events`, rækkeantal og event-status før og efter. Historiske events markeres som `processed` for at undgå automatisk genbehandling; dette er ikke dokumentation for faktisk worker-behandling. Nye events får `pending`. Migrationen er ikke idempotent. Nye installationer anvender det opdaterede schema og skal ikke køre migrationen. MySQL DDL kan ikke generelt rulles tilbage med en almindelig transaktionsrollback.

Hvis `product_integrations` mangler i en eksisterende database, stoppes API og worker, og der tages en verificeret backup før Migration 002:

```bash
docker compose exec -T db sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -u root flying_tiger' < database/migrations/002_product_integrations.sql
```

Kontrollér `SHOW TABLES` og `DESCRIBE product_integrations`. Nye installationer får tabellen fra `schema.sql`. Historiske publiceringer genbehandles ikke automatisk.

### Alternativ lokal Python-afvikling

Brug den samme kloning og miljøkonfiguration som ovenfor. Kør ikke en lokal worker samtidig med den containeriserede worker. Stop eventuelt eksisterende API, worker og mocks før lokal afvikling.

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

```bash
python -m pip install -r requirements.txt
```

Start Docker, og kør fra projektets rod:

```bash
docker compose config --quiet
docker compose up -d db
docker compose ps
```

Kontrollér, at databasen er startet og har status `healthy`. MySQL initialiserer tabellerne fra `database/schema.sql` ved første opstart med et tomt datavolumen.

Den trænede model skal være tilgængelig i `models/anomaly_model.joblib`, når API'et startes. Modellen kan genskabes med følgende kommandoer:

```bash
python -m infrastructure.ml.generate_training_data
python -m infrastructure.ml.train_anomaly_model
```

Anvend kun betroede modelfiler, da Joblib deserialiserer Python-objekter.

```bash
python -m uvicorn main:app --reload --port 8001
```

Swagger-dokumentation: [http://127.0.0.1:8001/docs](http://127.0.0.1:8001/docs)

Start mock-systemerne i hver sin terminal med det virtuelle miljø aktiveret:

```bash
python -m uvicorn mock_systems.ax_api:app --port 8004
```

```bash
python -m uvicorn mock_systems.product_tool_api:app --port 8005
```

Kontrollér `/health` på begge systemer, før worker startes.

Åbn en anden terminal i projektets rod med det virtuelle miljø aktiveret:

```bash
python event_worker.py
```

Kør kun én worker. Den indlæser ML-modellen og poller MySQL med to sekunders pause mellem behandlingsrunder. Stop worker med `Ctrl+C`.

API'et og worker kører lokalt i separate Python-processer, mens databasen kører i Docker. Stop API'et med `Ctrl+C`. Databasen kan stoppes med `docker compose stop db`.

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
    L -->|ProductDataPublished| T[Integration Handler]
    T --> X[AX Mock API]
    T --> Y[Product Tool Mock API]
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

```text
flying-tiger-mvp/
├── api/                       # API-modeller og adgangskontrol (security.py)
├── application/               # Application Services
│   └── events/                # Dispatcher, processor og handlers
├── domain/                    # Domænemodel og Ports
├── infrastructure/
│   ├── acl/                   # Indgående og udgående translators
│   ├── database/              # MySQL repositories
│   ├── integration/           # HTTP Integration Adapter
│   └── ml/                    # Isolation Forest
├── mock_systems/              # AX og Product Tool API
├── database/
│   ├── schema.sql
│   └── migrations/
│       ├── 001_event_processing.sql
│       └── 002_product_integrations.sql
├── data/
├── models/
├── evaluation/                # Syntetisk ML-evaluering og resultater
├── tests/
│   ├── unit/
│   ├── integration/
│   └── e2e/
├── .github/workflows/         # ci.yml og cd.yml
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── docker-compose.test.yml
├── docker-compose.deploy.yml
├── main.py
├── event_worker.py
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

### Containerarkitektur

```mermaid
flowchart TD
    U[Swagger / API Client] --> A[Central API]
    subgraph Docker Compose
        A --> D[(MySQL)]
        W[Event Worker] --> D
        W -->|HTTP PUT| X[AX Mock API]
        W -->|HTTP PUT| Y[Product Tool Mock API]
        X --> XV[(ax_data)]
        Y --> YV[(product_tool_data)]
        D --> DV[(mysql_data)]
    end
```

De fire Python-services genbruger ét Python 3.12-slim image og kører som non-root med forskellige startkommandoer. Worker bruger `db:3306`, `http://ax-mock:8004` og `http://product-tool-mock:8005`. Offentliggjorte porte er begrænset til loopback. Health checks anvendes ved opstart; worker har ikke selvstændig health check. Secrets udelades fra Git og build context. MySQL og mock-systemerne har separate navngivne volumes. Genskabelse af containere uden `-v` er verificeret lokalt; tab af volumes er ikke testet.

## API og demonstration

### Adgangskontrol

HTTP Basic Authentication implementeres i `api/security.py` med `require_employee` som FastAPI-dependency. Én konfigureret medarbejderkonto giver adgang til beskyttede funktioner. Brugernavn og adgangskode hentes fra miljøvariabler og sammenlignes med `secrets.compare_digest`. Ugyldige eller manglende loginoplysninger afvises med HTTP 401; manglende konfiguration afvises med HTTP 503 ved et loginforsøg. Der er ikke individuel brugerstyring eller rollehierarki.

Event Worker anvender Application Services direkte og påvirkes ikke af API-adgangskontrollen. HTTP Basic over lokal HTTP er en demonstrationsløsning; ekstern anvendelse kræver HTTPS og yderligere sikkerhedsforanstaltninger.

| Metode | Endpoint | Formål | Login |
|---|---|---|---|
| GET | `/` | API-information | Nej |
| GET | `/health` | Grundlæggende health-endpoint (ikke en dokumenteret database-readiness-test) | Nej |
| GET | `/submissions` | Henter produktindsendelser, nyeste først, med valgfrit statusfilter | Ja |
| POST | `/submissions` | Opretter en produktindsendelse i domænets format | Nej |
| GET | `/submissions/{submission_id}` | Henter en specifik indsendelse | Ja |
| POST | `/submissions/ax` | Modtager simulerede AX-data | Nej |
| POST | `/submissions/product-tool` | Modtager simulerede Product Tool-data | Nej |
| POST | `/submissions/{submission_id}/validate` | Gennemfører regelbaseret kvalitetssikring | Ja |
| POST | `/submissions/{submission_id}/assess-anomaly` | Gennemfører ML-baseret anomalivurdering efter fejlfri validering | Ja |
| POST | `/submissions/{submission_id}/approve` | Manuel godkendelse af en regelvalideret anomali | Ja |
| POST | `/submissions/{submission_id}/reject` | Manuel afvisning af en indsendelse til gennemgang | Ja |
| POST | `/submissions/{submission_id}/publish` | Intern publicering af godkendte produktdata | Ja |

### Review-kø

`GET /submissions?status=pending_review` viser indsendelser til manuel gennemgang med produktdata, valideringsfejl og anomaly score. Parameteren anvender domænets `SubmissionStatus` Enum. Uden filter returneres alle indsendelser; uden match returneres en tom liste; ugyldig status giver HTTP 422. Filtrering sker i Python efter hentning fra repositoryet. Ved større datamængder bør filtrering og pagination ske i databasen.

### Eksempel på behandlingsflow i Swagger

Brug Swagger-knappen **Authorize** med medarbejderens konfigurerede loginoplysninger før kald til beskyttede endpoints. Produktindsendelse kræver ikke login.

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

### Human-in-the-loop og intern publicering

De tre Application Services `ApproveProductSubmission`, `RejectProductSubmission` og `PublishProductData` henter aggregatet gennem Repository Port, aktiverer domænemetoden og gemmer resultatet. Forretningsreglerne ligger fortsat i Aggregate Root.

| Handling | Forudsætning | Ny status | Domain Event |
|---|---|---|---|
| Manuel godkendelse | PENDING_REVIEW, gennemført fejlfri validering og anomaly score | APPROVED | ProductDataApproved |
| Afvisning | PENDING_REVIEW | REJECTED | ProductDataRejected |
| Publicering | APPROVED | PUBLISHED | ProductDataPublished |

Medarbejderen kan acceptere en statistisk anomali, men kan ikke tilsidesætte obligatoriske valideringsfejl. Anomaly score og valideringsfejl bevares. Ugyldige handlinger returnerer HTTP 409, og ukendte indsendelser returnerer HTTP 404. Status og nye hændelser lagres atomisk i MySQL. Publicering er intern frigivelse og udløser efterfølgende automatisk overførsel til de simulerede systemer. Status `published` er ikke i sig selv en leveringsbekræftelse.

## Machine Learning og anomalidetektion

Løsningen anvender Isolation Forest fra Scikit-learn til identificering af statistisk usædvanlige produktdata. Modellen er trænet på 1.000 syntetiske observationer fordelt på fem produktprofiler. De fire inputvariabler er vægt i gram, højde, bredde og længde i centimeter.

Isolation Forest er en unsupervised Machine Learning-model, der identificerer afvigelser uden behov for på forhånd klassificerede anomalier. Træningen anvender en fast random seed og en contamination-parameter på 0,05 som projektspecifik antagelse, ikke som et estimat af virksomhedens faktiske fejlrate.

`AnomalyDetectionService` fungerer som Outbound Port i domænelaget, mens `IsolationForestAdapter` er den konkrete implementering i Infrastructure-laget. `AssessProductAnomaly` koordinerer vurderingen, og `ProductSubmission` håndhæver forretningsreglerne og afgør indsendelsens status.

Modellens decision score vendes i adapteren, så en højere `anomaly_score` repræsenterer en mere usædvanlig observation. En positiv score svarer til en identificeret anomali. Scoren er ikke en sandsynlighed. `null` betyder, at vurderingen endnu ikke er gennemført.

Fejlfrie indsendelser uden identificerede anomalier godkendes automatisk. Identificerede anomalier sendes til manuel gennemgang. Indsendelser med regelbaserede valideringsfejl må ikke anomalivurderes.

### Evaluering af modellen

Den afsluttende evaluering anvender et separat syntetisk datasæt med 250 observationer (200 normale og 50 anomalier, seed 2025 mod træningens seed 42). Den committede model blev evalueret uden genoptræning. Resultaterne blev reproduceret 14. december 2026.

| Metrik | Resultat |
|---|---:|
| Accuracy | 94 % |
| Precision | 85,7 % |
| Recall | 84 % |
| F1 | 84,8 % |
| False Positive Rate | 3,5 % |
| ROC-AUC | 0,974 |
| True Positives / False Positives | 42 / 7 |
| False Negatives / True Negatives | 8 / 193 |

Recall for for lav vægt var 50 %, og falsk-positiv-raten for Storage Box var 12,5 %. Evalueringen anvender samme produktprofiler som træningen og dokumenterer ikke generalisering til virkelige produktdata. Modellen tager ikke produkttype med som feature.

Reproduktion (se [evaluation/README.md](evaluation/README.md) for præcise pakkeversioner):

```bash
python -m evaluation.generate_evaluation_data
python -m evaluation.evaluate_model
```

Resultaterne findes i [metrics.json](evaluation/results/metrics.json) og [predictions.csv](evaluation/results/predictions.csv).

## MySQL og permanent datalagring

MySQL 8.4 fungerer som operationel database (OLTP). Databasen kører i en separat Docker-container med et navngivet volume (`mysql_data`) til permanent datalagring.

### Operationel datamodel

| Tabel | Formål |
|---|---|
| `product_submissions` | Produktdata, identitet, status, valideringstilstand, anomaly score og tidsstempler |
| `validation_errors` | Regelbaserede valideringsfejl i deres oprindelige rækkefølge |
| `domain_events` | Historik over registrerede domænehændelser |
| `product_integrations` | Status, forsøg, fejl og tidsstempler pr. destination |

```mermaid
erDiagram
    PRODUCT_SUBMISSIONS ||--o{ VALIDATION_ERRORS : har
    PRODUCT_SUBMISSIONS ||--o{ DOMAIN_EVENTS : registrerer
    PRODUCT_SUBMISSIONS ||--o{ PRODUCT_INTEGRATIONS : har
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
    PRODUCT_INTEGRATIONS {
        char submission_id PK, FK
        enum destination PK
        enum status
        int attempt_count
        varchar last_error
        datetime created_at
        datetime updated_at
        datetime completed_at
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

MySQL-adapteren anvendes i REST API'et uden ændringer i de eksisterende Application Services. `get_all()` henter produktindsendelser og valideringsfejl gennem to SQL-forespørgsler for at undgå gentagne opslag pr. indsendelse.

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
    E --> T[Integration Handler]
    T --> X[AX Mock API]
    T --> Y[Product Tool Mock API]
    T --> B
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
| ProductDataPublished | IntegrationHandler: overførsel til begge mock-systemer |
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

## Udgående systemintegration

`IntegrationHandler` reagerer på `ProductDataPublished` og initialiserer to registreringer gennem `IntegrationRepository`. `ProductIntegrationService` er Outbound Port, og `HTTPIntegrationAdapter` anvender separate Outbound ACL-translators. AX modtager vægt i kg; Product Tool modtager gram. Begge mock-API'er gemmer data i hver sin SQLite-database via idempotent `PUT /products/{submission_id}`. `GET /products/{submission_id}` verificerer leveringen.

| Status | Betydning |
|---|---|
| pending | Afventer overførsel |
| succeeded | Bekræftet overførsel |
| failed | Fejl, kan genforsøges |
| dead_letter | Maksimalt antal registrerede fejl nået |

`product_integrations` har sammensat primærnøgle (`submission_id`, `destination`). Forsøg registreres pr. destination, og succesfulde destinationer springes over ved retry. Event Processor planlægger genforsøg efter 10 sekunder og stopper efter tre registrerede eventfejl. Event- og destinationstællere kan afvige ved nedbrud eller databasefejl. Idempotent PUT reducerer dubletter, men der er ingen distributed transaction eller exactly-once-garanti. Én worker er forudsat.

RabbitMQ er fravalgt i MVP'en til fordel for den eksisterende persistente databasebaserede event-mekanisme. Ingen forbindelse til virkelige AX- eller Product Tool-systemer.

## Analytics og Power BI

Den selvstændige BI-leverance evaluerer datakvalitet, automatisering og integration uden at ændre backend eller ML-model. Syntetiske indsendelser behandles gennem API og worker; data eksporteres fra MySQL til CSV, transformeres i Power Query og modelleres i et Star Schema med DAX-målinger. Opdateringen er manuel, ikke realtidsbaseret.

```mermaid
flowchart LR
    A[Syntetiske indsendelser] --> B[MVP og Event Worker]
    B --> C[(MySQL)]
    C --> D[CSV]
    D --> E[Power Query]
    E --> F[Star Schema]
    F --> G[DAX og dashboard]
```

| Faktatabel | Granularitet |
|---|---|
| FactSubmission | Én række pr. indsendelse (150) |
| FactErrors | Én række pr. valideringsfejl |
| FactIntegrations | Én række pr. indsendelse og destination |

Fælles dimensioner for leverandør, kategori og status understøtter filtrering uden direkte relationer mellem faktatabellerne. Tekniske testevents udelades fra almindelige forretnings-KPI'er.

| KPI | Resultat i det syntetiske scenarie |
|---|---:|
| First Pass Yield | 84,0 % (126/150) |
| Manual Review Rate | 30,0 % (45/150) |
| Automatic Approval Rate | 90,5 % (105/116 godkendte) |
| Identificerede kendte anomalier | 21/24 |

AS-IS-sammenligningen bygger på kontrollerede scenarier og antagelser om dobbeltregistrering, ikke observerede besparelser i virksomheden. Integration Success Rate og reduktion i manuelle handlinger fremgår af den endelige rapport og dashboardet; de konkrete værdier er ikke gentaget her, da udkastene anvender forskellige opgørelser.

Se rapportens kapitel 6 for KPI-definitioner, datagrundlag og dashboard. Analytics-filerne er endnu ikke verificeret på `main`; reproduktion af Power BI-leverancen indgår ikke i backendens CI/CD.

## Test og kvalitetssikring

### Afsluttende verificering (14. december 2026)

Applikationscommit: `e50c4daa15233506666467c9e6f8be52653b5a4a`. Release-tag: `deploy-staging-v2`.

| Kontrol | Resultat |
|---|---|
| Unit og Integration Tests | 294/294 bestået |
| E2E i CI | 5/5 bestået |
| Statement Coverage | 93,92 % |
| Bandit / pip-audit | Ingen rapporterede fund / kendte sårbarheder |
| Docker Build, non-root og fravær af .env | Bestået |
| GHCR-publicering | Bestået |
| Manuel staging på port 8002, inkl. E2E | 5/5 E2E bestået |
| Automatisk staging på port 8003 | Bestået ved andet forsøg |
| Backup, migration 002 og smoke tests | Bestået |

Verificeret image: `ghcr.io/frederikkelf/flying-tiger-mvp@sha256:4756ff32cacdaa7371f0cac1b355784af44cc589d2452a96e68d9444d1129b38`.

Første CD-forsøg stoppede inden backup og migration, fordi Docker Engine ikke var tilgængelig. Efter opstart af Docker og genregistrering af runneren lykkedes deployment uden ændring af applikationskode.

CI bestod i alt 299 automatiserede tests (294 unit/integration og 5 E2E), med minimumskrav på 85 % statement coverage. Coverage omfatter ikke kodeafvikling i separate E2E-containere. En testadvarsel forhindrede ikke bestået CI.

### Verificerede lokale scenarier

| Scenarie | Resultat |
|---|---|
| Normalt produkt (FT-15001) | Begge destinationer succeeded |
| Mangelfuldt produkt (FT-15002) | Ingen overførsel |
| Anomali (FT-15003) | Overførsel efter manuel godkendelse |
| Nedbrud (FT-15004) | AX succeeded, Product Tool dead_letter efter tre forsøg |
| Kontrolleret retry (FT-15006) | AX ét forsøg, Product Tool to forsøg |
| Gentagen publiceringshændelse | Uændrede integrationsregistreringer |
| Docker (FT-16001) | Begge destinationer registreret; data bevaret efter genskabelse |

Testdata er syntetiske, herunder bevidst fremprovokerede fejl. Historiske indsendelser kan mangle integrationsregistreringer. Lokale mock-data blev ikke automatisk migreret til de nye Docker-volumes. Dette skal indgå i afgrænsningen af BI-målinger.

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
python -m pytest tests/unit/ tests/integration/ --cov=domain --cov=application --cov=api --cov=infrastructure --cov=mock_systems --cov=main --cov-report=term-missing --cov-fail-under=85
```

Generér eventuelt en HTML-baseret coverage-rapport:

```bash
python -m coverage html
```

End-to-End Tests kræver alle fem services. `E2E_BASE_URL`, `E2E_AX_URL` og `E2E_PRODUCT_TOOL_URL` kan konfigureres til det valgte miljø. Testklienten læser `REVIEW_USERNAME` og `REVIEW_PASSWORD` fra miljøet (lokalt som standard fra `.env`); ved staging skal de passe til staging-kontoen. Unit og Integration Tests anvender isolerede, fiktive loginoplysninger:

```bash
python -m pytest tests/e2e/ -v
```

E2E-testene opretter syntetiske produktindsendelser i det valgte miljø. De må ikke afvikles mod en produktionsdatabase.

Den isolerede testdatabase kan fjernes med:

```bash
docker compose -p flying-tiger-test -f docker-compose.test.yml down
```

### Supplerende lokale tests

Tidligere manuelle og scriptbaserede tests verificerede reconstitution, mapping, transaktioner, rollback ved fault injection og permanent datalagring. Seks tidlige ML-observationer gav fem forventede klassifikationer, og syv manuelle ML-integrationstests bestod. Disse er ikke den afsluttende ML-evaluering.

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
python -m compileall domain application infrastructure api mock_systems tests main.py event_worker.py
```

Den udvidede automatiserede testpakke er integreret i GitHub Actions. De scriptbaserede tests supplerer den automatiserede testpakke. Testresultaterne dokumenterer de afprøvede scenarier, ikke fuldstændig testdækning.

## CI/CD, deployment og recovery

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
| Manuel staging | docker-compose.deploy.yml | API: 8002, AX: 8014, Product Tool: 8015 |
| Automatiseret staging | docker-compose.deploy.yml | API: 8003, AX: 8014, Product Tool: 8015 |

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
- Backup og Migration 002 før opstart af alle fem services (verificeret i afsluttende CD).
- API Health Check, autentificeret databasebaseret Smoke Test i API-containeren og kontrol af workerens forbindelse til begge destinationer.
- Registrering af det deployede image.

Processen demonstrerer Continuous Delivery med manuel release-beslutning og automatiseret deployment. Deployment-miljøet er lokalt og ikke en ekstern cloud-server.

### Backup, recovery og manuel rollback

En staging-backup fra før migration 002 blev gendannet i en separat testdatabase. Tre tabeller kunne læses: 4 produktindsendelser, 2 valideringsfejl og 21 domæneevents. Den eksisterende staging-database blev ikke overskrevet. Testen omfatter den centrale MySQL-database, ikke en samlet gendannelse af mock-systemernes SQLite-data.

Et tidligere GHCR-image (commit `3e4b9d2`) blev startet med sin versionsspecifikke Compose-konfiguration og et nyt datavolumen i det isolerede projekt `ft-rollback-test` på port 8006. Alle tre services startede, og API-health check returnerede healthy. Dette demonstrerer genstart af en tidligere version, ikke fuld tilbageførsel af et aktivt staging-miljø eller skema. Automatisk rollback er ikke implementeret.

### Pipeline-dokumentation

- [Endelig CI på main](https://github.com/FrederikkeLF/flying-tiger-mvp/actions/runs/49342724577)
- [Endelig automatiseret staging-deployment](https://github.com/FrederikkeLF/flying-tiger-mvp/actions/runs/49352587039)
- [Historisk CI, Step 14](https://github.com/FrederikkeLF/flying-tiger-mvp/actions/runs/48953280953)
- [Historisk staging-deployment, Step 13](https://github.com/FrederikkeLF/flying-tiger-mvp/actions/runs/48865360115)

## Sikkerhed og begrænsninger

### DevSecOps og Security Scanning

Projektet integrerer sikkerhedskontroller tidligt i udviklingsprocessen efter Shift Left Security-princippet.

| Værktøj | Formål | Verificeret resultat |
|---|---|---|
| Bandit 1.9.4 | Static Application Security Testing (SAST) | Ingen rapporterede fund |
| pip-audit 2.10.1 | Software Composition Analysis (SCA) | Ingen kendte sårbarheder fundet |
| pip check | Kontrol af dependency-kompatibilitet | Ingen konflikter |
| Container Security Verification | Kontrol af non-root-bruger og fravær af `.env` | Bestået |

Step 14: Bandit har undersøgt 2.284 kodelinjer uden rapporterede fund efter en afgrænset B310-undtagelse ved `urlopen()`. HTTP/HTTPS-validering af konfigurationsstyrede destinationer er verificeret med otte tests. Undtagelsen er en risikoaccept i MVP-miljøet, ikke fuldstændig SSRF- eller redirect-beskyttelse. pip-audit er gennemført lokalt.

Resultaterne er øjebliksbilleder fra gennemførte scanninger og udgør ikke en fuldstændig sikkerhedsrevision.

### Secrets Management

Database- og medarbejderadgangskoder opbevares i lokale miljøfiler med begrænsede filtilladelser. CI genererer midlertidige medarbejderoplysninger for hver afvikling. Staging kræver særskilte `REVIEW_USERNAME` og `REVIEW_PASSWORD` i `.env.staging` med filtilladelse 600 før deployment. Miljøfilerne udelades fra Git og Docker Build Context.

GitHub Actions anvender midlertidige tokens med afgrænsede rettigheder til publicering og download af container-images.

Den separate macOS-bruger og det separate Docker-miljø reducerer risikoen for påvirkning af udviklingsmiljøet. Dette er dog ikke en fuldstændig sikkerhedsisolering.

### Databasesikkerhed

- Databaseoplysninger indlæses fra miljøvariabler med `python-dotenv`.
- Lokale adgangskoder udelades fra Git gennem `.gitignore`.
- Applikationen anvender en separat databasebruger frem for root (Principle of Least Privilege på databaseniveau).
- MySQL-porten eksponeres kun på lokal loopback-adresse, som standard `127.0.0.1:3307`.
- Parameteriserede SQL-forespørgsler reducerer risikoen for SQL Injection.
- Foreign Keys understøtter referentiel integritet, og transaktioner understøtter atomisk lagring.

Dette er en lokal udviklingsopsætning og ikke en fuldstændig produktionssikkerhedsløsning.

### Afgrænsninger og resterende arbejde

- Produktattributter, systemformater og forretningsregler er projektspecifikke antagelser. Integration er demonstreret mod simulerede AX- og Product Tool-systemer. Virkelige systemintegrationer, sammenligning/sammenlægning og løbende synkronisering er ikke implementeret.
- ML-modellen er trænet på syntetiske data og er ikke evalueret på virksomhedens faktiske produktdata. Modelfilen skal være tilgængelig ved initialisering af API'et.
- Validering, anomalivurdering og intern publicering aktiveres automatisk af worker. Manuel gennemgang sker via den beskyttede review-kø i Swagger. Der er én fælles medarbejderkonto, men ingen særskilt brugergrænseflade, individuel medarbejdersporbarhed eller registrering af begrundelse. Offentlige indsendelser og lokale mock-API’er har ikke autentifikation; HTTPS, rate limiting og produktionsmæssig adgangskontrol er ikke implementeret. ProductDataApproved skelner ikke mellem manuel og automatisk godkendelse. Afviste handlingsforsøg registreres ikke som Domain Events, og afvisning sender endnu ikke en besked til leverandøren. Publicering er et internt statusskift, der udløser integration til mock-systemerne; ekstern leveringsstatus registreres separat.
- Domain Events distribueres gennem database-polling og lokal dispatcher. Ekstern message broker, exactly-once-levering, parallelle workers og automatisk dead-letter-genbehandling er ikke implementeret. Historiske testindsendelser fra før event-lagringen har ikke nødvendigvis en komplet hændelseshistorik.
- `get_all()` henter hele datasættet uden pagination. Samtidige ændringer af samme indsendelse og produktionsmæssig adgangskontrol er ikke verificeret som del af den nuværende MVP.
- Den endelige applikation er verificeret lokalt, i CI og ved manuel og automatiseret staging-deployment. Installation på en anden computer afventer dokumentation.
- Deployment er ikke gennemført på en ekstern cloud-server.
- Deployment udløses manuelt via Git-tags, hvorefter processen afvikles automatisk.
- Den midlertidige Self-Hosted Runner kræver manuel registrering og en aktiv Docker Engine.
- Den separate macOS-bruger reducerer sikkerhedsrisikoen, men udgør ikke fuldstændig sikkerhedsisolering.
- Datalagring er verificeret ved genskabelse af containere med bevaret datavolumen. Gendannelse af en central MySQL-backup er afprøvet separat; fuld disaster recovery af alle datavolumes er ikke verificeret.
- API-health check verificerer tilgængelighed. Databaseadgang verificeres separat gennem Smoke Tests. Worker har ikke selvstændig health check.
- Automatiseret rollback, scanning af Docker Images på OS-niveau og centraliseret produktionsmonitorering er ikke implementeret.
- Sikkerhedsscanningerne har ikke identificeret kendte sårbarheder, men udgør ikke en fuldstændig sikkerhedsrevision. Database- og medarbejderadgangskoder i det lokale udviklingsmiljø og den manuelle staging-installation er roteret. Dette er ikke en fuldstændig revision af Git-historik eller øvrige credentials.
- Power BI anvender et separat analytisk datasæt og manuel dataekstraktion. Dashboardets installation og reproduktion er ikke verificeret gennem backendens CI/CD.

## Gruppemedlemmer

- Frederikke
- Samira
- Apurba
- Olivia
- Doha

## Anvendelse af AI

Generativ AI, herunder ChatGPT, er anvendt som støtteværktøj til kodeudvikling, fejlfinding, faglig sparring, testplanlægning og dokumentation, herunder opdatering af README. AI-forslag er ikke i sig selv dokumentation for korrekthed. Gruppens medlemmer har ansvar for at gennemgå, forstå, teste og kvalitetssikre kode og faglige beslutninger. Konkrete test- og deploymentresultater er dokumenteret i GitHub Actions og lokale testresultater. Rapportens AI-deklaration supplerer denne beskrivelse.
