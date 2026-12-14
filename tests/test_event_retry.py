# Integrationstest af retry med rigtig MySQL og simuleret handlerfejl.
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


def test_event_retry() -> None:
    # Bruger en særskilt syntetisk event-type på det eksisterende testprodukt.
    event_id = str(uuid4())
    event_type = "RetryTestEvent"
    repository = MySQLEventRepository()
    dispatcher = EventDispatcher()
    calls = 0

    def flaky_handler(event: DomainEvent) -> None:
        nonlocal calls
        assert event.event_id == event_id
        calls += 1
        if calls == 1:
            raise RuntimeError("Simuleret midlertidig handlerfejl")

    dispatcher.register(event_type, flaky_handler)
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

    # Første forsøg fejler med vilje.
    assert processor.process_pending_events() == 0
    failed = read_event(event_id)
    assert failed["processing_status"] == "failed"
    assert failed["attempt_count"] == 1
    assert failed["next_retry_at"] is not None
    assert failed["processed_at"] is None
    assert "Simuleret midlertidig handlerfejl" in failed["last_error"]
    print("Første forsøg: failed, attempt_count = 1", flush=True)

    # Hændelsen må ikke behandles igen før retry-tidspunktet.
    assert not repository.get_pending_events()
    print("Retry-interval respekteret", flush=True)

    # Poller indtil hændelsen igen kan behandles.
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if processor.process_pending_events() == 1:
            break
        time.sleep(0.5)
    final = read_event(event_id)
    assert final["processing_status"] == "processed"
    assert final["attempt_count"] == 1
    assert final["processed_at"] is not None
    assert final["next_retry_at"] is None
    assert final["last_error"] is None
    assert calls == 2
    print("Andet forsøg: processed, attempt_count = 1")
    print("Test-event ID:", event_id)
    print("RETRY TEST BESTÅET")


if __name__ == "__main__":
    test_event_retry()
