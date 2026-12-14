# Importerer domænekomponenter
from domain.product_data import ProductData
from domain.submission_status import SubmissionStatus

# Importerer eksisterende Application Services
from application.submit_product_data import SubmitProductData
from application.validate_product_data import ValidateProductData
from application.assess_product_anomaly import AssessProductAnomaly

# Importerer konkrete Infrastructure Adapters
from infrastructure.database.mysql_submission_repository import (
    MySQLSubmissionRepository
)
from infrastructure.ml.isolation_forest_adapter import (
    IsolationForestAdapter
)


# Tester integrationen mellem Application Services,
# MySQL Repository og den trænede Machine Learning-model
def test_mysql_integration() -> None:

    # Initialiserer vores konkrete Outbound Adapters
    repository = MySQLSubmissionRepository()
    anomaly_service = IsolationForestAdapter()

    # Anvender Dependency Injection til at tilknytte
    # de eksisterende Application Services
    submit_service = SubmitProductData(repository)
    validate_service = ValidateProductData(repository)
    assess_service = AssessProductAnomaly(
        repository,
        anomaly_service
    )

    # Opretter komplette og statistisk normale produktdata
    product_data = ProductData(
        sku="FT-9001",
        product_name="MySQL Integration Mug",
        supplier_id="SUP-001",
        category="Kitchen",
        material="Ceramic",
        weight_g=350,
        height_cm=10,
        width_cm=8,
        length_cm=8
    )

    # Trin 1: Modtager og gemmer produktindsendelsen
    submission = submit_service.execute(product_data)
    submission_id = submission.submission_id

    assert submission.status == SubmissionStatus.RECEIVED

    print("Produktindsendelse modtaget og gemt")

    # Trin 2: Gennemfører regelbaseret validering
    validated = validate_service.execute(submission_id)

    assert validated.status == SubmissionStatus.VALIDATING
    assert validated.validation_errors == []
    assert validated.validation_completed is True

    print("Regelbaseret validering bestået")

    # Trin 3: Gennemfører faktisk ML-baseret anomalivurdering
    assessed = assess_service.execute(submission_id)

    assert assessed.status == SubmissionStatus.APPROVED
    assert assessed.anomaly_score is not None
    assert assessed.anomaly_score < 0

    print("ML-baseret anomalivurdering bestået")

    # Trin 4: Henter det endelige resultat gennem
    # en ny Repository-instans
    new_repository = MySQLSubmissionRepository()
    restored = new_repository.get_by_id(submission_id)

    # Kontrollerer, at den endelige tilstand er gemt
    assert restored is not None
    assert restored.submission_id == submission_id
    assert restored.status == SubmissionStatus.APPROVED
    assert restored.product_data == product_data
    assert restored.validation_errors == []
    assert restored.anomaly_score == assessed.anomaly_score
    assert restored.validation_completed is True
    assert restored.pull_events() == []

    print("Permanent lagring verificeret")
    print("Submission ID:", restored.submission_id)
    print("Status:", restored.status.value)
    print("Anomaly score:", restored.anomaly_score)

    print("MYSQL INTEGRATIONSTEST BESTÅET")


# Afvikler integrationstesten som Python-modul
if __name__ == "__main__":
    test_mysql_integration()