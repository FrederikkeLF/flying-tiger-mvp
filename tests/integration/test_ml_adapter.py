from dataclasses import replace
from math import isfinite

import pytest

from domain.product_data import ProductData
from domain.anomaly_detection_service import AnomalyAssessment

from infrastructure.ml.isolation_forest_adapter import (
    IsolationForestAdapter
)


# Indlæser den faktiske ML-model én gang
@pytest.fixture(scope="module")
def adapter():
    return IsolationForestAdapter()


# Opretter et normalt produkt
@pytest.fixture
def normal_product():
    return ProductData(
        sku="FT-ML-TEST",
        product_name="Ceramic Mug",
        supplier_id="SUP-001",
        category="Kitchen",
        material="Ceramic",
        weight_g=350,
        height_cm=10,
        width_cm=8,
        length_cm=8
    )


# Kontrollerer modellens klassifikation af et normalt produkt
def test_normal_product(adapter, normal_product):
    result = adapter.assess(normal_product)

    assert isinstance(result, AnomalyAssessment)
    assert result.is_anomaly is False
    assert result.anomaly_score < 0


# Kontrollerer identifikation af en ekstrem vægtanomali
def test_anomalous_product(adapter, normal_product):
    product = replace(
        normal_product,
        weight_g=15000
    )

    result = adapter.assess(product)

    assert result.is_anomaly is True
    assert result.anomaly_score > 0


# Kontrollerer at anomaly score er et endeligt tal
def test_anomaly_score_is_finite(adapter, normal_product):
    result = adapter.assess(normal_product)

    assert isinstance(result.anomaly_score, float)
    assert isfinite(result.anomaly_score)


# Kontrollerer konsistens mellem score og klassifikation
@pytest.mark.parametrize("weight", [350, 15000])
def test_score_consistency(adapter, normal_product, weight):
    product = replace(normal_product, weight_g=weight)

    result = adapter.assess(product)

    assert result.is_anomaly == (result.anomaly_score > 0)


# Kontrollerer reproducerbar anomalivurdering
def test_repeated_assessment(adapter, normal_product):
    first = adapter.assess(normal_product)
    second = adapter.assess(normal_product)

    assert first.is_anomaly == second.is_anomaly

    assert first.anomaly_score == pytest.approx(
        second.anomaly_score
    )


# Kontrollerer reproducerbarhed ved ny indlæsning af modellen
def test_model_reload(adapter, normal_product):
    first = adapter.assess(normal_product)

    new_adapter = IsolationForestAdapter()
    second = new_adapter.assess(normal_product)

    assert first.is_anomaly == second.is_anomaly

    assert first.anomaly_score == pytest.approx(
        second.anomaly_score
    )


# Kontrollerer manglende og ugyldige numeriske input
@pytest.mark.parametrize("field", [
    "weight_g",
    "height_cm",
    "width_cm",
    "length_cm"
])
@pytest.mark.parametrize("value", [
    None,
    0,
    -1,
    float("inf"),
    float("-inf"),
    float("nan")
])
def test_invalid_model_input(
    adapter, normal_product, field, value
):
    product = replace(
        normal_product,
        **{field: value}
    )

    with pytest.raises(ValueError, match=field):
        adapter.assess(product)
