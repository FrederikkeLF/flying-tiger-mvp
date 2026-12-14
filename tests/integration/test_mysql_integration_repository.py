# Integrationstests mod den isolerede MySQL-testdatabase
from datetime import timezone
from uuid import uuid4
from typing import cast

import pytest
from mysql.connector.errors import IntegrityError

from application.submit_product_data import SubmitProductData
from domain.product_data import ProductData
from domain.integration_status import IntegrationStatus as Status
from domain.product_integration_service import IntegrationDestination as Destination
from infrastructure.database.connection import get_database_connection
from infrastructure.database.mysql_submission_repository import MySQLSubmissionRepository
from infrastructure.database.mysql_integration_repository import MySQLIntegrationRepository


@pytest.fixture
def repository(monkeypatch):
    # Overskriver kun miljøvariabler under testen.
    for key, value in {
        'DB_HOST': '127.0.0.1', 'DB_PORT': '3308',
        'MYSQL_DATABASE': 'flying_tiger', 'MYSQL_USER': 'test_user',
        'MYSQL_PASSWORD': 'test_password',
    }.items():
        monkeypatch.setenv(key, value)
    connection = get_database_connection()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute('SELECT CURRENT_USER()')
            user = cast(tuple[str], cursor.fetchone())
            assert user[0].startswith('test_user@')
        finally:
            cursor.close()
    finally:
        connection.close()
    return MySQLIntegrationRepository()


@pytest.fixture
def submission_id(repository):
    product = ProductData(sku=f'INT-TEST-{uuid4().hex[:8]}',
        product_name='Test Mug', supplier_id='TEST-SUP',
        category='Kitchen', material='Ceramic', weight_g=350,
        height_cm=10, width_cm=8, length_cm=8)
    submission = SubmitProductData(MySQLSubmissionRepository()).execute(product)
    sid = submission.submission_id
    try:
        yield sid
    finally:
        # Sletter kun denne tests egne data i testdatabasen.
        connection = get_database_connection()
        try:
            cursor = connection.cursor()
            try:
                cursor.execute('DELETE FROM domain_events WHERE submission_id = %s', (sid,))
                cursor.execute('DELETE FROM product_submissions WHERE submission_id = %s', (sid,))
                connection.commit()
            except Exception:
                connection.rollback()
                raise
            finally:
                cursor.close()
        finally:
            connection.close()


def records(repository, sid):
    return {r.destination: r for r in repository.get_by_submission(sid)}


def test_initialize(repository, submission_id):
    repository.initialize(submission_id)
    rows = records(repository, submission_id)
    assert set(rows) == set(Destination)
    for row in rows.values():
        assert row.status == Status.PENDING
        assert row.attempt_count == 0
        assert row.last_error is None
        assert row.completed_at is None
        assert row.created_at.tzinfo == timezone.utc
        assert row.updated_at.tzinfo == timezone.utc


def test_initialize_idempotent(repository, submission_id):
    repository.initialize(submission_id)
    repository.mark_succeeded(submission_id, Destination.AX)
    before = records(repository, submission_id)
    repository.initialize(submission_id)
    assert records(repository, submission_id) == before


def test_success(repository, submission_id):
    repository.initialize(submission_id)
    repository.mark_succeeded(submission_id, Destination.AX)
    rows = records(repository, submission_id)
    ax = rows[Destination.AX]
    assert ax.status == Status.SUCCEEDED
    assert ax.attempt_count == 1
    assert ax.completed_at is not None
    assert ax.completed_at.tzinfo == timezone.utc
    assert rows[Destination.PRODUCT_TOOL].status == Status.PENDING


def test_failure(repository, submission_id):
    repository.initialize(submission_id)
    repository.mark_failed(submission_id, Destination.PRODUCT_TOOL, 'Timeout')
    row = records(repository, submission_id)[Destination.PRODUCT_TOOL]
    assert row.status == Status.FAILED
    assert row.attempt_count == 1
    assert row.last_error == 'Timeout'
    assert row.completed_at is None


def test_retry_success(repository, submission_id):
    repository.initialize(submission_id)
    repository.mark_succeeded(submission_id, Destination.AX)
    before = records(repository, submission_id)[Destination.AX]
    repository.mark_failed(submission_id, Destination.PRODUCT_TOOL, 'Timeout')
    repository.mark_succeeded(submission_id, Destination.PRODUCT_TOOL)
    rows = records(repository, submission_id)
    assert rows[Destination.AX] == before
    assert rows[Destination.PRODUCT_TOOL].status == Status.SUCCEEDED
    assert rows[Destination.PRODUCT_TOOL].attempt_count == 2
    assert rows[Destination.PRODUCT_TOOL].last_error is None


def test_dead_letter(repository, submission_id):
    repository.initialize(submission_id)
    for attempt in range(1, 4):
        repository.mark_failed(submission_id, Destination.AX, 'Unavailable')
        row = records(repository, submission_id)[Destination.AX]
        assert row.attempt_count == attempt
        assert row.status == (Status.DEAD_LETTER if attempt == 3 else Status.FAILED)
    assert row.last_error == 'Unavailable'


@pytest.mark.parametrize('terminal', [Status.SUCCEEDED, Status.DEAD_LETTER])
def test_terminal_status_protected(repository, submission_id, terminal):
    repository.initialize(submission_id)
    if terminal == Status.SUCCEEDED:
        repository.mark_succeeded(submission_id, Destination.AX)
    else:
        repository.mark_failed(submission_id, Destination.AX, 'Failure', max_attempts=1)
    before = records(repository, submission_id)[Destination.AX]
    repository.mark_failed(submission_id, Destination.AX, 'New error')
    repository.mark_succeeded(submission_id, Destination.AX)
    assert records(repository, submission_id)[Destination.AX] == before


def test_unknown_submission(repository):
    sid = str(uuid4())
    assert repository.get_by_submission(sid) == []
    with pytest.raises(IntegrityError):
        repository.initialize(sid)
    assert repository.get_by_submission(sid) == []


def test_invalid_max_attempts(repository, submission_id):
    repository.initialize(submission_id)
    before = records(repository, submission_id)
    with pytest.raises(ValueError):
        repository.mark_failed(submission_id, Destination.AX, 'Error', max_attempts=0)
    assert records(repository, submission_id) == before


def test_error_length(repository, submission_id):
    repository.initialize(submission_id)
    repository.mark_failed(submission_id, Destination.AX, 'x' * 1500)
    assert records(repository, submission_id)[Destination.AX].last_error == 'x' * 1000
