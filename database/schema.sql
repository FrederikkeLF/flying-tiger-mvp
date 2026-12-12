-- Opretter projektets operationelle database
CREATE DATABASE IF NOT EXISTS flying_tiger
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

-- Vælger den database, som tabellerne oprettes i
USE flying_tiger;


-- =============================================
-- TABEL 1: PRODUCT SUBMISSIONS
-- =============================================

-- Repræsenterer vores Aggregate Root ProductSubmission
-- samt det tilhørende Value Object ProductData.

CREATE TABLE IF NOT EXISTS product_submissions (

    -- Unik identifikation af produktindsendelsen
    submission_id CHAR(36) PRIMARY KEY,

    -- Produktets grundlæggende oplysninger
    sku VARCHAR(100),
    product_name VARCHAR(255),
    supplier_id VARCHAR(100),
    category VARCHAR(150),
    material VARCHAR(150),

    -- Standardiserede produktdimensioner
    -- Vægt gemmes i gram og dimensioner i centimeter
    weight_g DOUBLE,
    height_cm DOUBLE,
    width_cm DOUBLE,
    length_cm DOUBLE,

    -- Produktindsendelsens aktuelle status
    status ENUM(
        'received',
        'validating',
        'pending_review',
        'approved',
        'rejected',
        'published'
    ) NOT NULL DEFAULT 'received',

    -- Angiver om regelbaseret validering er gennemført
    validation_completed BOOLEAN NOT NULL DEFAULT FALSE,

    -- Resultatet af ML-baseret anomalivurdering
    -- NULL betyder, at vurderingen endnu ikke er gennemført
    anomaly_score DOUBLE,

    -- Tidsstempler for oprettelse og seneste ændring
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,

    -- Indekser understøtter opslag og filtrering
    INDEX idx_submission_sku (sku),
    INDEX idx_submission_status (status),
    INDEX idx_submission_created_at (created_at)

) ENGINE=InnoDB;


-- =============================================
-- TABEL 2: VALIDATION ERRORS
-- =============================================

-- Gemmer regelbaserede valideringsfejl.
-- En produktindsendelse kan have flere valideringsfejl.

CREATE TABLE IF NOT EXISTS validation_errors (

    -- Unik identifikation af valideringsfejlen
    error_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,

    -- Reference til den tilhørende produktindsendelse
    submission_id CHAR(36) NOT NULL,

    -- Beskrivelse af den identificerede fejl
    error_message VARCHAR(500) NOT NULL,

    -- Bevarer rækkefølgen af valideringsfejl
    error_order INT UNSIGNED NOT NULL,

    -- Sikrer en unik placering af hver fejl
    UNIQUE (submission_id, error_order),

    -- Etablerer en 1:N-relation til produktindsendelsen
    CONSTRAINT fk_validation_submission
        FOREIGN KEY (submission_id)
        REFERENCES product_submissions(submission_id)
        ON DELETE CASCADE

) ENGINE=InnoDB;


-- =============================================
-- TABEL 3: DOMAIN EVENTS
-- =============================================

-- Gemmer domænehændelser for at understøtte
-- sporbarhed og event-drevet integration.

CREATE TABLE IF NOT EXISTS domain_events (

    -- Unik identifikation af domænehændelsen
    event_id CHAR(36) PRIMARY KEY,

    -- Reference til den tilhørende produktindsendelse
    submission_id CHAR(36) NOT NULL,

    -- Navnet på den registrerede domænehændelse
    event_type VARCHAR(100) NOT NULL,

    -- Tidspunkt for hændelsens registrering
    occurred_at DATETIME(6) NOT NULL,

    -- Teknisk behandlingstilstand for Event Worker
    processing_status ENUM(
        'pending',
        'processed',
        'failed',
        'dead_letter'
    ) NOT NULL DEFAULT 'pending',

    -- Tidspunkt for gennemført behandling
    processed_at DATETIME(6) NULL,

    -- Antal behandlingsforsøg
    attempt_count INT UNSIGNED NOT NULL DEFAULT 0,

    -- Seneste fejl under behandling af hændelsen
    last_error VARCHAR(1000) NULL,

    -- Tidspunkt for næste behandlingsforsøg
    next_retry_at DATETIME(6) NULL,

    -- Etablerer en 1:N-relation til produktindsendelsen
    CONSTRAINT fk_event_submission
        FOREIGN KEY (submission_id)
        REFERENCES product_submissions(submission_id)
        ON DELETE RESTRICT,

    -- Indekser understøtter historik og analyse
    INDEX idx_event_type (event_type),
    INDEX idx_event_occurred_at (occurred_at),

    -- Understøtter opslag efter ubehandlede events
    INDEX idx_event_processing (
        processing_status,
        next_retry_at,
        occurred_at
    )

) ENGINE=InnoDB;

-- =============================================
-- TABEL 4: PRODUCT INTEGRATIONS
-- =============================================

-- Registrerer overførsel af kvalitetssikrede
-- produktdata til eksterne destinationssystemer.

CREATE TABLE IF NOT EXISTS product_integrations (

    -- Reference til produktindsendelsen
    submission_id CHAR(36) NOT NULL,

    -- Eksternt destinationssystem
    destination ENUM(
        'ax',
        'product_tool'
    ) NOT NULL,

    -- Integrationens aktuelle behandlingstilstand
    status ENUM(
        'pending',
        'succeeded',
        'failed',
        'dead_letter'
    ) NOT NULL DEFAULT 'pending',

    -- Antal registrerede overførselsforsøg
    attempt_count INT UNSIGNED NOT NULL DEFAULT 0,

    -- Seneste fejlmeddelelse
    last_error VARCHAR(1000) NULL,

    -- Tidsstempler gemmes i UTC
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,

    -- Tidspunkt for succesfuld overførsel
    completed_at DATETIME(6) NULL,

    -- Sikrer unik integration pr. destination
    PRIMARY KEY (submission_id, destination),

    -- Relation til produktindsendelsen
    CONSTRAINT fk_integration_submission
        FOREIGN KEY (submission_id)
        REFERENCES product_submissions(submission_id)
        ON DELETE CASCADE,

    -- Indekser til monitorering og BI
    INDEX idx_integration_status (status),
    INDEX idx_integration_destination_status (
        destination,
        status
    ),
    INDEX idx_integration_completed_at (completed_at)

) ENGINE=InnoDB;
