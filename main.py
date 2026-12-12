# Importerer FastAPI-frameworket til udvikling af vores API
from fastapi import FastAPI, HTTPException, Depends

# Importerer API-modeller til modtagelse og returnering af data
from api.schemas import ProductDataRequest, SubmissionResponse

# Importerer Application Service til produktindsendelse
from application.submit_product_data import SubmitProductData

# Importerer vores midlertidige repository
from infrastructure.database.mysql_submission_repository import MySQLSubmissionRepository

# Importerer API-modeller for de simulerede eksterne systemer
from api.external_schemas import AXProductRequest, ProductToolRequest

# Importerer oversættelsesmekanismer fra vores Anti-Corruption Layer
from infrastructure.acl.ax_translator import AXTranslator
from infrastructure.acl.product_tool_translator import ProductToolTranslator

# Importerer Application Service til regelbaseret domænevalidering
from application.validate_product_data import ValidateProductData

# Importerer Application Service til anomalivurdering
from application.assess_product_anomaly import AssessProductAnomaly

# Importerer den konkrete ML-adapter
from infrastructure.ml.isolation_forest_adapter import IsolationForestAdapter

# Importerer Application Services til manuel behandling
# og publicering af produktindsendelser
from application.approve_product_submission import ApproveProductSubmission
from application.reject_product_submission import RejectProductSubmission
from application.publish_product_data import PublishProductData

from domain.submission_status import SubmissionStatus

from api.security import require_employee

# Initialiserer API-applikationen med navn, beskrivelse og versionsnummer
app = FastAPI(
    title="Flying Tiger - Product Data Quality",
    description="MVP for automated product data validation and integration",
    version="0.1.0"
)

# Initialiserer vores midlertidige repository.
# Repositoryet deles mellem API'ets endpoints,
# så produktindsendelser kan gemmes og hentes igen.
repository = MySQLSubmissionRepository()

# Initialiserer ML-adapteren med den trænede Isolation Forest-model
anomaly_detection_service = IsolationForestAdapter()

# Tilknytter Repository og ML-adapter gennem Dependency Injection
assess_product_anomaly_service = AssessProductAnomaly(
    repository,
    anomaly_detection_service
)

# Tilknytter repository til vores Application Service
# gennem Dependency Injection.
submit_product_data = SubmitProductData(repository)

# Tilknytter repository til vores nye Application Services
# gennem Dependency Injection
approve_product_submission = ApproveProductSubmission(repository)
reject_product_submission = RejectProductSubmission(repository)
publish_product_data = PublishProductData(repository)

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

# Henter produktindsendelser med valgfri statusfiltrering.
# Understøtter blandt andet en kø til manuel gennemgang.
@app.get(
    "/submissions",
    response_model=list[SubmissionResponse],
    dependencies=[Depends(require_employee)]
)
def get_submissions(
    status: SubmissionStatus | None = None
) -> list[SubmissionResponse]:

    # Henter produktindsendelser gennem repositoryet
    submissions = repository.get_all()

    # Filtrerer efter status, hvis en status er angivet
    if status is not None:
        submissions = [
            submission
            for submission in submissions
            if submission.status == status
        ]

    # Konverterer alle domæneobjekter til API Response Models
    return [
        SubmissionResponse.from_domain(submission)
        for submission in submissions
    ]

# Endpoint til hentning af en specifik produktindsendelse
# ud fra dens unikke Submission ID.
@app.get(
      "/submissions/{submission_id}",

    response_model=SubmissionResponse,

    dependencies=[Depends(require_employee)]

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

# Endpoint til modtagelse af produktdata fra simuleret AX.
# Data oversættes gennem vores Anti-Corruption Layer,
# inden de behandles af vores eksisterende Application Service.
@app.post(
    "/submissions/ax",
    response_model=SubmissionResponse,
    status_code=201
)
def create_ax_submission(
    request: AXProductRequest
) -> SubmissionResponse:

    # Konverterer API-modellen til en dictionary
    ax_data = request.model_dump()

    # Oversætter AX-data til domænets Value Object
    product_data = AXTranslator.translate(ax_data)

    # Opretter og gemmer produktindsendelsen
    submission = SubmitProductData(repository).execute(product_data)

    # Returnerer indsendelsen i vores fælles API-format
    return SubmissionResponse.from_domain(submission)

# Endpoint til modtagelse af produktdata fra simuleret Product Tool.
# Anvender samme Application Service som øvrige produktindsendelser.
@app.post(
    "/submissions/product-tool",
    response_model=SubmissionResponse,
    status_code=201
)
def create_product_tool_submission(
    request: ProductToolRequest
) -> SubmissionResponse:

    # Konverterer API-modellen til en dictionary
    product_tool_data = request.model_dump()

    # Oversætter Product Tool-data til domænets Value Object
    product_data = ProductToolTranslator.translate(
        product_tool_data
    )

    # Opretter og gemmer produktindsendelsen
    submission = SubmitProductData(repository).execute(product_data)

    # Returnerer indsendelsen i vores fælles API-format
    return SubmissionResponse.from_domain(submission)

# Endpoint til regelbaseret kvalitetssikring af produktdata.
#
# API-laget modtager indsendelsens ID og aktiverer
# Application Service, mens forretningsreglerne
# fortsat håndhæves i domænelaget.
@app.post(
    "/submissions/{submission_id}/validate",
    response_model=SubmissionResponse,
    status_code=200,
    dependencies=[Depends(require_employee)],
    responses={
        404: {"description": "Produktindsendelsen findes ikke"},
        409: {"description": "Ugyldig status for validering"}
    }
)
def validate_submission(
    submission_id: str
) -> SubmissionResponse:

    try:
        # Gennemfører use case for domænevalidering
        submission = ValidateProductData(repository).execute(
            submission_id
        )

    except LookupError as error:
        # Returnerer HTTP 404, hvis indsendelsen ikke findes
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except ValueError as error:
        # Returnerer HTTP 409, hvis indsendelsens aktuelle
        # status ikke tillader validering
        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error

    # Returnerer den opdaterede produktindsendelse
    return SubmissionResponse.from_domain(submission)

# Endpoint til ML-baseret anomalivurdering.
# Kun regelbaseret validerede produktindsendelser
# må gennemgå anomalivurderingen.
@app.post(
    "/submissions/{submission_id}/assess-anomaly",
    response_model=SubmissionResponse,
    dependencies=[Depends(require_employee)]
)
def assess_submission_anomaly(
    submission_id: str
) -> SubmissionResponse:

    try:

        # Aktiverer vores Application Service
        submission = assess_product_anomaly_service.execute(
            submission_id
        )

        # Konverterer domæneobjektet til API'ets response-model
        return SubmissionResponse.from_domain(submission)

    # Håndterer ukendte produktindsendelser
    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    # Håndterer ugyldige statusskift og forretningsregler
    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

    # Endpoint til manuel godkendelse af produktindsendelser.
# Forretningsreglerne håndhæves i Aggregate Root.
@app.post(
    "/submissions/{submission_id}/approve",
    response_model=SubmissionResponse,
    status_code=200,
    dependencies=[Depends(require_employee)],
    responses={
        404: {"description": "Produktindsendelsen findes ikke"},
        409: {"description": "Manuel godkendelse er ikke tilladt"}
    }
)
def approve_submission(
    submission_id: str
) -> SubmissionResponse:

    try:
        # Gennemfører manuel godkendelse
        submission = approve_product_submission.execute(
            submission_id
        )

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error

    return SubmissionResponse.from_domain(submission)


# Endpoint til manuel afvisning af produktindsendelser.
@app.post(
    "/submissions/{submission_id}/reject",
    response_model=SubmissionResponse,
    status_code=200,
    dependencies=[Depends(require_employee)],
    responses={
        404: {"description": "Produktindsendelsen findes ikke"},
        409: {"description": "Afvisning er ikke tilladt"}
    }
)
def reject_submission(
    submission_id: str
) -> SubmissionResponse:

    try:
        # Gennemfører manuel afvisning
        submission = reject_product_submission.execute(
            submission_id
        )

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error

    return SubmissionResponse.from_domain(submission)


# Endpoint til intern publicering af godkendte produktdata.
@app.post(
    "/submissions/{submission_id}/publish",
    response_model=SubmissionResponse,
    status_code=200,
    dependencies=[Depends(require_employee)],
    responses={
        404: {"description": "Produktindsendelsen findes ikke"},
        409: {"description": "Publicering er ikke tilladt"}
    }
)
def publish_submission(
    submission_id: str
) -> SubmissionResponse:

    try:
        # Frigiver godkendte produktdata til videre behandling
        submission = publish_product_data.execute(
            submission_id
        )

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error

    return SubmissionResponse.from_domain(submission)