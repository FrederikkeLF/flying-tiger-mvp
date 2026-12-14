# Importerer funktionalitet til kopiering af domæneobjekter
from copy import deepcopy

# Importerer vores Aggregate Root og Repository Interface
from domain.product_submission import ProductSubmission
from domain.product_submission_repository import ProductSubmissionRepository


# InMemorySubmissionRepository fungerer som en udgående
# Adapter i vores Hexagonal Architecture.
#
# Repositoryet implementerer den kontrakt, som er
# defineret i ProductSubmissionRepository.
#
# Produktindsendelser gemmes midlertidigt i hukommelsen
# frem for i en database.
class InMemorySubmissionRepository(ProductSubmissionRepository):

    def __init__(self):

        # Opretter en dictionary til lagring af indsendelser.
        # Submission ID anvendes som unik nøgle.
        self._submissions: dict[str, ProductSubmission] = {}

    # Gemmer en ny indsendelse eller opdaterer en eksisterende.
    def save(self, submission: ProductSubmission) -> None:

        # Gemmer en kopi, så efterfølgende ændringer af objektet
        # ikke automatisk ændrer den gemte version.
        self._submissions[submission.submission_id] = deepcopy(submission)

    # Henter en produktindsendelse ud fra dens unikke ID.
    # Returnerer None, hvis indsendelsen ikke findes.
    def get_by_id(
        self, submission_id: str
    ) -> ProductSubmission | None:

        return deepcopy(self._submissions.get(submission_id))

    # Returnerer kopier af alle gemte produktindsendelser.
    def get_all(self) -> list[ProductSubmission]:

        return deepcopy(list(self._submissions.values()))