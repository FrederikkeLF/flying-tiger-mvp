# Event Handler til automatisk overfoersel af produktdata
# Aktiveres ved ProductDataPublished

import logging

from domain.domain_events import DomainEvent
from domain.submission_status import SubmissionStatus
from domain.integration_status import IntegrationStatus

from domain.product_submission_repository import (
    ProductSubmissionRepository
)

from domain.integration_repository import (
    IntegrationRepository
)

from domain.product_integration_service import (
    ProductIntegrationService
)


logger = logging.getLogger(__name__)


class IntegrationHandler:

    def __init__(
        self,
        submission_repository: ProductSubmissionRepository,
        integration_repository: IntegrationRepository,
        integration_service: ProductIntegrationService,
        max_attempts: int = 3
    ):

        if max_attempts < 1:
            raise ValueError("Max attempts skal vaere positiv.")

        # Dependency Injection gennem eksisterende Ports
        self._submission_repository = submission_repository
        self._integration_repository = integration_repository
        self._integration_service = integration_service
        self._max_attempts = max_attempts

    def handle(self, event: DomainEvent) -> None:

        # Henter den tilhoerende produktindsendelse
        submission = self._submission_repository.get_by_id(
            event.submission_id
        )

        if submission is None:
            raise LookupError(
                "Produktindsendelsen findes ikke."
            )

        # Kun publicerede produktdata maa overfoeres
        if submission.status != SubmissionStatus.PUBLISHED:
            return

        # Opretter integrationsregistreringer for begge systemer
        self._integration_repository.initialize(
            event.submission_id
        )

        integrations = (
            self._integration_repository.get_by_submission(
                event.submission_id
            )
        )

        # Samler fejl, saa begge destinationer forsoeges
        errors: list[str] = []

        for integration in integrations:

            destination = integration.destination

            # Springer allerede succesfulde integrationer over
            if integration.status == IntegrationStatus.SUCCEEDED:
                continue

            # Dead letter maa ikke genforsoeges automatisk
            if integration.status == IntegrationStatus.DEAD_LETTER:

                errors.append(
                    f"{destination.value}: Dead letter"
                )

                continue

            try:

                # Overfoerer produktdata gennem Integration Port
                self._integration_service.transfer(
                    event.submission_id,
                    submission.product_data,
                    destination
                )

            except Exception as error:

                # Registrerer fejlet overfoersel i MySQL
                self._integration_repository.mark_failed(
                    event.submission_id,
                    destination,
                    str(error),
                    self._max_attempts
                )

                errors.append(
                    f"{destination.value}: {error}"
                )

                logger.warning(
                    "Integration fejlede: %s (%s)",
                    destination.value,
                    event.submission_id
                )

                # Fortsaetter med den anden destination
                continue

            # Registrerer succes efter bekraeftet HTTP-overfoersel
            self._integration_repository.mark_succeeded(
                event.submission_id,
                destination
            )

            logger.info(
                "Integration gennemfoert: %s (%s)",
                destination.value,
                event.submission_id
            )

        # Aktiverer eksisterende Event Processor retry,
        # hvis mindst en destination ikke blev gennemfoert
        if errors:
            raise RuntimeError(
                "Integration failed: " + "; ".join(errors)
            )
