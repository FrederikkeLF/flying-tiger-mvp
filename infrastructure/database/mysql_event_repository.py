# Importerer tidsregistrering og typer til database-mapping
from datetime import datetime, timezone
from typing import Any, cast

from domain.domain_events import DomainEvent
from domain.event_repository import EventRepository, PendingEvent
from infrastructure.database.connection import get_database_connection


# Konkret Outbound Adapter til persistent behandling af Domain Events.
# Implementeringen forudsætter én aktiv Event Worker.
class MySQLEventRepository(EventRepository):

    def get_pending_events(self, limit: int = 100) -> list[PendingEvent]:
        # Afviser ugyldige batchstørrelser.
        if limit < 1:
            raise ValueError("Limit skal være positiv.")

        connection = get_database_connection()
        try:
            cursor = connection.cursor(dictionary=True)
            try:
                # Henter nye events og fejlede events, hvis retry er forfalden.
                cursor.execute(
                    """
                    SELECT event_id, submission_id, event_type,
                           occurred_at, attempt_count
                    FROM domain_events
                    WHERE processing_status = 'pending'
                       OR (processing_status = 'failed'
                           AND next_retry_at <= UTC_TIMESTAMP(6))
                    ORDER BY occurred_at, event_id
                    LIMIT %s
                    """,
                    (limit,)
                )
                rows = cast(list[dict[str, Any]], cursor.fetchall())
                events: list[PendingEvent] = []
                for row in rows:
                    # MySQL DATETIME gemmer UTC uden tidszoneinformation.
                    occurred_at = cast(datetime, row["occurred_at"])
                    event = DomainEvent(
                        event_id=row["event_id"],
                        submission_id=row["submission_id"],
                        event_type=row["event_type"],
                        occurred_at=occurred_at.replace(tzinfo=timezone.utc)
                    )
                    events.append(PendingEvent(
                        event=event,
                        attempt_count=int(row["attempt_count"])
                    ))
                return events
            finally:
                cursor.close()
        finally:
            connection.close()

    def mark_processed(self, event_id: str) -> None:
        # Registrerer succes uden at ændre allerede afsluttede events.
        self._execute_update(
            """
            UPDATE domain_events
            SET processing_status = 'processed',
                processed_at = UTC_TIMESTAMP(6),
                last_error = NULL,
                next_retry_at = NULL
            WHERE event_id = %s
              AND processing_status IN ('pending', 'failed')
            """,
            (event_id,)
        )

    def mark_failed(
        self,
        event_id: str,
        error_message: str,
        max_attempts: int = 3,
        retry_delay_seconds: int = 10
    ) -> None:
        if max_attempts < 1 or retry_delay_seconds < 0:
            raise ValueError("Ugyldig retry-konfiguration.")

        # Beregner status og næste retry ud fra den hidtidige tæller.
        # attempt_count opdateres sidst, da MySQL evaluerer SET fra venstre.
        self._execute_update(
            """
            UPDATE domain_events
            SET processing_status = CASE
                    WHEN attempt_count + 1 >= %s THEN 'dead_letter'
                    ELSE 'failed'
                END,
                next_retry_at = CASE
                    WHEN attempt_count + 1 >= %s THEN NULL
                    ELSE TIMESTAMPADD(SECOND, %s, UTC_TIMESTAMP(6))
                END,
                last_error = %s,
                processed_at = NULL,
                attempt_count = attempt_count + 1
            WHERE event_id = %s
              AND processing_status IN ('pending', 'failed')
            """,
            (max_attempts, max_attempts, retry_delay_seconds,
             error_message[:1000], event_id)
        )

    # Gennemfører en parameteriseret statusopdatering i en transaktion.
    def _execute_update(self, sql: str, params: tuple[Any, ...]) -> None:
        connection = get_database_connection()
        try:
            cursor = connection.cursor()
            try:
                cursor.execute(sql, params)
                connection.commit()
            except Exception:
                connection.rollback()
                raise
            finally:
                cursor.close()
        finally:
            connection.close()
