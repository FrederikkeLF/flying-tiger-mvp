# Importerer domænets Aggregate Root og Repository Interface
from domain.product_submission import ProductSubmission
from domain.product_submission_repository import ProductSubmissionRepository


# ValidateProductData fungerer som en Application Service.
#
# Formålet er at koordinere vores use case for
# regelbaseret kvalitetssikring af produktdata.
#
# Selve forretningsreglerne håndhæves fortsat i domænelaget.
class ValidateProductData:

    def __init__(
        self,
        repository: ProductSubmissionRepository
    ):

        # Modtager repository gennem Dependency Injection
        self._repository = repository

    # Udfører vores use case for validering af produktdata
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

        # Påbegynder valideringen gennem Aggregate Root
        submission.start_validation()

        # Gennemfører den regelbaserede domænevalidering
        submission.validate()

        # Gemmer den opdaterede produktindsendelse
        self._repository.save(submission)

        # Returnerer resultatet af kvalitetssikringen
        return submission