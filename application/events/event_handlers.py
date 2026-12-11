# Importerer eksisterende domænekomponenter
from domain.domain_events import DomainEvent
from domain.submission_status import SubmissionStatus
from domain.product_submission_repository import ProductSubmissionRepository
from domain.anomaly_detection_service import AnomalyDetectionService

# Importerer eksisterende Application Services
from application.validate_product_data import ValidateProductData
from application.assess_product_anomaly import AssessProductAnomaly
from application.publish_product_data import PublishProductData


# Event Handler til automatisk regelbaseret validering.
#
# Aktiveres ved hændelsen ProductDataReceived.
class ValidationHandler:

    def __init__(
        self,
        repository: ProductSubmissionRepository
    ):

        # Modtager repository gennem Dependency Injection
        self._repository = repository

        # Genbruger eksisterende Application Service
        self._validate_service = ValidateProductData(repository)

    def handle(self, event: DomainEvent) -> None:

        # Henter den tilhørende produktindsendelse
        submission = self._repository.get_by_id(
            event.submission_id
        )

        if submission is None:
            raise LookupError(
                "Produktindsendelsen findes ikke."
            )

        # Forhindrer gentagen validering
        if submission.status != SubmissionStatus.RECEIVED:
            return

        # Aktiverer regelbaseret validering
        self._validate_service.execute(
            event.submission_id
        )


# Event Handler til automatisk ML-baseret anomalivurdering.
#
# Aktiveres ved hændelsen ProductDataValidated.
class AnomalyHandler:

    def __init__(
        self,
        repository: ProductSubmissionRepository,
        anomaly_service: AnomalyDetectionService
    ):

        # Modtager repository gennem Dependency Injection
        self._repository = repository

        # Genbruger eksisterende Application Service
        self._assess_service = AssessProductAnomaly(
            repository,
            anomaly_service
        )

    def handle(self, event: DomainEvent) -> None:

        # Henter den tilhørende produktindsendelse
        submission = self._repository.get_by_id(
            event.submission_id
        )

        if submission is None:
            raise LookupError(
                "Produktindsendelsen findes ikke."
            )

        # Forhindrer gentagen anomalivurdering
        if submission.status != SubmissionStatus.VALIDATING:
            return

        # Sikrer gennemført regelbaseret validering
        if not submission.validation_completed:
            return

        # Produkter med valideringsfejl må ikke
        # gennemgå ML-baseret anomalivurdering
        if submission.validation_errors:
            return

        # Forhindrer gentagen ML-vurdering
        if submission.anomaly_score is not None:
            return

        # Aktiverer eksisterende Application Service
        self._assess_service.execute(
            event.submission_id
        )


# Event Handler til automatisk publicering.
#
# Aktiveres ved hændelsen ProductDataApproved.
class PublicationHandler:

    def __init__(
        self,
        repository: ProductSubmissionRepository
    ):

        # Modtager repository gennem Dependency Injection
        self._repository = repository

        # Genbruger eksisterende Application Service
        self._publish_service = PublishProductData(repository)

    def handle(self, event: DomainEvent) -> None:

        # Henter den tilhørende produktindsendelse
        submission = self._repository.get_by_id(
            event.submission_id
        )

        if submission is None:
            raise LookupError(
                "Produktindsendelsen findes ikke."
            )

        # Sikrer, at kun godkendte produktdata publiceres
        # og forhindrer gentagen publicering
        if submission.status != SubmissionStatus.APPROVED:
            return

        # Aktiverer eksisterende Application Service
        self._publish_service.execute(
            event.submission_id
        )