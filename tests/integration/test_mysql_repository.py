from dataclasses import replace
from uuid import uuid4
from typing import cast

import pytest

from domain.product_data import ProductData
from domain.product_submission import ProductSubmission
from domain.submission_status import SubmissionStatus

from infrastructure.database.connection import (
    get_database_connection
)
from infrastructure.database.mysql_submission_repository import (
    MySQLSubmissionRepository
)


# Dirigerer databaseforbindelsen til testmiljøet
@pytest.fixture(autouse=True)
def test_database_environment(monkeypatch):
    monkeypatch.setenv("DB_HOST", "127.0.0.1")
    monkeypatch.setenv("DB_PORT", "3308")
    monkeypatch.setenv("MYSQL_DATABASE", "flying_tiger")
    monkeypatch.setenv("MYSQL_USER", "test_user")
    monkeypatch.setenv("MYSQL_PASSWORD", "test_password")


# Opretter en rigtig MySQL Repository Adapter
@pytest.fixture
def repository():
    return MySQLSubmissionRepository()


# Opretter unikke testdata til hver test
@pytest.fixture
def valid_product():
    return ProductData(
        sku=f"TEST-{uuid4().hex[:12]}",
        product_name="MySQL Test Mug",
        supplier_id="TEST-SUP",
        category="Kitchen",
        material="Ceramic",
        weight_g=350,
        height_cm=10,
        width_cm=8,
        length_cm=8
    )


# Henter en indsendelses faktiske events fra MySQL
def get_events(submission_id: str) -> list[dict[str, str]]:
    connection = get_database_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT event_id, event_type, processing_status
            FROM domain_events
            WHERE submission_id = %s
            ORDER BY occurred_at, event_id
            """,
            (submission_id,)
        )

        # Angiver den forventede returtype fra MySQL
        return cast(
            list[dict[str, str]],
            cursor.fetchall()
        )

    finally:
        cursor.close()
        connection.close()



# Kontrollerer lagring og rekonstruktion
def test_save_and_retrieve(repository, valid_product):
    submission = ProductSubmission(valid_product)

    repository.save(submission)

    restored = MySQLSubmissionRepository().get_by_id(
        submission.submission_id
    )

    assert restored is not None
    assert restored.submission_id == submission.submission_id
    assert restored.product_data == valid_product
    assert restored.status == SubmissionStatus.RECEIVED
    assert restored.created_at == submission.created_at
    assert restored.updated_at == submission.updated_at


# Kontrollerer opdatering af eksisterende produktdata
def test_update_submission(repository, valid_product):
    submission = ProductSubmission(valid_product)
    repository.save(submission)

    submission.start_validation()
    submission.validate()
    repository.save(submission)

    restored = repository.get_by_id(
        submission.submission_id
    )

    assert restored is not None
    assert restored.status == SubmissionStatus.VALIDATING
    assert restored.validation_completed is True
    assert restored.validation_errors == []


# Kontrollerer permanent lagring af valideringsfejl
def test_persist_validation_errors(
    repository, valid_product
):
    product = replace(
        valid_product,
        material=None,
        weight_g=-100
    )

    submission = ProductSubmission(product)

    submission.start_validation()
    submission.validate()

    repository.save(submission)

    restored = repository.get_by_id(
        submission.submission_id
    )

    assert restored is not None
    assert restored.status == SubmissionStatus.PENDING_REVIEW

    assert restored.validation_errors == [
        "Materiale mangler.",
        "Vægt skal være et positivt tal."
    ]


# Kontrollerer permanent lagring af anomaly score
def test_persist_anomaly_score(repository, valid_product):
    submission = ProductSubmission(valid_product)

    submission.start_validation()
    submission.validate()

    submission.assess_anomaly(
        anomaly_score=0.25,
        is_anomaly=True
    )

    repository.save(submission)

    restored = repository.get_by_id(
        submission.submission_id
    )

    assert restored is not None
    assert restored.anomaly_score == pytest.approx(0.25)
    assert restored.status == SubmissionStatus.PENDING_REVIEW


# Kontrollerer lagring af Domain Events
def test_persist_domain_events(repository, valid_product):
    submission = ProductSubmission(valid_product)

    submission.start_validation()
    submission.validate()

    repository.save(submission)

    events = get_events(submission.submission_id)

    assert len(events) == 2

    assert {event["event_type"] for event in events} == {
        "ProductDataReceived",
        "ProductDataValidated"
    }

    assert all(
        event["processing_status"] == "pending"
        for event in events
    )


# Kontrollerer at gentagen lagring ikke skaber ekstra events
def test_repeated_save(repository, valid_product):
    submission = ProductSubmission(valid_product)

    repository.save(submission)
    repository.save(submission)

    events = get_events(submission.submission_id)

    assert len(events) == 1
    assert submission.pull_events() == []


# Kontrollerer at rekonstruktion ikke genererer nye events
def test_reconstitution_without_events(
    repository, valid_product
):
    submission = ProductSubmission(valid_product)

    repository.save(submission)

    restored = repository.get_by_id(
        submission.submission_id
    )

    assert restored is not None
    assert restored.pull_events() == []

    repository.save(restored)

    assert len(get_events(submission.submission_id)) == 1


# Kontrollerer hentning af flere indsendelser
def test_get_all(repository, valid_product):
    first = ProductSubmission(valid_product)
    second = ProductSubmission(valid_product)

    repository.save(first)
    repository.save(second)

    submissions = repository.get_all()

    ids = {
        submission.submission_id
        for submission in submissions
    }

    assert first.submission_id in ids
    assert second.submission_id in ids


# Kontrollerer håndtering af ukendte Submission IDs
def test_unknown_submission(repository):
    assert repository.get_by_id(str(uuid4())) is None


# Kontrollerer at events fjernes fra aggregatets
# midlertidige event-liste efter vellykket commit
def test_events_cleared_after_commit(
    repository, valid_product
):
    submission = ProductSubmission(valid_product)

    repository.save(submission)

    assert submission.pull_events() == []
    assert len(get_events(submission.submission_id)) == 1
