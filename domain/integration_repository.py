# Abstrakt repository til registrering af systemintegrationer

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from domain.integration_status import IntegrationStatus

from domain.product_integration_service import (
    IntegrationDestination
)


# Repræsenterer en integrationsregistrering
@dataclass(frozen=True)
class ProductIntegration:

    submission_id: str
    destination: IntegrationDestination
    status: IntegrationStatus
    attempt_count: int
    last_error: str | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


# Repository Port i vores hexagonale arkitektur
class IntegrationRepository(ABC):

    @abstractmethod
    def initialize(self, submission_id: str) -> None:

        # Opretter integrationsregistreringer for begge
        # destinationssystemer uden at overskrive eksisterende
        pass

    @abstractmethod
    def get_by_submission(
        self,
        submission_id: str
    ) -> list[ProductIntegration]:

        # Henter integrationsstatus for begge destinationer
        pass

    @abstractmethod
    def mark_succeeded(
        self,
        submission_id: str,
        destination: IntegrationDestination
    ) -> None:

        # Registrerer en succesfuld overfoersel
        pass

    @abstractmethod
    def mark_failed(
        self,
        submission_id: str,
        destination: IntegrationDestination,
        error_message: str,
        max_attempts: int = 3
    ) -> None:

        # Registrerer en fejl og markerer dead letter,
        # hvis det maksimale antal forsoeg er naaet
        pass
