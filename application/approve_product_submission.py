# Importerer domænets Aggregate Root og Repository Interface
from domain.product_submission import ProductSubmission
from domain.product_submission_repository import ProductSubmissionRepository


# Application Service til manuel godkendelse af produktdata.
#
# Servicen koordinerer vores use case, mens Aggregate Root
# håndhæver de forretningsmæssige regler.
class ApproveProductSubmission:

    def __init__(
        self,
        repository: ProductSubmissionRepository
    ):

        # Modtager repository gennem Dependency Injection
        self._repository = repository

    # Udfører manuel godkendelse af en produktindsendelse
    def execute(
        self,
        submission_id: str
    ) -> ProductSubmission:

        # Henter den eksisterende produktindsendelse
        submission = self._repository.get_by_id(submission_id)

        # Kontrollerer, om produktindsendelsen findes
        if submission is None:
            raise LookupError(
                "Produktindsendelsen findes ikke."
            )

        # Aktiverer manuel godkendelse gennem Aggregate Root
        submission.approve_manually()

        # Gemmer opdateret status og Domain Events
        self._repository.save(submission)

        # Returnerer den godkendte produktindsendelse
        return submission