# Importerer Pydantic til definition og kontrol
# af de data, der modtages gennem vores API
from pydantic import BaseModel

# Importerer domænets Value Object
from domain.product_data import ProductData

# Importerer funktionalitet til tidsregistrering
# og konvertering af dataclasses
from datetime import datetime
from dataclasses import asdict

# Importerer domænets Aggregate Root
from domain.product_submission import ProductSubmission


# ProductDataRequest fungerer som en Data Transfer Object (DTO).
#
# Modellen definerer, hvilke produktattributter API'et
# kan modtage fra en ekstern afsender.
#
# Alle felter er valgfrie, så mangelfulde produktdata
# kan modtages og efterfølgende kvalitetssikres
# af domænets ValidationService.
class ProductDataRequest(BaseModel):

    # Grundlæggende produkt- og leverandøroplysninger
    sku: str | None = None
    product_name: str | None = None
    supplier_id: str | None = None
    category: str | None = None
    material: str | None = None

    # Fysiske produktattributter
    weight_g: float | None = None
    height_cm: float | None = None
    width_cm: float | None = None
    length_cm: float | None = None

    # Oversætter API'ets request-model til domænets Value Object.
    # Dermed holdes domænemodellen uafhængig af FastAPI og Pydantic.
    def to_domain(self) -> ProductData:

        return ProductData(**self.model_dump())

    # SubmissionResponse fungerer som en Data Transfer Object (DTO).
#
# Modellen definerer, hvilke oplysninger API'et returnerer
# efter modtagelse eller behandling af en produktindsendelse.
#
# Dermed eksponeres aggregatets interne struktur ikke direkte.
class SubmissionResponse(BaseModel):

    # Indsendelsens identitet og aktuelle status
    submission_id: str
    status: str

    # De modtagne produktdata
    product_data: ProductDataRequest

    # Resultater fra kvalitetssikringen
    validation_errors: list[str]
    anomaly_score: float | None

    # Tidspunkter for oprettelse og seneste opdatering
    created_at: datetime
    updated_at: datetime

    # Konverterer domænets Aggregate Root til en API Response.
    # Anvender aggregatets offentlige attributter og properties.
    @classmethod
    def from_domain(
        cls,
        submission: ProductSubmission
    ) -> "SubmissionResponse":

        return cls(
            submission_id=submission.submission_id,
            status=submission.status.value,
            product_data=ProductDataRequest(
                **asdict(submission.product_data)
            ),
            validation_errors=submission.validation_errors,
            anomaly_score=submission.anomaly_score,
            created_at=submission.created_at,
            updated_at=submission.updated_at
        )