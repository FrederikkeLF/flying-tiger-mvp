# Importerer de nødvendige komponenter fra domænelaget
from domain.product_data import ProductData
from domain.product_submission import ProductSubmission
from domain.product_submission_repository import ProductSubmissionRepository


# SubmitProductData fungerer som en Application Service.
#
# Formålet er at koordinere vores use case for modtagelse
# og registrering af produktdata fra en leverandør.
#
# Application Service koordinerer domæneobjekter og repositories,
# men indeholder ikke selv domænets forretningsregler.
class SubmitProductData:

    def __init__(
        self,
        repository: ProductSubmissionRepository
    ):

        # Modtager repository gennem Dependency Injection.
        # Servicen er dermed uafhængig af lagringsteknologien.
        self._repository = repository

    # Udfører vores use case for indsendelse af produktdata
    def execute(
        self,
        product_data: ProductData
    ) -> ProductSubmission:

        # Opretter en ny produktindsendelse gennem Aggregate Root
        submission = ProductSubmission(product_data)

        # Gemmer produktindsendelsen gennem repository-interfacet
        self._repository.save(submission)

        # Returnerer den oprettede produktindsendelse
        return submission