# Importerer funktionalitet til logging
import logging

# Importerer vores Event Repository Port
from domain.event_repository import EventRepository

# Importerer Event Dispatcher
from application.events.event_dispatcher import EventDispatcher


# Initialiserer logger til registrering af event-behandling
logger = logging.getLogger(__name__)


# EventProcessor koordinerer behandling af persistente
# Domain Events samt håndtering af fejl og retry.
class EventProcessor:

    def __init__(
        self,
        event_repository: EventRepository,
        dispatcher: EventDispatcher,
        max_attempts: int = 3,
        retry_delay_seconds: int = 10
    ):

        # Modtager komponenter gennem Dependency Injection
        self._event_repository = event_repository
        self._dispatcher = dispatcher

        # Konfiguration af retry-mekanismen
        self._max_attempts = max_attempts
        self._retry_delay_seconds = retry_delay_seconds

    # Gennemfører én behandlingsrunde
    def process_pending_events(
        self,
        limit: int = 100
    ) -> int:

        # Henter events, der er klar til behandling
        pending_events = (
            self._event_repository.get_pending_events(limit)
        )

        processed_count = 0

        # Behandler hver hændelse individuelt
        for pending_event in pending_events:

            event = pending_event.event

            try:

                # Aktiverer relevante Event Handlers
                self._dispatcher.dispatch(event)

            except Exception as error:

                # Registrerer behandlingsfejlen i loggen
                logger.exception(
                    "Fejl under behandling af event %s",
                    event.event_id
                )

                # Registrerer fejlen og planlægger retry
                self._event_repository.mark_failed(
                    event.event_id,
                    str(error),
                    self._max_attempts,
                    self._retry_delay_seconds
                )

                # Fortsætter med næste hændelse
                continue

            # Markerer først eventet som behandlet,
            # når alle relevante handlers er gennemført
            self._event_repository.mark_processed(
                event.event_id
            )

            processed_count += 1

            logger.info(
                "Event behandlet: %s (%s)",
                event.event_type,
                event.event_id
            )

        # Returnerer antal succesfuldt behandlede events
        return processed_count