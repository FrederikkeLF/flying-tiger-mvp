-- Udvider den eksisterende event-tabel med
-- teknisk behandlingstilstand og fejlhåndtering.
--
-- Eksisterende hændelser markeres indledningsvist
-- som behandlede, så historiske testdata ikke
-- automatisk genbehandles af vores nye Event Worker.

ALTER TABLE domain_events

    ADD COLUMN processing_status
        ENUM(
            'pending',
            'processed',
            'failed',
            'dead_letter'
        )
        NOT NULL DEFAULT 'processed',

    ADD COLUMN processed_at
        DATETIME(6) NULL,

    ADD COLUMN attempt_count
        INT UNSIGNED NOT NULL DEFAULT 0,

    ADD COLUMN last_error
        VARCHAR(1000) NULL,

    ADD COLUMN next_retry_at
        DATETIME(6) NULL;

-- Nye Domain Events skal fremover afvente
-- automatisk behandling.

ALTER TABLE domain_events
    ALTER COLUMN processing_status
    SET DEFAULT 'pending';

-- Tilføjer et indeks, der understøtter
-- Event Workerens opslag efter ubehandlede events.

CREATE INDEX idx_event_processing
ON domain_events (
    processing_status,
    next_retry_at,
    occurred_at
);