# Importerer funktionalitet til unikke ID'er og tidsregistrering
from uuid import uuid4
from datetime import datetime, timezone

# Importerer vores eksisterende domænekomponenter
from domain.product_data import ProductData
from domain.submission_status import SubmissionStatus

# Importerer domæneservicen til validering af produktdata
from domain.validation_service import ValidationService

# Importerer DomainEvent til registrering af domænehændelser
from domain.domain_events import DomainEvent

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

                # Indeholder domænehændelser, som aggregatet har registreret,
        # men som endnu ikke er videreformidlet til andre komponenter
        self._events: list[DomainEvent] = []

        # Registrerer, at en ny produktindsendelse er modtaget
        self._record_event("ProductDataReceived")

            # Rekonstruerer en eksisterende produktindsendelse
    # uden at generere nyt ID eller nye domænehændelser.
    @classmethod
    def reconstitute(
        cls,
        submission_id: str,
        product_data: ProductData,
        status: SubmissionStatus,
        validation_completed: bool,
        validation_errors: list[str],
        anomaly_score: float | None,
        created_at: datetime,
        updated_at: datetime
    ) -> "ProductSubmission":

        # Opretter en instans uden at aktivere __init__(),
        # da produktindsendelsen allerede eksisterer
        submission = cls.__new__(cls)

        # Genskaber aggregatets eksisterende identitet
        submission.submission_id = submission_id

        # Genskaber det tilhørende Value Object
        submission._product_data = product_data

        # Genskaber aggregatets forretningsmæssige tilstand
        submission._status = status
        submission._validation_completed = validation_completed

        # Kopierer valideringsfejl for at bevare encapsulation
        submission._validation_errors = validation_errors.copy()

        # Genskaber resultatet fra anomalivurderingen
        submission._anomaly_score = anomaly_score

        # Bevarer de oprindelige tidsstempler
        submission.created_at = created_at
        submission.updated_at = updated_at

        # Initialiserer en tom event-liste.
        # Rekonstruktion er ikke en ny domænehændelse.
        submission._events = []

        # Returnerer det rekonstruerede Aggregate Root
        return submission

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

            # Kontrollerer produktdata mod domænets forretningsregler
    # og registrerer de relevante domænehændelser.
    def validate(self) -> None:

        # Sikrer, at valideringen sker i korrekt procesrækkefølge
        if self._status != SubmissionStatus.VALIDATING:
            raise ValueError(
                "Indsendelsen skal være under validering."
            )

        # Forhindrer gentagen regelbaseret validering
        if self._validation_completed:
            raise ValueError(
                "Valideringen er allerede gennemført."
            )

        # Anvender vores Domain Service til kvalitetssikring
        self._validation_errors = ValidationService.validate(
            self._product_data
        )

        # Registrerer, at valideringen er gennemført
        self._validation_completed = True

        # Registrerer hændelsen for afsluttet validering
        self._record_event("ProductDataValidated")

        # Indsendelser med valideringsfejl kræver
        # manuel gennemgang
        if self._validation_errors:
            self._status = SubmissionStatus.PENDING_REVIEW

            # Registrerer de relevante domænehændelser
            self._record_event("ValidationFailed")
            self._record_event("ManualReviewRequested")

        # Fejlfrie indsendelser afventer anomalivurdering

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

                # Registrerer, at produktindsendelsen er afvist
        self._record_event("ProductDataRejected")

        # Registrerer tidspunktet for afvisningen
        self.updated_at = datetime.now(timezone.utc)

         # Behandler resultatet fra ML-modellens anomalivurdering.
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

        # Registrerer, at anomalivurderingen er gennemført
        self._record_event("AnomalyAssessmentCompleted")

        # Anomalier kræver manuel gennemgang
        if is_anomaly:
            self._status = SubmissionStatus.PENDING_REVIEW

            # Registrerer anomali og behov for manuel gennemgang
            self._record_event("AnomalyDetected")
            self._record_event("ManualReviewRequested")

        # Fejlfrie data uden identificerede anomalier
        # godkendes automatisk
        else:
            self._status = SubmissionStatus.APPROVED

            # Registrerer den automatiske godkendelse
            self._record_event("ProductDataApproved")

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

                # Registrerer, at produktdata er godkendt manuelt
        self._record_event("ProductDataApproved")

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

                # Registrerer, at godkendte produktdata er publiceret
        self._record_event("ProductDataPublished")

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

        # Giver læseadgang til valideringens tilstand,
    # uden at andre komponenter kan ændre den direkte.
    @property
    def validation_completed(self) -> bool:
        return self._validation_completed

        # Intern metode til registrering af en ny domænehændelse.
    # Aggregatet registrerer selv betydningsfulde hændelser
    # som følge af ændringer i domænets tilstand.
    def _record_event(self, event_type: str) -> None:

        event = DomainEvent(
            submission_id=self.submission_id,
            event_type=event_type
        )

        self._events.append(event)

    # Returnerer de registrerede domænehændelser og
    # tømmer aggregatets interne event-liste.
    # Metoden skal senere anvendes af Application-laget
    # til videre behandling af hændelserne.
    def pull_events(self) -> list[DomainEvent]:

        events = self._events.copy()
        self._events.clear()

        return events