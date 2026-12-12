# Importerer FastAPI-frameworket til udvikling af vores API
from fastapi import FastAPI, HTTPException

# Importerer API-modeller til modtagelse og returnering af data
from api.schemas import ProductDataRequest, SubmissionResponse

# Importerer Application Service til produktindsendelse
from application.submit_product_data import SubmitProductData

# Importerer vores midlertidige repository
from infrastructure.in_memory_submission_repository import InMemorySubmissionRepository

# Initialiserer API-applikationen med navn, beskrivelse og versionsnummer
app = FastAPI(
    title="Flying Tiger - Product Data Quality",
    description="MVP for automated product data validation and integration",
    version="0.1.0"
)

# Initialiserer vores midlertidige repository.
# Repositoryet deles mellem API'ets endpoints,
# så produktindsendelser kan gemmes og hentes igen.
repository = InMemorySubmissionRepository()

# Tilknytter repository til vores Application Service
# gennem Dependency Injection.
submit_product_data = SubmitProductData(repository)

# Root-endpoint, som bekræfter, at API'et er tilgængeligt
@app.get("/")
def root():
    # Returnerer API'ets navn og status i JSON-format
    return {
        "message": "Flying Tiger Product Data Quality API",
        "status": "running"
    }


# Health-endpoint til kontrol af applikationens tilgængelighed
# Kan senere anvendes til overvågning og containerdrift
@app.get("/health")
def health_check():
    return {"status": "healthy"}

# Endpoint til modtagelse af produktdata fra en leverandør.
# HTTP-statuskode 201 angiver, at en ny ressource er oprettet.
@app.post(
    "/submissions",
    response_model=SubmissionResponse,
    status_code=201
)
def create_submission(
    request: ProductDataRequest
) -> SubmissionResponse:

    # Konverterer modtagne API-data til domænets Value Object
    product_data = request.to_domain()

    # Udfører vores use case gennem Application-laget
    submission = submit_product_data.execute(product_data)

    # Konverterer domæneobjektet til API'ets Response Model
    return SubmissionResponse.from_domain(submission)

# Endpoint til hentning af alle registrerede produktindsendelser.
# Kan senere anvendes til at skabe et overblik over
# produktindsendelser og deres behandlingsstatus.
@app.get(
    "/submissions",
    response_model=list[SubmissionResponse]
)
def get_submissions() -> list[SubmissionResponse]:

    # Henter alle produktindsendelser gennem repositoryet
    submissions = repository.get_all()

    # Konverterer alle domæneobjekter til API Response Models
    return [
        SubmissionResponse.from_domain(submission)
        for submission in submissions
    ]

# Endpoint til hentning af en specifik produktindsendelse
# ud fra dens unikke Submission ID.
@app.get(
    "/submissions/{submission_id}",
    response_model=SubmissionResponse
)
def get_submission(
    submission_id: str
) -> SubmissionResponse:

    # Henter produktindsendelsen gennem repositoryet
    submission = repository.get_by_id(submission_id)

    # Returnerer HTTP 404, hvis indsendelsen ikke findes
    if submission is None:
        raise HTTPException(
            status_code=404,
            detail="Produktindsendelsen findes ikke."
        )

    # Konverterer domæneobjektet til API'ets Response Model
    return SubmissionResponse.from_domain(submission)