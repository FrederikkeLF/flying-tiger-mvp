# Importerer ABC og abstractmethod til definition
# af en abstrakt klasse, der fungerer som interface
from abc import ABC, abstractmethod

# Importerer vores Aggregate Root
from domain.product_submission import ProductSubmission


# ProductSubmissionRepository fungerer som en
# udgående Port i vores Hexagonal Architecture.
#
# Interfacet definerer, hvilke funktioner et repository
# skal tilbyde, uden at bestemme hvordan data lagres.
#
# Dermed er domænet uafhængigt af den konkrete database.
class ProductSubmissionRepository(ABC):

    # Gemmer en ny eller opdateret produktindsendelse
    @abstractmethod
    def save(self, submission: ProductSubmission) -> None:
        pass

    # Henter en produktindsendelse ud fra dens unikke ID.
    # Returnerer None, hvis indsendelsen ikke findes.
    @abstractmethod
    def get_by_id(
        self, submission_id: str
    ) -> ProductSubmission | None:
        pass

    # Henter alle registrerede produktindsendelser
    @abstractmethod
    def get_all(self) -> list[ProductSubmission]:
        pass