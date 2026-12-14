# Unit tests af Integration Handler uden database og netværk.
from types import SimpleNamespace
from unittest.mock import Mock, call
from uuid import uuid4

import pytest

from application.events.integration_handler import IntegrationHandler
from domain.domain_events import DomainEvent
from domain.integration_repository import IntegrationRepository
from domain.integration_status import IntegrationStatus
from domain.product_data import ProductData
from domain.product_integration_service import IntegrationDestination, ProductIntegrationService
from domain.product_submission_repository import ProductSubmissionRepository
from domain.submission_status import SubmissionStatus

AX = IntegrationDestination.AX
PT = IntegrationDestination.PRODUCT_TOOL


def registration(destination, status=IntegrationStatus.PENDING):
    return SimpleNamespace(destination=destination, status=status)


@pytest.fixture
def setup():
    submission_id = str(uuid4())
    product = ProductData(sku='FT-TEST', product_name='Test Mug',
                          supplier_id='SUP-001', category='Kitchen',
                          material='Ceramic', weight_g=350,
                          height_cm=10, width_cm=8, length_cm=8)
    submissions = Mock(spec=ProductSubmissionRepository)
    integrations = Mock(spec=IntegrationRepository)
    service = Mock(spec=ProductIntegrationService)
    submissions.get_by_id.return_value = SimpleNamespace(
        status=SubmissionStatus.PUBLISHED, product_data=product)
    integrations.get_by_submission.return_value = [registration(AX), registration(PT)]
    event = DomainEvent(submission_id=submission_id, event_type='ProductDataPublished')
    handler = IntegrationHandler(submissions, integrations, service)
    return SimpleNamespace(id=submission_id, product=product, submissions=submissions,
                           integrations=integrations, service=service, event=event, handler=handler)


def test_success_both_destinations(setup):
    s = setup
    s.handler.handle(s.event)
    s.integrations.initialize.assert_called_once_with(s.id)
    s.integrations.get_by_submission.assert_called_once_with(s.id)
    assert s.service.transfer.call_args_list == [call(s.id, s.product, AX), call(s.id, s.product, PT)]
    assert s.integrations.mark_succeeded.call_args_list == [call(s.id, AX), call(s.id, PT)]
    s.integrations.mark_failed.assert_not_called()


@pytest.mark.parametrize('status', [status for status in SubmissionStatus if status != SubmissionStatus.PUBLISHED])
def test_unpublished_not_transferred(setup, status):
    s = setup
    s.submissions.get_by_id.return_value.status = status
    s.handler.handle(s.event)
    s.integrations.initialize.assert_not_called()
    s.service.transfer.assert_not_called()


def test_unknown_submission(setup):
    s = setup
    s.submissions.get_by_id.return_value = None
    with pytest.raises(LookupError):
        s.handler.handle(s.event)
    s.integrations.initialize.assert_not_called()
    s.service.transfer.assert_not_called()


@pytest.mark.parametrize('failed, successful', [(AX, PT), (PT, AX)])
def test_partial_failure(setup, failed, successful):
    s = setup
    def transfer(submission_id, product, destination):
        if destination == failed:
            raise RuntimeError('Connection failed')
    s.service.transfer.side_effect = transfer
    with pytest.raises(RuntimeError, match='Integration failed'):
        s.handler.handle(s.event)
    assert s.service.transfer.call_count == 2
    s.integrations.mark_failed.assert_called_once_with(s.id, failed, 'Connection failed', 3)
    s.integrations.mark_succeeded.assert_called_once_with(s.id, successful)


def test_retry_only_failed_destination(setup):
    s = setup
    s.integrations.get_by_submission.return_value = [
        registration(AX, IntegrationStatus.SUCCEEDED), registration(PT, IntegrationStatus.FAILED)]
    s.handler.handle(s.event)
    s.service.transfer.assert_called_once_with(s.id, s.product, PT)
    s.integrations.mark_succeeded.assert_called_once_with(s.id, PT)
    s.integrations.mark_failed.assert_not_called()


def test_repeated_event_no_transfer(setup):
    s = setup
    s.integrations.get_by_submission.return_value = [
        registration(AX, IntegrationStatus.SUCCEEDED), registration(PT, IntegrationStatus.SUCCEEDED)]
    s.handler.handle(s.event)
    s.service.transfer.assert_not_called()
    s.integrations.mark_succeeded.assert_not_called()
    s.integrations.mark_failed.assert_not_called()


def test_dead_letter_not_retried(setup):
    s = setup
    s.integrations.get_by_submission.return_value = [
        registration(AX, IntegrationStatus.SUCCEEDED), registration(PT, IntegrationStatus.DEAD_LETTER)]
    with pytest.raises(RuntimeError, match='Dead letter'):
        s.handler.handle(s.event)
    s.service.transfer.assert_not_called()
    s.integrations.mark_failed.assert_not_called()
    s.integrations.mark_succeeded.assert_not_called()


def test_both_fail(setup):
    s = setup
    s.service.transfer.side_effect = RuntimeError('Connection failed')
    with pytest.raises(RuntimeError, match='Integration failed'):
        s.handler.handle(s.event)
    assert s.integrations.mark_failed.call_args_list == [
        call(s.id, AX, 'Connection failed', 3), call(s.id, PT, 'Connection failed', 3)]
    s.integrations.mark_succeeded.assert_not_called()


def test_invalid_retry_configuration(setup):
    s = setup
    with pytest.raises(ValueError):
        IntegrationHandler(s.submissions, s.integrations, s.service, max_attempts=0)


def test_database_failure_propagates(setup):
    s = setup
    s.integrations.mark_succeeded.side_effect = RuntimeError('Database unavailable')
    with pytest.raises(RuntimeError, match='Database unavailable'):
        s.handler.handle(s.event)
    s.integrations.mark_failed.assert_not_called()
