from dataclasses import replace
from unittest.mock import Mock

import pytest

from domain.product_data import ProductData
from domain.submission_status import SubmissionStatus
from domain.anomaly_detection_service import (
    AnomalyDetectionService,
    AnomalyAssessment
)

from infrastructure.in_memory_submission_repository import (
    InMemorySubmissionRepository
)

from application.submit_product_data import SubmitProductData
from application.validate_product_data import ValidateProductData
from application.assess_product_anomaly import AssessProductAnomaly
from application.approve_product_submission import ApproveProductSubmission
from application.reject_product_submission import RejectProductSubmission
from application.publish_product_data import PublishProductData


# Opretter et nyt repository til hver test
@pytest.fixture
def repository():
    return InMemorySubmissionRepository()


# Opretter gyldige produktdata
@pytest.fixture
def valid_product():
    return ProductData(
        sku="FT-APP-001",
        product_name="Test Mug",
        supplier_id="SUP-001",
        category="Kitchen",
        material="Ceramic",
        weight_g=350,
        height_cm=10,
        width_cm=8,
        length_cm=8
    )


# Simulerer ML-servicen uden at indlæse modellen
@pytest.fixture
def anomaly_service():
    service = Mock(spec=AnomalyDetectionService)

    service.assess.return_value = AnomalyAssessment(
        anomaly_score=-0.12,
        is_anomaly=False
    )

    return service


# Opretter og gemmer en produktindsendelse
@pytest.fixture
def submitted(repository, valid_product):
    return SubmitProductData(repository).execute(valid_product)


# Opretter en regelvalideret produktindsendelse
@pytest.fixture
def validated(repository, submitted):
    return ValidateProductData(repository).execute(
        submitted.submission_id
    )


# Kontrollerer modtagelse og lagring
def test_submit_product(repository, valid_product):
    result = SubmitProductData(repository).execute(valid_product)

    stored = repository.get_by_id(result.submission_id)

    assert stored is not None
    assert stored.status == SubmissionStatus.RECEIVED
    assert stored.product_data == valid_product


# Kontrollerer regelbaseret validering
def test_validate_product(repository, submitted):
    result = ValidateProductData(repository).execute(
        submitted.submission_id
    )

    stored = repository.get_by_id(result.submission_id)

    assert stored is not None
    assert stored.status == SubmissionStatus.VALIDATING
    assert stored.validation_completed is True
    assert stored.validation_errors == []


# Kontrollerer behandling af mangelfulde produktdata
def test_validate_incomplete_product(repository, valid_product):
    product = replace(valid_product, material=None)

    submission = SubmitProductData(repository).execute(product)

    result = ValidateProductData(repository).execute(
        submission.submission_id
    )

    assert result.status == SubmissionStatus.PENDING_REVIEW
    assert result.validation_errors == ["Materiale mangler."]


# Kontrollerer begge udfald af anomalivurderingen
@pytest.mark.parametrize("score, is_anomaly, expected_status", [
    (-0.12, False, SubmissionStatus.APPROVED),
    (0.25, True, SubmissionStatus.PENDING_REVIEW)
])
def test_assess_anomaly(
    repository, validated, anomaly_service,
    score, is_anomaly, expected_status
):
    anomaly_service.assess.return_value = AnomalyAssessment(
        anomaly_score=score,
        is_anomaly=is_anomaly
    )

    result = AssessProductAnomaly(
        repository, anomaly_service
    ).execute(validated.submission_id)

    stored = repository.get_by_id(result.submission_id)

    assert stored is not None
    assert stored.status == expected_status
    assert stored.anomaly_score == score

    anomaly_service.assess.assert_called_once_with(
        validated.product_data
    )


# Kontrollerer at ubehandlede produkter ikke anomalivurderes
def test_anomaly_before_validation(
    repository, submitted, anomaly_service
):
    with pytest.raises(ValueError):
        AssessProductAnomaly(
            repository, anomaly_service
        ).execute(submitted.submission_id)

    anomaly_service.assess.assert_not_called()


# Kontrollerer at produkter med valideringsfejl
# ikke sendes videre til ML-servicen
def test_anomaly_with_validation_errors(
    repository, valid_product, anomaly_service
):
    product = replace(valid_product, material=None)

    submission = SubmitProductData(repository).execute(product)

    ValidateProductData(repository).execute(
        submission.submission_id
    )

    with pytest.raises(ValueError):
        AssessProductAnomaly(
            repository, anomaly_service
        ).execute(submission.submission_id)

    anomaly_service.assess.assert_not_called()


# Kontrollerer at en ML-fejl ikke ændrer gemt tilstand
def test_anomaly_service_failure(
    repository, validated, anomaly_service
):
    anomaly_service.assess.side_effect = RuntimeError(
        "Simuleret ML-fejl"
    )

    with pytest.raises(RuntimeError):
        AssessProductAnomaly(
            repository, anomaly_service
        ).execute(validated.submission_id)

    stored = repository.get_by_id(validated.submission_id)

    assert stored is not None
    assert stored.status == SubmissionStatus.VALIDATING
    assert stored.anomaly_score is None


# Kontrollerer manuel godkendelse af en anomali
def test_manual_approval(
    repository, validated, anomaly_service
):
    anomaly_service.assess.return_value = AnomalyAssessment(
        anomaly_score=0.25,
        is_anomaly=True
    )

    AssessProductAnomaly(
        repository, anomaly_service
    ).execute(validated.submission_id)

    result = ApproveProductSubmission(repository).execute(
        validated.submission_id
    )

    stored = repository.get_by_id(result.submission_id)

    assert stored is not None
    assert stored.status == SubmissionStatus.APPROVED
    assert stored.anomaly_score == 0.25


# Kontrollerer afvisning af mangelfulde produktdata
def test_manual_rejection(repository, valid_product):
    product = replace(valid_product, material=None)

    submission = SubmitProductData(repository).execute(product)

    ValidateProductData(repository).execute(
        submission.submission_id
    )

    result = RejectProductSubmission(repository).execute(
        submission.submission_id
    )

    stored = repository.get_by_id(result.submission_id)

    assert stored is not None
    assert stored.status == SubmissionStatus.REJECTED


# Kontrollerer publicering af godkendte produktdata
def test_publish_product(
    repository, validated, anomaly_service
):
    AssessProductAnomaly(
        repository, anomaly_service
    ).execute(validated.submission_id)

    result = PublishProductData(repository).execute(
        validated.submission_id
    )

    stored = repository.get_by_id(result.submission_id)

    assert stored is not None
    assert stored.status == SubmissionStatus.PUBLISHED


# Kontrollerer ulovlige handlinger
@pytest.mark.parametrize("service_class", [
    ApproveProductSubmission,
    RejectProductSubmission,
    PublishProductData
])
def test_invalid_action(
    repository, submitted, service_class
):
    with pytest.raises(ValueError):
        service_class(repository).execute(
            submitted.submission_id
        )

    stored = repository.get_by_id(submitted.submission_id)

    assert stored is not None
    assert stored.status == SubmissionStatus.RECEIVED


# Kontrollerer ukendte Submission IDs
@pytest.mark.parametrize("service_class", [
    ValidateProductData,
    ApproveProductSubmission,
    RejectProductSubmission,
    PublishProductData
])
def test_unknown_submission(repository, service_class):
    with pytest.raises(LookupError):
        service_class(repository).execute("unknown-id")


# Kontrollerer ukendt ID ved anomalivurdering
def test_unknown_anomaly_submission(
    repository, anomaly_service
):
    with pytest.raises(LookupError):
        AssessProductAnomaly(
            repository, anomaly_service
        ).execute("unknown-id")

    anomaly_service.assess.assert_not_called()


# Kontrollerer at hentede objekter ikke automatisk
# kan ændre repositoryets gemte tilstand
def test_repository_isolation(repository, submitted):
    retrieved = repository.get_by_id(submitted.submission_id)

    assert retrieved is not None

    retrieved.start_validation()

    stored = repository.get_by_id(submitted.submission_id)

    assert stored is not None
    assert stored.status == SubmissionStatus.RECEIVED
