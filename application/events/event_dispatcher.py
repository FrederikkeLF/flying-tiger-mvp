# Importerer funktionalitet til registrering af Event Handlers
from collections.abc import Callable

# Importerer domænets eksisterende DomainEvent
from domain.domain_events import DomainEvent


# Definerer den fælles kontrakt for en Event Handler.
# En handler modtager en Domain Event og udfører en handling.
EventHandler = Callable[[DomainEvent], None]


# EventDispatcher koordinerer distributionen af Domain Events
# til de registrerede Event Handlers.
#
# Dispatcher har ikke kendskab til konkrete forretningsregler,
# Application Services eller databaseteknologier.
class EventDispatcher:

    def __init__(self) -> None:

        # Registrerer handlers efter deres event-type
        self._handlers: dict[str, list[EventHandler]] = {}

    # Registrerer en handler til en bestemt event-type
    def register(
        self,
        event_type: str,
        handler: EventHandler
    ) -> None:

        handlers = self._handlers.setdefault(event_type, [])

        # Forhindrer gentagen registrering af samme handler
        if handler not in handlers:
            handlers.append(handler)

    # Distribuerer en Domain Event til relevante handlers
    def dispatch(self, event: DomainEvent) -> None:

        # Finder handlers til den modtagne event-type
        handlers = self._handlers.get(event.event_type, [])

        # Aktiverer de registrerede handlers
        for handler in handlers:
            handler(event)