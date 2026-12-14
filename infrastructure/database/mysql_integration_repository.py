# Konkret MySQL Repository til udgående systemintegration

from datetime import datetime, timezone
from typing import Any, cast

from domain.integration_repository import (
    IntegrationRepository,
    ProductIntegration
)

from domain.integration_status import IntegrationStatus

from domain.product_integration_service import (
    IntegrationDestination
)

from infrastructure.database.connection import (
    get_database_connection
)


class MySQLIntegrationRepository(IntegrationRepository):

    def initialize(self, submission_id: str) -> None:

        # Opretter begge integrationsregistreringer
        # uden at overskrive eksisterende status.
        connection = get_database_connection()

        try:
            cursor = connection.cursor()

            try:
                for destination in IntegrationDestination:

                    cursor.execute(
                        """
                        INSERT INTO product_integrations (
                            submission_id,
                            destination,
                            status,
                            attempt_count,
                            created_at,
                            updated_at
                        )
                        VALUES (
                            %s,
                            %s,
                            'pending',
                            0,
                            UTC_TIMESTAMP(6),
                            UTC_TIMESTAMP(6)
                        )
                        ON DUPLICATE KEY UPDATE
                            submission_id =
                                product_integrations.submission_id
                        """,
                        (
                            submission_id,
                            destination.value
                        )
                    )

                connection.commit()

            except Exception:
                connection.rollback()
                raise

            finally:
                cursor.close()

        finally:
            connection.close()

    def get_by_submission(
        self,
        submission_id: str
    ) -> list[ProductIntegration]:

        # Henter begge destinationers integrationsstatus.
        connection = get_database_connection()

        try:
            cursor = connection.cursor(dictionary=True)

            try:
                cursor.execute(
                    """
                    SELECT
                        submission_id,
                        destination,
                        status,
                        attempt_count,
                        last_error,
                        created_at,
                        updated_at,
                        completed_at
                    FROM product_integrations
                    WHERE submission_id = %s
                    ORDER BY destination
                    """,
                    (submission_id,)
                )

                rows = cast(
                    list[dict[str, Any]],
                    cursor.fetchall()
                )

                return [
                    self._map_row(row)
                    for row in rows
                ]

            finally:
                cursor.close()

        finally:
            connection.close()

    def mark_succeeded(
        self,
        submission_id: str,
        destination: IntegrationDestination
    ) -> None:

        # Registrerer succes og et gennemført forsøg.
        # Afsluttede integrationer ændres ikke.
        self._execute_update(
            """
            UPDATE product_integrations
            SET status = 'succeeded',
                attempt_count = attempt_count + 1,
                last_error = NULL,
                updated_at = UTC_TIMESTAMP(6),
                completed_at = UTC_TIMESTAMP(6)
            WHERE submission_id = %s
              AND destination = %s
              AND status IN ('pending', 'failed')
            """,
            (
                submission_id,
                destination.value
            )
        )

    def mark_failed(
        self,
        submission_id: str,
        destination: IntegrationDestination,
        error_message: str,
        max_attempts: int = 3
    ) -> None:

        if max_attempts < 1:
            raise ValueError(
                "Max attempts skal være positiv."
            )

        # Beregner status før tælleren opdateres.
        # MySQL evaluerer SET fra venstre mod højre.
        self._execute_update(
            """
            UPDATE product_integrations
            SET status = CASE
                    WHEN attempt_count + 1 >= %s
                        THEN 'dead_letter'
                    ELSE 'failed'
                END,
                last_error = %s,
                updated_at = UTC_TIMESTAMP(6),
                completed_at = NULL,
                attempt_count = attempt_count + 1
            WHERE submission_id = %s
              AND destination = %s
              AND status IN ('pending', 'failed')
            """,
            (
                max_attempts,
                error_message[:1000],
                submission_id,
                destination.value
            )
        )

    @staticmethod
    def _map_row(
        row: dict[str, Any]
    ) -> ProductIntegration:

        # MySQL gemmer UTC-tid uden tidszoneinformation.
        created_at = cast(datetime, row["created_at"])
        updated_at = cast(datetime, row["updated_at"])
        completed_at = cast(
            datetime | None,
            row["completed_at"]
        )

        return ProductIntegration(
            submission_id=row["submission_id"],
            destination=IntegrationDestination(
                row["destination"]
            ),
            status=IntegrationStatus(row["status"]),
            attempt_count=int(row["attempt_count"]),
            last_error=row["last_error"],
            created_at=created_at.replace(
                tzinfo=timezone.utc
            ),
            updated_at=updated_at.replace(
                tzinfo=timezone.utc
            ),
            completed_at=(
                completed_at.replace(
                    tzinfo=timezone.utc
                )
                if completed_at is not None
                else None
            )
        )

    # Gennemfører parameteriserede SQL-opdateringer
    # med commit og rollback.
    def _execute_update(
        self,
        sql: str,
        params: tuple[Any, ...]
    ) -> None:

        connection = get_database_connection()

        try:
            cursor = connection.cursor()

            try:
                cursor.execute(sql, params)
                connection.commit()

            except Exception:
                connection.rollback()
                raise

            finally:
                cursor.close()

        finally:
            connection.close()
