# Importerer funktionalitet til logging og ventetid
import logging
import time

from infrastructure.database.mysql_submission_repository import (
    MySQLSubmissionRepository
)
from infrastructure.database.mysql_event_repository import (
    MySQLEventRepository
)
from infrastructure.database.mysql_integration_repository import (
    MySQLIntegrationRepository
)
from infrastructure.integration.http_integration_adapter import (
    HTTPIntegrationAdapter
)
from infrastructure.ml.isolation_forest_adapter import (
    IsolationForestAdapter
)

from application.events.event_dispatcher import EventDispatcher
from application.events.event_handlers import (
    ValidationHandler,
    AnomalyHandler,
    PublicationHandler
)
from application.events.integration_handler import IntegrationHandler
from application.events.event_processor import EventProcessor


# Konfigurerer logging til overvågning af Event Worker
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def main() -> None:
    # Initialiserer konkrete Infrastructure Adapters
    submission_repository = MySQLSubmissionRepository()
    event_repository = MySQLEventRepository()
    integration_repository = MySQLIntegrationRepository()
    integration_service = HTTPIntegrationAdapter()
    anomaly_detection_service = IsolationForestAdapter()

    # Fælles retry-konfiguration for handler og processor
    max_attempts = 3

    # Initialiserer Event Dispatcher og Event Handlers
    dispatcher = EventDispatcher()
    validation_handler = ValidationHandler(submission_repository)
    anomaly_handler = AnomalyHandler(
        submission_repository,
        anomaly_detection_service
    )
    publication_handler = PublicationHandler(submission_repository)
    integration_handler = IntegrationHandler(
        submission_repository,
        integration_repository,
        integration_service,
        max_attempts=max_attempts
    )

    # Registrerer automatisk regelbaseret validering
    dispatcher.register(
        "ProductDataReceived",
        validation_handler.handle
    )

    # Registrerer automatisk ML-baseret anomalivurdering
    dispatcher.register(
        "ProductDataValidated",
        anomaly_handler.handle
    )

    # Registrerer automatisk publicering
    dispatcher.register(
        "ProductDataApproved",
        publication_handler.handle
    )

    # Registrerer automatisk overførsel til AX og Product Tool
    dispatcher.register(
        "ProductDataPublished",
        integration_handler.handle
    )

    # Initialiserer Event Processor
    processor = EventProcessor(
        event_repository=event_repository,
        dispatcher=dispatcher,
        max_attempts=max_attempts,
        retry_delay_seconds=10
    )

    logger.info("Flying Tiger Event Worker startet")
    logger.info("Validation Handler registreret")
    logger.info("Anomaly Handler registreret")
    logger.info("Publication Handler registreret")
    logger.info("Integration Handler registreret")
    logger.info("Afventer nye Domain Events")

    try:
        # Undersøger løbende databasen for nye hændelser
        while True:
            try:
                processed_count = processor.process_pending_events()

                if processed_count > 0:
                    logger.info(
                        "%s events behandlet",
                        processed_count
                    )

            except Exception:
                # Håndterer midlertidige behandlingsfejl
                logger.exception("Fejl under event-behandling")

            # Undgår konstant belastning af databasen
            time.sleep(2)

    except KeyboardInterrupt:
        logger.info("Event Worker stoppet")


# Starter kun worker ved direkte afvikling af filen
if __name__ == "__main__":
    main()
