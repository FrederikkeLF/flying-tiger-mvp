# Importerer funktionalitet til abstrakte interfaces
from abc import ABC, abstractmethod
from dataclasses import dataclass

# Importerer domænets eksisterende DomainEvent
from domain.domain_events import DomainEvent


# Repræsenterer en hændelse, der afventer behandling,
# samt antallet af tidligere registrerede behandlingsforsøg.
@dataclass(frozen=True)
class PendingEvent:
    event: DomainEvent
    attempt_count: int


# EventRepository fungerer som en Outbound Port.
#
# Interfacet definerer, hvordan Application-laget
# kan hente og registrere behandling af Domain Events
# uden direkte afhængighed af databaseteknologien.
class EventRepository(ABC):

    @abstractmethod
    def get_pending_events(
        self,
        limit: int = 100
    ) -> list[PendingEvent]:

        # Henter ubehandlede events samt fejlede events,
        # der er klar til et nyt behandlingsforsøg.
        raise NotImplementedError

    @abstractmethod
    def mark_processed(
        self,
        event_id: str
    ) -> None:

        # Registrerer, at hændelsen er behandlet.
        raise NotImplementedError

    @abstractmethod
    def mark_failed(
        self,
        event_id: str,
        error_message: str,
        max_attempts: int = 3,
        retry_delay_seconds: int = 10
    ) -> None:

        # Registrerer et mislykket behandlingsforsøg
        # og planlægger et nyt forsøg, hvis muligt.
        #
        # Når det maksimale antal forsøg er nået,
        # markeres hændelsen som dead_letter.
        raise NotImplementedError