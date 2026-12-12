# Importerer funktionalitet til Value Objects,
# unikke identifikatorer og tidsregistrering
from dataclasses import dataclass, field
from uuid import uuid4
from datetime import datetime, timezone


# DomainEvent repræsenterer en betydningsfuld hændelse,
# der allerede er sket inden for vores Bounded Context.
#
# frozen=True sikrer, at hændelsen ikke ændres direkte
# efter oprettelse, da den repræsenterer noget historisk.
@dataclass(frozen=True)
class DomainEvent:

    # Identificerer den produktindsendelse,
    # som hændelsen vedrører
    submission_id: str

    # Navnet på den hændelse, der er indtruffet
    event_type: str

    # Genererer en unik identitet for hver hændelse
    event_id: str = field(
        default_factory=lambda: str(uuid4())
    )

    # Registrerer tidspunktet for hændelsen i UTC
    occurred_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )