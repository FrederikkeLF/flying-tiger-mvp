# Importerer domænets Aggregate Root, Repository
# og interface til anomalidetektion
from domain.product_submission import ProductSubmission
from domain.product_submission_repository import (
    ProductSubmissionRepository
)
from domain.anomaly_detection_service import (
    AnomalyDetectionService
)
from domain.submission_status import SubmissionStatus


# AssessProductAnomaly fungerer som en Application Service.
#
# Formålet er at koordinere anomalivurderingen
# af en eksisterende produktindsendelse.
#
# Servicen er uafhængig af den konkrete ML-model
# og den anvendte lagringsteknologi.
class AssessProductAnomaly:

    def __init__(
        self,
        repository: ProductSubmissionRepository,
        anomaly_service: AnomalyDetectionService
    ):

        # Modtager afhængigheder gennem Dependency Injection
        self._repository = repository
        self._anomaly_service = anomaly_service

    # Udfører vores use case for anomalivurdering
    def execute(
        self,
        submission_id: str
    ) -> ProductSubmission:

        # Henter den eksisterende produktindsendelse
        submission = self._repository.get_by_id(
            submission_id
        )

        # Kontrollerer, om produktindsendelsen findes
        if submission is None:
            raise LookupError(
                "Produktindsendelsen findes ikke."
            )

        # Kontrollerer, om indsendelsen er i korrekt status
        if submission.status != SubmissionStatus.VALIDATING:
            raise ValueError(
                "Indsendelsen skal være under validering."
            )

        # Kontrollerer resultatet af den regelbaserede validering
        if submission.validation_errors:
            raise ValueError(
                "Produktdata indeholder valideringsfejl."
            )

        # Gennemfører anomalivurderingen gennem domænets interface
        assessment = self._anomaly_service.assess(
            submission.product_data
        )

        # Overlader beslutningen om godkendelse eller
        # manuel gennemgang til Aggregate Root.
        # Aggregatet håndhæver også kravet om gennemført validering.
        submission.assess_anomaly(
            anomaly_score=assessment.anomaly_score,
            is_anomaly=assessment.is_anomaly
        )

        # Gemmer den opdaterede produktindsendelse
        self._repository.save(submission)

        # Returnerer resultatet af behandlingen
        return submission