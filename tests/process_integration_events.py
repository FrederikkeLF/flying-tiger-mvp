# Manuel behandling af én event-runde i udviklingsmiljøet.
# Den almindelige Event Worker skal være stoppet.

from application.events.event_dispatcher import EventDispatcher
from application.events.event_handlers import (
    ValidationHandler, AnomalyHandler, PublicationHandler,
)
from application.events.integration_handler import IntegrationHandler
from application.events.event_processor import EventProcessor
from infrastructure.database.mysql_submission_repository import MySQLSubmissionRepository
from infrastructure.database.mysql_event_repository import MySQLEventRepository
from infrastructure.database.mysql_integration_repository import MySQLIntegrationRepository
from infrastructure.integration.http_integration_adapter import HTTPIntegrationAdapter
from infrastructure.ml.isolation_forest_adapter import IsolationForestAdapter


def main() -> None:
    submissions = MySQLSubmissionRepository()
    events = MySQLEventRepository()
    integrations = MySQLIntegrationRepository()
    dispatcher = EventDispatcher()
    dispatcher.register('ProductDataReceived', ValidationHandler(submissions).handle)
    dispatcher.register('ProductDataValidated', AnomalyHandler(submissions, IsolationForestAdapter()).handle)
    dispatcher.register('ProductDataApproved', PublicationHandler(submissions).handle)
    dispatcher.register('ProductDataPublished', IntegrationHandler(submissions, integrations, HTTPIntegrationAdapter(), max_attempts=3).handle)
    processor = EventProcessor(events, dispatcher, max_attempts=3, retry_delay_seconds=10)

    # Ingen while-loop: processen afslutter efter én batch.
    count = processor.process_pending_events()
    print(f'Behandlingsrunde afsluttet: {count} succesfulde events.')


if __name__ == '__main__':
    main()
