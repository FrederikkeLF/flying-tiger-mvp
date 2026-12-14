import pytest

from domain.product_data import ProductData
from domain.product_submission import ProductSubmission
from domain.submission_status import SubmissionStatus


def test_indsendelse_med_valideringsfejl_kan_ikke_godkendes():
    # Arrange: et produkt uden SKU sendes gennem valideringen
    produkt = ProductData(
        sku=None,
        product_name="Kop",
        supplier_id="SUP-01",
        category="Køkken",
        material="Keramik",
        weight_g=250,
        height_cm=10,
        width_cm=8,
        length_cm=8,
    )
    indsendelse = ProductSubmission(produkt)
    indsendelse.start_validation()
    indsendelse.validate()

    # Tjek at vi er det rigtige sted i processen
    assert indsendelse.status == SubmissionStatus.PENDING_REVIEW

    # Act + Assert: manuel godkendelse skal afvises
    with pytest.raises(ValueError):
        indsendelse.approve_manually()

    # Status må ikke have ændret sig
    assert indsendelse.status == SubmissionStatus.PENDING_REVIEW


def test_anomali_kan_godkendes_manuelt():
    # Arrange: et gyldigt produkt, som ML-modellen markerer som anomali
    produkt = ProductData(
        sku="FT-1001",
        product_name="Kop",
        supplier_id="SUP-01",
        category="Køkken",
        material="Keramik",
        weight_g=250,
        height_cm=10,
        width_cm=8,
        length_cm=8,
    )
    indsendelse = ProductSubmission(produkt)
    indsendelse.start_validation()
    indsendelse.validate()
    indsendelse.assess_anomaly(anomaly_score=0.9, is_anomaly=True)

    # Tjek at anomalien sender den til manuel gennemgang
    assert indsendelse.status == SubmissionStatus.PENDING_REVIEW

    # Act: produktkoordinatoren godkender manuelt
    indsendelse.approve_manually()

    # Assert: indsendelsen er nu godkendt
    assert indsendelse.status == SubmissionStatus.APPROVED


def test_ny_indsendelse_kan_ikke_publiceres_direkte():
    # Arrange: en helt ny indsendelse
    produkt = ProductData(
        sku="FT-1001",
        product_name="Kop",
        supplier_id="SUP-01",
        category="Køkken",
        material="Keramik",
        weight_g=250,
        height_cm=10,
        width_cm=8,
        length_cm=8,
    )
    indsendelse = ProductSubmission(produkt)

    # BR04: en ny indsendelse starter med status RECEIVED
    assert indsendelse.status == SubmissionStatus.RECEIVED

    # Act + Assert: publicering uden godkendelse skal afvises
    with pytest.raises(ValueError):
        indsendelse.publish()

    # Status må ikke have ændret sig
    assert indsendelse.status == SubmissionStatus.RECEIVED


def test_domain_events_registreres_ved_valideringsfejl():
    # Arrange: et produkt uden SKU
    produkt = ProductData(
        sku=None,
        product_name="Kop",
        supplier_id="SUP-01",
        category="Køkken",
        material="Keramik",
        weight_g=250,
        height_cm=10,
        width_cm=8,
        length_cm=8,
    )
    indsendelse = ProductSubmission(produkt)

    # Act: send det gennem valideringen og hent hændelserne
    indsendelse.start_validation()
    indsendelse.validate()
    events = indsendelse.pull_events()

    # Assert: de rigtige hændelser i den rigtige rækkefølge
    event_navne = [e.event_type for e in events]
    assert event_navne == [
        "ProductDataReceived",
        "ProductDataValidated",
        "ValidationFailed",
        "ManualReviewRequested",
    ]

    # Alle hændelser hører til denne indsendelse
    for e in events:
        assert e.submission_id == indsendelse.submission_id

    # pull_events() tømmer listen, så intet behandles to gange
    assert indsendelse.pull_events() == []
