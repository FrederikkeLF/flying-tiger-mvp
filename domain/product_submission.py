# Importerer funktionalitet til unikke ID'er og tidsregistrering
from uuid import uuid4
from datetime import datetime, timezone

# Importerer vores eksisterende domænekomponenter
from domain.product_data import ProductData
from domain.submission_status import SubmissionStatus

# Importerer domæneservicen til validering af produktdata
from domain.validation_service import ValidationService

# ProductSubmission fungerer som Aggregate Root i vores
# Bounded Context: Product Data Quality.
#
# Aggregatet repræsenterer en produktindsendelse og skal
# kontrollere dens livscyklus og håndhæve forretningsregler.
#
# Domænemodellen er uafhængig af API, database og eksterne
# systemer i overensstemmelse med Hexagonal Architecture.
class ProductSubmission:

    def __init__(self, product_data: ProductData):

        # Genererer en unik identitet for hver indsendelse
        self.submission_id = str(uuid4())

        # Tilknytter produktdata som et Value Object
        self._product_data = product_data

        # Alle nye indsendelser starter med status RECEIVED
        self._status = SubmissionStatus.RECEIVED

        # Registrerer tidspunktet for oprettelse i UTC
        self.created_at = datetime.now(timezone.utc)
        self.updated_at = self.created_at

        # Forbereder registrering af valideringsfejl
        self._validation_errors: list[str] = []

        # ML-resultatet er endnu ikke beregnet ved oprettelse
        self._anomaly_score: float | None = None
                # Registrerer, om den regelbaserede validering er gennemført
        # og forhindrer godkendelse af ukontrollerede produktdata
        self._validation_completed = False

    # Gør status tilgængelig uden at tillade direkte
    # tildeling gennem den offentlige property.
    # Statusændringer skal senere ske via domænemetoder.
    @property
    def status(self) -> SubmissionStatus:
        return self._status

        # Påbegynder valideringen af en produktindsendelse.
    # Kun indsendelser med status RECEIVED må valideres.
    def start_validation(self) -> None:

        # Håndhæver forretningsreglen for statusskift
        if self._status != SubmissionStatus.RECEIVED:
            raise ValueError(
                "Kun modtagne indsendelser kan påbegynde validering."
            )

        # Opdaterer indsendelsens status
        self._status = SubmissionStatus.VALIDATING

        # Registrerer tidspunktet for statusændringen
        self.updated_at = datetime.now(timezone.utc)

            # Kontrollerer produktdata mod domænets forretningsregler.
    # Valideringen må kun udføres, når indsendelsen
    # befinder sig i status VALIDATING.
    def validate(self) -> None:

        # Sikrer, at valideringen sker i korrekt procesrækkefølge
        if self._status != SubmissionStatus.VALIDATING:
            raise ValueError(
                "Indsendelsen skal være under validering."
            )

        # Anvender vores Domain Service til at kontrollere
        # produktdata og gemmer de identificerede fejl
        self._validation_errors = ValidationService.validate(
            self._product_data
        )        # Registrerer, at den regelbaserede kontrol er gennemført
        self._validation_completed = True

        # Indsendelser med valideringsfejl sendes
        # til manuel gennemgang
        if self._validation_errors:
            self._status = SubmissionStatus.PENDING_REVIEW

        # Fejlfrie indsendelser forbliver i VALIDATING,
        # indtil den kommende ML-vurdering er gennemført

        # Registrerer tidspunktet for behandlingen
        self.updated_at = datetime.now(timezone.utc)

            # Afviser en produktindsendelse efter manuel gennemgang.
    # Kun indsendelser, der afventer manuel gennemgang,
    # kan afvises af en produktkoordinator.
    def reject(self) -> None:

        # Kontrollerer, om afvisningen er tilladt
        if self._status != SubmissionStatus.PENDING_REVIEW:
            raise ValueError(
                "Kun indsendelser til manuel gennemgang kan afvises."
            )

        # Ændrer indsendelsens status til afvist
        self._status = SubmissionStatus.REJECTED

        # Registrerer tidspunktet for afvisningen
        self.updated_at = datetime.now(timezone.utc)

            # Behandler resultatet fra den kommende ML-model.
    # Aggregatet afgør, om indsendelsen kan godkendes
    # automatisk eller kræver manuel gennemgang.
    def assess_anomaly(
        self,
        anomaly_score: float,
        is_anomaly: bool
    ) -> None:

        # Kontrollerer, at indsendelsen er under behandling
        if self._status != SubmissionStatus.VALIDATING:
            raise ValueError(
                "Indsendelsen skal være under validering."
            )

        # Sikrer, at den regelbaserede validering er gennemført
        # uden fejl, inden anomalivurderingen behandles
        if not self._validation_completed or self._validation_errors:
            raise ValueError(
                "Produktdata skal være valideret uden fejl."
            )

        # Gemmer resultatet fra anomalivurderingen
        self._anomaly_score = anomaly_score

        # Anomalier kræver manuel gennemgang
        if is_anomaly:
            self._status = SubmissionStatus.PENDING_REVIEW

        # Fejlfrie data uden identificerede anomalier
        # godkendes automatisk
        else:
            self._status = SubmissionStatus.APPROVED

        # Registrerer tidspunktet for behandlingen
        self.updated_at = datetime.now(timezone.utc)

            # Godkender en produktindsendelse efter manuel gennemgang.
    # Medarbejderen kan acceptere anomalier, men må ikke
    # tilsidesætte obligatoriske valideringsregler.
    def approve_manually(self) -> None:

        # Kontrollerer, at indsendelsen afventer manuel gennemgang
        if self._status != SubmissionStatus.PENDING_REVIEW:
            raise ValueError(
                "Indsendelsen skal afvente manuel gennemgang."
            )

        # Håndhæver reglen om, at produktdata skal være
        # valideret uden obligatoriske valideringsfejl
        if not self._validation_completed or self._validation_errors:
            raise ValueError(
                "Indsendelser med valideringsfejl må ikke godkendes."
            )

        # Sikrer, at anomalivurderingen er gennemført
        if self._anomaly_score is None:
            raise ValueError(
                "Anomalivurderingen skal være gennemført."
            )

        # Godkender produktindsendelsen
        self._status = SubmissionStatus.APPROVED

        # Registrerer tidspunktet for godkendelsen
        self.updated_at = datetime.now(timezone.utc)

            # Publicerer godkendte produktdata til videre behandling.
    # Kun indsendelser med status APPROVED må publiceres.
    def publish(self) -> None:

        # Håndhæver domænets invariant om, at produktdata
        # skal være godkendt inden publicering
        if self._status != SubmissionStatus.APPROVED:
            raise ValueError(
                "Kun godkendte produktdata må publiceres."
            )

        # Ændrer indsendelsens status til publiceret
        self._status = SubmissionStatus.PUBLISHED

        # Registrerer tidspunktet for publiceringen
        self.updated_at = datetime.now(timezone.utc)

            # Giver læseadgang til produktdata uden at tillade
    # direkte udskiftning af det tilknyttede Value Object.
    @property
    def product_data(self) -> ProductData:
        return self._product_data

    # Returnerer en kopi af valideringsfejlene, så andre
    # komponenter ikke kan ændre aggregatets interne liste.
    @property
    def validation_errors(self) -> list[str]:
        return self._validation_errors.copy()

    # Giver læseadgang til resultatet af anomalivurderingen.
    # Resultatet skal registreres gennem assess_anomaly().
    @property
    def anomaly_score(self) -> float | None:
        return self._anomaly_score