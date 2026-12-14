# Importerer funktionalitet til kopiering og simulering af fejl
from copy import deepcopy
from typing import Any
from unittest.mock import patch

# Importerer MySQL-fejltypen
from mysql.connector import IntegrityError

# Importerer domænekomponenter
from domain.product_data import ProductData
from domain.product_submission import ProductSubmission

# Importerer databaseforbindelse og Repository Adapter
from infrastructure.database.connection import get_database_connection
from infrastructure.database.mysql_submission_repository import (
    MySQLSubmissionRepository
)


# Tester atomisk lagring og rollback ved en simuleret databasefejl
# Testen anvender en rigtig MySQL-database og et nyt Submission ID.
def test_rollback() -> None:
    repository = MySQLSubmissionRepository()

    # Opretter en mangelfuld produktindsendelse
    submission = ProductSubmission(
        ProductData(
            sku="FT-8001",
            product_name="Rollback Test Product"
        )
    )

    # Genererer valideringsfejl og Domain Events
    submission.start_validation()
    submission.validate()

    # Kopierer ventende events uden at tømme det originale aggregat
    events_before = deepcopy(submission).pull_events()
    assert len(submission.validation_errors) == 7
    assert len(events_before) == 4

    # Etablerer en rigtig databaseforbindelse
    connection = get_database_connection()
    cursor = connection.cursor()
    original_execute = cursor.execute
    completed_events = 0

    # MySQL Connector kan sende SQL som både tekst og bytes,
    # blandt andet ved den interne afvikling af executemany().
    def failing_execute(operation: Any, params: Any = None) -> Any:
        nonlocal completed_events

        sql_text = (
            operation.decode("utf-8")
            if isinstance(operation, (bytes, bytearray))
            else operation
        )

        # Fremprovokerer en fejl ved det andet Domain Event.
        # Dermed er både produktdata, valideringsfejl og mindst
        # ét event allerede skrevet, men endnu ikke committed.
        if "INSERT INTO domain_events" in sql_text:
            if completed_events == 1:
                raise IntegrityError(
                    "Simuleret fejl ved lagring af Domain Events"
                )

            result = original_execute(
                sql_text, params if params is not None else ()
            )
            completed_events += 1
            return result

        # Afvikler alle øvrige SQL-kommandoer normalt
        return original_execute(
            sql_text, params if params is not None else ()
        )

    try:
        # Erstatter kun forbindelsesopslag og cursoradfærd under testen.
        # Repository udfører stadig SQL og rollback mod rigtig MySQL.
        with patch(
            "infrastructure.database.mysql_submission_repository."
            "get_database_connection",
            return_value=connection
        ), patch.object(
            connection,
            "cursor",
            return_value=cursor
        ), patch.object(
            cursor,
            "execute",
            side_effect=failing_execute
        ):
            repository.save(submission)

    except IntegrityError as error:
        # Kontrollerer, at det netop var den tilsigtede fejl
        assert "Simuleret fejl" in str(error)
        assert completed_events == 1
        print("Forventet databasefejl registreret")

    else:
        raise AssertionError("Den forventede databasefejl opstod ikke")

    # Henter produktet gennem en ny databaseforbindelse
    assert repository.get_by_id(submission.submission_id) is None
    print("Produktindsendelse tilbageført")

    # Kontrollerer de to øvrige tabeller direkte i MySQL
    check_connection = get_database_connection()
    check_cursor = check_connection.cursor()

    try:
        check_cursor.execute(
            """
            SELECT COUNT(*) FROM validation_errors
            WHERE submission_id = %s
            """,
            (submission.submission_id,)
        )
        assert check_cursor.fetchone() == (0,)
        print("Valideringsfejl tilbageført")

        check_cursor.execute(
            """
            SELECT COUNT(*) FROM domain_events
            WHERE submission_id = %s
            """,
            (submission.submission_id,)
        )
        assert check_cursor.fetchone() == (0,)
        print("Ingen Domain Events gemt")

    finally:
        check_cursor.close()
        check_connection.close()

    # Kontrollerer, at rollback ikke har fjernet ventende events
    events_after = deepcopy(submission).pull_events()
    assert events_after == events_before
    print("Ventende Domain Events bevaret")
    print("ROLLBACK TEST BESTÅET")


# Gennemfører testen ved afvikling som Python-modul
if __name__ == "__main__":
    test_rollback()
