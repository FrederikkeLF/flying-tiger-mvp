-- Migration 002: Udgående systemintegration
-- Opretter integrationsregistreringer for AX og Product Tool

USE flying_tiger;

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

    -- Antal registrerede overfoerselsforsoeg
    attempt_count INT UNSIGNED NOT NULL DEFAULT 0,

    -- Seneste fejlmeddelelse
    last_error VARCHAR(1000) NULL,

    -- Tidsstempler gemmes i UTC
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,

    -- Tidspunkt for succesfuld overfoersel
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
