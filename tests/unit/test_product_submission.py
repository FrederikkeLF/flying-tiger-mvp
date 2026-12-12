from dataclasses import FrozenInstanceError, replace
from uuid import UUID

import pytest

from domain.product_data import ProductData
from domain.product_submission import ProductSubmission
from domain.submission_status import SubmissionStatus


# Genanvendelige, gyldige produktdata.
@pytest.fixture
def valid_product():
    return ProductData(
        sku='FT-UNIT-002', product_name='Test Mug',
        supplier_id='SUP-001', category='Kitchen', material='Ceramic',
        weight_g=350, height_cm=10, width_cm=8, length_cm=8
    )


# Hjælpemetoder til at oprette aggregater i kendte tilstande.
def validated(product):
    submission = ProductSubmission(product)
    submission.start_validation()
    submission.validate()
    return submission


def assessed(product, is_anomaly=False):
    submission = validated(product)
    submission.assess_anomaly(0.02 if is_anomaly else -0.12, is_anomaly)
    return submission


def event_types(submission):
    return [event.event_type for event in submission.pull_events()]


# Kontrollerer identitet, starttilstand og den første domænehændelse.
def test_new_submission(valid_product):
    submission = ProductSubmission(valid_product)
    assert UUID(submission.submission_id)
    assert submission.status == SubmissionStatus.RECEIVED
    assert submission.product_data == valid_product
    assert not submission.validation_completed
    assert submission.validation_errors == []
    assert submission.anomaly_score is None
    assert submission.created_at == submission.updated_at
    events = submission.pull_events()
    assert len(events) == 1
    assert events[0].event_type == 'ProductDataReceived'
    assert events[0].submission_id == submission.submission_id
    assert submission.pull_events() == []


def test_unique_submission_identity(valid_product):
    assert ProductSubmission(valid_product).submission_id != ProductSubmission(valid_product).submission_id


def test_start_validation(valid_product):
    submission = ProductSubmission(valid_product)
    submission.start_validation()
    assert submission.status == SubmissionStatus.VALIDATING
    assert not submission.validation_completed


def test_successful_validation(valid_product):
    submission = validated(valid_product)
    assert submission.status == SubmissionStatus.VALIDATING
    assert submission.validation_completed
    assert submission.validation_errors == []
    assert event_types(submission) == ['ProductDataReceived', 'ProductDataValidated']


def test_failed_validation(valid_product):
    submission = validated(replace(valid_product, material=None))
    assert submission.status == SubmissionStatus.PENDING_REVIEW
    assert submission.validation_completed
    assert submission.validation_errors == ['Materiale mangler.']
    assert event_types(submission) == [
        'ProductDataReceived', 'ProductDataValidated',
        'ValidationFailed', 'ManualReviewRequested'
    ]


# Kontrollerer begge udfald af anomalivurderingen.
@pytest.mark.parametrize('is_anomaly, expected_status, expected_events', [
    (False, SubmissionStatus.APPROVED, ['ProductDataApproved']),
    (True, SubmissionStatus.PENDING_REVIEW, ['AnomalyDetected', 'ManualReviewRequested']),
])
def test_anomaly_assessment(valid_product, is_anomaly, expected_status, expected_events):
    submission = assessed(valid_product, is_anomaly)
    assert submission.status == expected_status
    assert submission.anomaly_score == (0.02 if is_anomaly else -0.12)
    assert event_types(submission) == [
        'ProductDataReceived', 'ProductDataValidated',
        'AnomalyAssessmentCompleted', *expected_events
    ]


# Tester manuel godkendelse og afvisning.
def test_manual_approval(valid_product):
    submission = assessed(valid_product, True)
    submission.pull_events()
    submission.approve_manually()
    assert submission.status == SubmissionStatus.APPROVED
    assert submission.anomaly_score == 0.02
    assert event_types(submission) == ['ProductDataApproved']


@pytest.mark.parametrize('is_anomaly', [True, False])
def test_rejection(valid_product, is_anomaly):
    submission = (assessed(valid_product, True) if is_anomaly
                  else validated(replace(valid_product, material=None)))
    submission.pull_events()
    submission.reject()
    assert submission.status == SubmissionStatus.REJECTED
    assert event_types(submission) == ['ProductDataRejected']


@pytest.mark.parametrize('manual_approval', [False, True])
def test_publication(valid_product, manual_approval):
    submission = assessed(valid_product, manual_approval)
    if manual_approval:
        submission.approve_manually()
    submission.pull_events()
    submission.publish()
    assert submission.status == SubmissionStatus.PUBLISHED
    assert event_types(submission) == ['ProductDataPublished']


# Ulovlige handlinger må ikke ændre tilstand eller skabe events.
@pytest.mark.parametrize('method, args', [
    ('validate', ()), ('assess_anomaly', (-0.12, False)),
    ('approve_manually', ()), ('reject', ()), ('publish', ()),
])
def test_invalid_actions_on_received(valid_product, method, args):
    submission = ProductSubmission(valid_product)
    submission.pull_events()
    updated_at = submission.updated_at
    with pytest.raises(ValueError):
        getattr(submission, method)(*args)
    assert submission.status == SubmissionStatus.RECEIVED
    assert submission.updated_at == updated_at
    assert submission.pull_events() == []


def test_cannot_assess_before_validation(valid_product):
    submission = ProductSubmission(valid_product)
    submission.start_validation()
    submission.pull_events()
    with pytest.raises(ValueError):
        submission.assess_anomaly(-0.12, False)
    assert submission.status == SubmissionStatus.VALIDATING
    assert submission.anomaly_score is None
    assert submission.pull_events() == []


@pytest.mark.parametrize('method, args', [
    ('start_validation', ()), ('validate', ()),
])
def test_cannot_repeat_validation(valid_product, method, args):
    submission = validated(valid_product)
    submission.pull_events()
    with pytest.raises(ValueError):
        getattr(submission, method)(*args)
    assert submission.status == SubmissionStatus.VALIDATING
    assert submission.pull_events() == []


@pytest.mark.parametrize('method, args', [
    ('approve_manually', ()), ('publish', ()),
    ('assess_anomaly', (-0.12, False)),
])
def test_cannot_bypass_validation_errors(valid_product, method, args):
    submission = validated(replace(valid_product, material=None))
    submission.pull_events()
    with pytest.raises(ValueError):
        getattr(submission, method)(*args)
    assert submission.status == SubmissionStatus.PENDING_REVIEW
    assert submission.validation_errors == ['Materiale mangler.']
    assert submission.pull_events() == []


@pytest.mark.parametrize('method', ['publish', 'reject', 'approve_manually'])
def test_published_submission_cannot_repeat_actions(valid_product, method):
    submission = assessed(valid_product)
    submission.publish()
    submission.pull_events()
    with pytest.raises(ValueError):
        getattr(submission, method)()
    assert submission.status == SubmissionStatus.PUBLISHED
    assert submission.pull_events() == []


@pytest.mark.parametrize('method', ['publish', 'approve_manually'])
def test_rejected_submission_cannot_be_approved_or_published(valid_product, method):
    submission = assessed(valid_product, True)
    submission.reject()
    submission.pull_events()
    with pytest.raises(ValueError):
        getattr(submission, method)()
    assert submission.status == SubmissionStatus.REJECTED
    assert submission.pull_events() == []


# Encapsulation: eksterne komponenter kan ikke ændre offentlige properties.
def test_validation_errors_are_copied(valid_product):
    submission = validated(replace(valid_product, material=None))
    errors = submission.validation_errors
    errors.clear()
    assert submission.validation_errors == ['Materiale mangler.']


@pytest.mark.parametrize('field, value', [
    ('status', SubmissionStatus.PUBLISHED), ('validation_completed', True),
    ('anomaly_score', 0.5), ('product_data', ProductData()),
])
def test_read_only_properties(valid_product, field, value):
    submission = ProductSubmission(valid_product)
    with pytest.raises(AttributeError):
        setattr(submission, field, value)


# Rekonstruktion må ikke skabe nye hændelser eller ændre identiteten.
def test_reconstitution(valid_product):
    original = validated(replace(valid_product, material=None))
    errors = original.validation_errors
    restored = ProductSubmission.reconstitute(
        submission_id=original.submission_id,
        product_data=original.product_data,
        status=original.status,
        validation_completed=original.validation_completed,
        validation_errors=errors,
        anomaly_score=original.anomaly_score,
        created_at=original.created_at,
        updated_at=original.updated_at,
    )
    errors.clear()
    assert restored.submission_id == original.submission_id
    assert restored.product_data == original.product_data
    assert restored.status == original.status
    assert restored.validation_completed == original.validation_completed
    assert restored.validation_errors == original.validation_errors
    assert restored.anomaly_score == original.anomaly_score
    assert restored.created_at == original.created_at
    assert restored.updated_at == original.updated_at
    assert restored.pull_events() == []


# Kontrollerer Value Object: værdilighed og immutability.
def test_product_data_value_equality(valid_product):
    assert valid_product == replace(valid_product)
    assert valid_product != replace(valid_product, weight_g=500)


def test_product_data_is_immutable(valid_product):
    with pytest.raises(FrozenInstanceError):
        setattr(valid_product, 'weight_g', 500)
