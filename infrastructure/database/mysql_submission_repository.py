# Importerer funktionalitet til håndtering af tidsstempler
from datetime import timezone

# Kopierer aggregatet, så events ikke fjernes før commit
from copy import deepcopy

# Importerer domænets Aggregate Root og Value Object
from domain.product_submission import ProductSubmission
from domain.product_data import ProductData

# Importerer domænets statusværdier
from domain.submission_status import SubmissionStatus

# Importerer Repository-interfacet fra domænelaget
from domain.product_submission_repository import (
    ProductSubmissionRepository
)

# Importerer funktionen til etablering af databaseforbindelse
from infrastructure.database.connection import (
    get_database_connection
)

# Importerer funktionalitet til eksplicit typeangivelse
from typing import Any, cast

# MySQLSubmissionRepository fungerer som en konkret
# Outbound Adapter i vores Hexagonal Architecture.
#
# Adapteren oversætter mellem domæneobjekter og den
# relationelle database uden at gøre domænet afhængigt
# af MySQL eller SQL.
class MySQLSubmissionRepository(ProductSubmissionRepository):

    # Oversætter en række fra MySQL til et domæneobjekt.
    # Valideringsfejl modtages separat fra deres egen tabel.
    def _map_row_to_domain(
        self,
        row: dict[str, Any],
        validation_errors: list[str]
    ) -> ProductSubmission:

        # Genskaber ProductData som et Value Object
        product_data = ProductData(
            sku=row["sku"],
            product_name=row["product_name"],
            supplier_id=row["supplier_id"],
            category=row["category"],
            material=row["material"],
            weight_g=row["weight_g"],
            height_cm=row["height_cm"],
            width_cm=row["width_cm"],
            length_cm=row["length_cm"]
        )

        # Rekonstruerer Aggregate Root med eksisterende
        # identitet og forretningsmæssig tilstand
        return ProductSubmission.reconstitute(
            submission_id=row["submission_id"],
            product_data=product_data,

            # Oversætter databasens tekstværdi til domænets Enum
            status=SubmissionStatus(row["status"]),

            # Oversætter databasens 0 eller 1 til en boolean
            validation_completed=bool(
                row["validation_completed"]
            ),

            validation_errors=validation_errors,
            anomaly_score=row["anomaly_score"],

            # MySQL DATETIME indeholder ikke tidszoneinformation.
            # Tidsstemplerne er gemt i UTC og mærkes derfor som UTC.
            created_at=row["created_at"].replace(
                tzinfo=timezone.utc
            ),
            updated_at=row["updated_at"].replace(
                tzinfo=timezone.utc
            )
        )

    # Oversætter Aggregate Root og Value Object
    # til værdier, der kan gemmes i MySQL.
    def _map_domain_to_row(
        self,
        submission: ProductSubmission
    ) -> dict[str, Any]:

        # Henter det tilknyttede Value Object
        product_data = submission.product_data

        # Returnerer værdier i et databasevenligt format
        return {
            "submission_id": submission.submission_id,
            "sku": product_data.sku,
            "product_name": product_data.product_name,
            "supplier_id": product_data.supplier_id,
            "category": product_data.category,
            "material": product_data.material,
            "weight_g": product_data.weight_g,
            "height_cm": product_data.height_cm,
            "width_cm": product_data.width_cm,
            "length_cm": product_data.length_cm,

            # Oversætter domænets Enum til en tekstværdi
            "status": submission.status.value,

            # Gemmer valideringens tilstand
            "validation_completed": submission.validation_completed,

            # Gemmer resultatet fra ML-modellen
            "anomaly_score": submission.anomaly_score,

            # Konverterer tidsstempler til UTC og fjerner
            # tidszoneinformation inden lagring i MySQL DATETIME
            "created_at": submission.created_at.astimezone(
                timezone.utc
            ).replace(tzinfo=None),

            "updated_at": submission.updated_at.astimezone(
                timezone.utc
            ).replace(tzinfo=None)
        }

    # Gemmer en ny produktindsendelse eller opdaterer
    # en eksisterende produktindsendelse i MySQL.
    def save(self, submission: ProductSubmission) -> None:

        # Oversætter domæneobjektet til databaseformat
        row = self._map_domain_to_row(submission)

        # Henter en kopi af ventende events uden at tømme originalen.
        # Ved fejl kan samme hændelser derfor gemmes igen.
        pending_events = deepcopy(submission).pull_events()

        # Etablerer en forbindelse til databasen
        connection = get_database_connection()

        # Forbereder cursor til afvikling af SQL-kommandoer
        cursor = None

        try:
            cursor = connection.cursor()

            # Anvender UPSERT til enten at oprette eller
            # opdatere en produktindsendelse.
            #
            # Hvis submission_id allerede eksisterer,
            # opdateres den eksisterende række.
            query = """
                INSERT INTO product_submissions (
                    submission_id,
                    sku,
                    product_name,
                    supplier_id,
                    category,
                    material,
                    weight_g,
                    height_cm,
                    width_cm,
                    length_cm,
                    status,
                    validation_completed,
                    anomaly_score,
                    created_at,
                    updated_at
                )
                VALUES (
                    %(submission_id)s,
                    %(sku)s,
                    %(product_name)s,
                    %(supplier_id)s,
                    %(category)s,
                    %(material)s,
                    %(weight_g)s,
                    %(height_cm)s,
                    %(width_cm)s,
                    %(length_cm)s,
                    %(status)s,
                    %(validation_completed)s,
                    %(anomaly_score)s,
                    %(created_at)s,
                    %(updated_at)s
                ) AS incoming
                ON DUPLICATE KEY UPDATE
                    sku = incoming.sku,
                    product_name = incoming.product_name,
                    supplier_id = incoming.supplier_id,
                    category = incoming.category,
                    material = incoming.material,
                    weight_g = incoming.weight_g,
                    height_cm = incoming.height_cm,
                    width_cm = incoming.width_cm,
                    length_cm = incoming.length_cm,
                    status = incoming.status,
                    validation_completed =
                        incoming.validation_completed,
                    anomaly_score = incoming.anomaly_score,
                    updated_at = incoming.updated_at
            """

            # Anvender parameteriseret SQL til at adskille
            # SQL-kommandoen fra de indsendte produktdata
            cursor.execute(query, row)

            # Erstatter tidligere valideringsfejl med den aktuelle liste.
            # Kun fejl for denne produktindsendelse berøres.
            cursor.execute(
                """
                DELETE FROM validation_errors
                WHERE submission_id = %s
                """,
                (submission.submission_id,)
            )

            # Gemmer fejlene i deres oprindelige rækkefølge.
            validation_rows = [
                (submission.submission_id, message, index)
                for index, message in enumerate(
                    submission.validation_errors
                )
            ]

            if validation_rows:
                cursor.executemany(
                    """
                    INSERT INTO validation_errors (
                        submission_id, error_message, error_order
                    ) VALUES (%s, %s, %s)
                    """,
                    validation_rows
                )

            # Gemmer nye domænehændelser. Event-ID er primærnøgle,
            # så et gentaget event-ID ikke skaber en ekstra række.
            for event in pending_events:
                cursor.execute(
                    """
                    INSERT INTO domain_events (
                        event_id, submission_id, event_type, occurred_at
                    ) VALUES (%s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        event_id = domain_events.event_id
                    """,
                    (
                        str(event.event_id),
                        str(event.submission_id),
                        event.event_type,
                        event.occurred_at.astimezone(
                            timezone.utc
                        ).replace(tzinfo=None)
                    )
                )

            # Bekræfter alle tre tabellers ændringer atomisk.
            connection.commit()

            # Først efter vellykket commit fjernes de gemte events
            # fra aggregatets interne liste. De ligger nu i MySQL.
            submission.pull_events()

        except Exception:

            # Ruller ændringer tilbage, hvis lagringen fejler
            connection.rollback()

            # Sender fejlen videre til den kaldende komponent
            raise

        finally:

            # Frigiver databaseressourcer, uanset om
            # operationen lykkes eller fejler
            if cursor is not None:
                cursor.close()

            connection.close()

    # Henter en eksisterende produktindsendelse fra MySQL
    # og rekonstruerer den som et Aggregate Root.
    def get_by_id(
        self,
        submission_id: str
    ) -> ProductSubmission | None:

        # Etablerer en forbindelse til databasen
        connection = get_database_connection()

        cursor = None

        try:

            # Anvender en dictionary cursor, så kolonner
            # kan tilgås gennem deres navne
            cursor = connection.cursor(dictionary=True)

            # Henter produktindsendelsen gennem dens unikke ID
            cursor.execute(
                """
                SELECT *
                FROM product_submissions
                WHERE submission_id = %s
                """,
                (submission_id,)
            )

            # Angiver den forventede returtype fra dictionary cursor
            row = cast(dict[str, Any] | None, cursor.fetchone())

            # Returnerer None, hvis indsendelsen ikke findes
            if row is None:
                return None

            # Henter tilhørende regelbaserede valideringsfejl
            # i deres oprindelige rækkefølge
            cursor.execute(
                """
                SELECT error_message
                FROM validation_errors
                WHERE submission_id = %s
                ORDER BY error_order
                """,
                (submission_id,)
            )

            # Angiver returtypen for de hentede valideringsfejl
            error_rows = cast(
                list[dict[str, str]],
                cursor.fetchall()
            )

            # Oversætter SQL-resultatet til en liste af fejl
            validation_errors = [
                error["error_message"]
                for error in error_rows
            ]

            # Rekonstruerer produktindsendelsen uden
            # at registrere nye domænehændelser
            return self._map_row_to_domain(
                row,
                validation_errors
            )

        finally:

            # Frigiver databaseressourcer efter operationen
            if cursor is not None:
                cursor.close()

            connection.close()

    # Henter alle registrerede produktindsendelser
    # og rekonstruerer dem som domæneobjekter.
    def get_all(self) -> list[ProductSubmission]:

        # Etablerer en forbindelse til databasen
        connection = get_database_connection()

        cursor = None

        try:

            # Anvender en dictionary cursor
            cursor = connection.cursor(dictionary=True)

            # Henter alle produktindsendelser.
            # De nyeste indsendelser vises først.
            cursor.execute(
                """
                SELECT *
                FROM product_submissions
                ORDER BY created_at DESC, submission_id
                """
            )

            # Angiver returtypen for produktindsendelserne
            rows = cast(list[dict[str, Any]], cursor.fetchall())

            # Henter alle registrerede valideringsfejl
            cursor.execute(
                """
                SELECT submission_id, error_message
                FROM validation_errors
                ORDER BY submission_id, error_order
                """
            )

            # Angiver returtypen for valideringsfejlene
            error_rows = cast(list[dict[str, str]], cursor.fetchall())

            # Grupperer valideringsfejl efter Submission ID,
            # så hver fejl tilknyttes den korrekte indsendelse
            errors_by_submission: dict[str, list[str]] = {}

            for error in error_rows:

                submission_id = error["submission_id"]

                errors_by_submission.setdefault(
                    submission_id,
                    []
                ).append(error["error_message"])

            # Rekonstruerer alle produktindsendelser
            submissions = []

            for row in rows:

                # Finder de tilhørende valideringsfejl
                validation_errors = errors_by_submission.get(
                    row["submission_id"],
                    []
                )

                # Oversætter databaserækken til et domæneobjekt
                submission = self._map_row_to_domain(
                    row,
                    validation_errors
                )

                submissions.append(submission)

            # Returnerer alle rekonstruerede Aggregate Roots
            return submissions

        finally:

            # Frigiver databaseressourcer efter operationen
            if cursor is not None:
                cursor.close()

            connection.close()
