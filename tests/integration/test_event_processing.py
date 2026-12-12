from dataclasses import replace
from typing import cast, Any
from uuid import uuid4
from unittest.mock import Mock

import pytest

from domain.product_data import ProductData
from domain.domain_events import DomainEvent
from domain.submission_status import SubmissionStatus

from application.submit_product_data import SubmitProductData
from application.approve_product_submission import (
    ApproveProductSubmission
)

from application.events.event_dispatcher import EventDispatcher
from application.events.event_processor import EventProcessor
from application.events.event_handlers import (
    ValidationHandler,
    AnomalyHandler,
    PublicationHandler
)

from infrastructure.database.connection import (
    get_database_connection
)
from infrastructure.database.mysql_submission_repository import (
    MySQLSubmissionRepository
)
from infrastructure.database.mysql_event_repository import (
    MySQLEventRepository
)
from infrastructure.ml.isolation_forest_adapter import (
    IsolationForestAdapter
)


# Anvender udelukkende den isolerede testdatabase
@pytest.fixture(autouse=True)
def test_environment(monkeypatch):
    monkeypatch.setenv("DB_HOST", "127.0.0.1")
    monkeypatch.setenv("DB_PORT", "3308")
    monkeypatch.setenv("MYSQL_DATABASE", "flying_tiger")
    monkeypatch.setenv("MYSQL_USER", "test_user")
    monkeypatch.setenv("MYSQL_PASSWORD", "test_password")

    # Rydder tidligere testdata, så hver test starter
    # med en tom database og en tom event-kø.
    connection = get_database_connection()
    cursor = connection.cursor()

    try:
        # Sikkerhedskontrol inden sletning af testdata
        cursor.execute("SELECT CURRENT_USER()")
        user = cast(tuple[str], cursor.fetchone())

        assert user[0].startswith("test_user@")

        cursor.execute("DELETE FROM domain_events")
        cursor.execute("DELETE FROM validation_errors")
        cursor.execute("DELETE FROM product_submissions")

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


# Opretter de faktiske repositories
@pytest.fixture
def repository():
    return MySQLSubmissionRepository()


@pytest.fixture
def event_repository():
    return MySQLEventRepository()


# Indlæser den faktiske ML-model
@pytest.fixture(scope="module")
def anomaly_service():
    return IsolationForestAdapter()


# Opretter gyldige, syntetiske produktdata
@pytest.fixture
def product():
    return ProductData(
        sku=f"EVENT-TEST-{uuid4().hex[:8]}",
        product_name="Test Mug",
        supplier_id="TEST-SUP",
        category="Kitchen",
        material="Ceramic",
        weight_g=350,
        height_cm=10,
        width_cm=8,
        length_cm=8
    )


# Registrerer de faktiske Event Handlers
@pytest.fixture
def dispatcher(repository, anomaly_service):
    dispatcher = EventDispatcher()

    dispatcher.register(
        "ProductDataReceived",
        ValidationHandler(repository).handle
    )

    dispatcher.register(
        "ProductDataValidated",
        AnomalyHandler(repository, anomaly_service).handle
    )

    dispatcher.register(
        "ProductDataApproved",
        PublicationHandler(repository).handle
    )

    return dispatcher


@pytest.fixture
def processor(event_repository, dispatcher):
    return EventProcessor(
        event_repository=event_repository,
        dispatcher=dispatcher
    )


# Behandler event-køen indtil den er tom
def process_all(processor, event_repository):
    for _ in range(20):
        if not event_repository.get_pending_events():
            return

        processor.process_pending_events()

    pytest.fail("Event-køen blev ikke tømt.")


# Henter eventhistorik direkte fra testdatabasen
def get_events(submission_id: str) -> list[dict[str, Any]]:
    connection = get_database_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT *
            FROM domain_events
            WHERE submission_id = %s
            ORDER BY occurred_at, event_id
            """,
            (submission_id,)
        )

        return cast(
            list[dict[str, Any]],
            cursor.fetchall()
        )

    finally:
        cursor.close()
        connection.close()


# Tester automatisk behandling af et normalt produkt
def test_automatic_publication(
    repository, product, processor, event_repository
):
    submission = SubmitProductData(repository).execute(product)

    process_all(processor, event_repository)

    stored = repository.get_by_id(submission.submission_id)

    assert stored is not None
    assert stored.status == SubmissionStatus.PUBLISHED
    assert stored.anomaly_score is not None
    assert stored.anomaly_score < 0

    events = get_events(submission.submission_id)

    assert len(events) == 5

    assert [event["event_type"] for event in events] == [
        "ProductDataReceived",
        "ProductDataValidated",
        "AnomalyAssessmentCompleted",
        "ProductDataApproved",
        "ProductDataPublished"
    ]

    assert all(
        event["processing_status"] == "processed"
        for event in events
    )


# Tester automatisk håndtering af valideringsfejl
def test_validation_failure(
    repository, product, processor, event_repository
):
    invalid_product = replace(product, material=None)

    submission = SubmitProductData(repository).execute(
        invalid_product
    )

    process_all(processor, event_repository)

    stored = repository.get_by_id(submission.submission_id)

    assert stored is not None
    assert stored.status == SubmissionStatus.PENDING_REVIEW
    assert stored.anomaly_score is None
    assert stored.validation_errors == ["Materiale mangler."]

    events = get_events(submission.submission_id)

    assert len(events) == 4


# Tester Human-in-the-loop med den faktiske ML-model
def test_manual_approval(
    repository, product, processor, event_repository
):
    anomalous_product = replace(product, weight_g=15000)

    submission = SubmitProductData(repository).execute(
        anomalous_product
    )

    process_all(processor, event_repository)

    stored = repository.get_by_id(submission.submission_id)

    assert stored is not None
    assert stored.status == SubmissionStatus.PENDING_REVIEW
    assert stored.anomaly_score is not None
    assert stored.anomaly_score > 0

    ApproveProductSubmission(repository).execute(
        submission.submission_id
    )

    process_all(processor, event_repository)

    stored = repository.get_by_id(submission.submission_id)

    assert stored is not None
    assert stored.status == SubmissionStatus.PUBLISHED
    assert len(get_events(submission.submission_id)) == 7


# Tester gentagen levering af allerede behandlede events
def test_idempotent_handlers(
    repository, product, processor,
    event_repository, dispatcher
):
    submission = SubmitProductData(repository).execute(product)

    process_all(processor, event_repository)

    before = repository.get_by_id(submission.submission_id)

    assert before is not None

    for event_type in [
        "ProductDataReceived",
        "ProductDataValidated",
        "ProductDataApproved"
    ]:
        dispatcher.dispatch(DomainEvent(
            submission_id=submission.submission_id,
            event_type=event_type
        ))

    after = repository.get_by_id(submission.submission_id)

    assert after is not None
    assert after.status == SubmissionStatus.PUBLISHED
    assert after.updated_at == before.updated_at
    assert len(get_events(submission.submission_id)) == 5


# Tester retry ved en midlertidig handlerfejl
def test_retry(
    repository, product, event_repository
):
    submission = SubmitProductData(repository).execute(product)

    handler = Mock(side_effect=[
        RuntimeError("Simuleret midlertidig fejl"),
        None
    ])

    dispatcher = EventDispatcher()
    dispatcher.register("ProductDataReceived", handler)

    processor = EventProcessor(
        event_repository=event_repository,
        dispatcher=dispatcher,
        max_attempts=3,
        retry_delay_seconds=0
    )

    assert processor.process_pending_events() == 0

    event = get_events(submission.submission_id)[0]

    assert event["processing_status"] == "failed"
    assert event["attempt_count"] == 1
    assert event["last_error"] is not None

    assert processor.process_pending_events() == 1

    event = get_events(submission.submission_id)[0]

    assert event["processing_status"] == "processed"
    assert event["attempt_count"] == 1
    assert event["last_error"] is None
    assert handler.call_count == 2


# Tester dead letter ved gentagne handlerfejl
def test_dead_letter(
    repository, product, event_repository
):
    submission = SubmitProductData(repository).execute(product)

    handler = Mock(
        side_effect=RuntimeError("Simuleret permanent fejl")
    )

    dispatcher = EventDispatcher()
    dispatcher.register("ProductDataReceived", handler)

    processor = EventProcessor(
        event_repository=event_repository,
        dispatcher=dispatcher,
        max_attempts=3,
        retry_delay_seconds=0
    )

    for _ in range(3):
        assert processor.process_pending_events() == 0

    event = get_events(submission.submission_id)[0]

    assert event["processing_status"] == "dead_letter"
    assert event["attempt_count"] == 3
    assert event["last_error"] is not None
    assert event["next_retry_at"] is None

    assert processor.process_pending_events() == 0
    assert handler.call_count == 3

    assert event_repository.get_pending_events() == []


# Tester at fremtidige retries ikke behandles for tidligt
def test_retry_delay(
    repository, product, event_repository
):
    submission = SubmitProductData(repository).execute(product)

    handler = Mock(
        side_effect=RuntimeError("Simuleret fejl")
    )

    dispatcher = EventDispatcher()
    dispatcher.register("ProductDataReceived", handler)

    processor = EventProcessor(
        event_repository=event_repository,
        dispatcher=dispatcher,
        retry_delay_seconds=60
    )

    processor.process_pending_events()

    event = get_events(submission.submission_id)[0]

    assert event["processing_status"] == "failed"
    assert event["next_retry_at"] is not None

    assert processor.process_pending_events() == 0
    assert handler.call_count == 1
