# Integrationstest af Dead Letter med rigtig MySQL og permanent handlerfejl.
import time
from typing import Any, cast
from uuid import uuid4

from application.events.event_dispatcher import EventDispatcher
from application.events.event_processor import EventProcessor
from domain.domain_events import DomainEvent
from infrastructure.database.connection import get_database_connection
from infrastructure.database.mysql_event_repository import MySQLEventRepository


# Henter testhændelsens aktuelle behandlingstilstand.
def read_event(event_id: str) -> dict[str, Any]:
    connection = get_database_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT * FROM domain_events WHERE event_id = %s",
                (event_id,)
            )
            row = cast(dict[str, Any] | None, cursor.fetchone())
            assert row is not None, "Testhændelsen findes ikke."
            return row
        finally:
            cursor.close()
    finally:
        connection.close()


def test_event_dead_letter() -> None:
    # Bruger en særskilt syntetisk event-type på det eksisterende testprodukt.
    event_id = str(uuid4())
    event_type = "DeadLetterTestEvent"
    repository = MySQLEventRepository()
    dispatcher = EventDispatcher()
    calls = 0

    def failing_handler(event: DomainEvent) -> None:
        nonlocal calls
        assert event.event_id == event_id
        calls += 1
        raise RuntimeError("Simuleret permanent handlerfejl")

    dispatcher.register(event_type, failing_handler)
    processor = EventProcessor(repository, dispatcher,
                               max_attempts=3, retry_delay_seconds=10)

    # Afbryder testen, hvis andre hændelser afventer behandling.
    # Den almindelige worker skal være stoppet under hele testen.
    connection = get_database_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute("SELECT COUNT(*) AS n FROM domain_events "
                           "WHERE processing_status IN ('pending', 'failed')")
            count = cast(dict[str, Any], cursor.fetchone())
            assert count["n"] == 0, "Event-køen skal være tom før testen."
            cursor.execute("SELECT submission_id FROM product_submissions "
                           "WHERE sku = %s AND status = 'published' "
                           "ORDER BY created_at DESC LIMIT 1", ("FT-12004",))
            row = cast(dict[str, Any] | None, cursor.fetchone())
            assert row is not None, "FT-12004 skal være publiceret."
            cursor.execute(
                "INSERT INTO domain_events "
                "(event_id, submission_id, event_type, occurred_at) "
                "VALUES (%s, %s, %s, UTC_TIMESTAMP(6))",
                (event_id, row["submission_id"], event_type)
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
    finally:
        connection.close()

    # Gennemfører tre mislykkede forsøg med det normale retry-interval.
    for attempt in range(1, 4):
        deadline = time.monotonic() + 25
        while calls < attempt and time.monotonic() < deadline:
            assert processor.process_pending_events() == 0
            if calls < attempt:
                time.sleep(0.5)

        assert calls == attempt, "Behandlingsforsøg blev ikke gennemført."
        row = read_event(event_id)
        assert row["attempt_count"] == attempt
        assert row["processed_at"] is None
        assert "Simuleret permanent handlerfejl" in row["last_error"]

        if attempt < 3:
            assert row["processing_status"] == "failed"
            assert row["next_retry_at"] is not None
            assert not repository.get_pending_events()
            print(f"Forsøg {attempt}: failed, attempt_count = {attempt}", flush=True)
        else:
            assert row["processing_status"] == "dead_letter"
            assert row["next_retry_at"] is None
            print("Forsøg 3: dead_letter, attempt_count = 3", flush=True)

    # Venter længere end retry-intervallet og kontrollerer,
    # at en permanent fejlet hændelse ikke aktiveres igen.
    time.sleep(11)
    assert not repository.get_pending_events()
    assert processor.process_pending_events() == 0
    assert calls == 3
    final = read_event(event_id)
    assert final["processing_status"] == "dead_letter"
    assert final["attempt_count"] == 3
    print("Ingen fjerde behandling")
    print("Test-event ID:", event_id)
    print("DEAD LETTER TEST BESTÅET")


if __name__ == "__main__":
    test_event_dead_letter()
