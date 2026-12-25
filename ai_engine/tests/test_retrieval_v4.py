"""Retrieval v4: deterministic fallbacks on top of the frozen v3 retriever."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app, product_retriever
from app.services.knowledge_base import KnowledgeBaseService
from app.services.retrieval import ProductRetriever
from app.services.retrieval_v4 import ProductRetrieverV4, fold_accents, split_hyphens
from evaluation.v6.compare import OUTPUT, build_report


knowledge_base = KnowledgeBaseService.from_directory()
v3 = ProductRetriever(knowledge_base)
v4 = ProductRetrieverV4(knowledge_base)
client = TestClient(app)


def test_api_serves_v4() -> None:
    assert isinstance(product_retriever, ProductRetrieverV4)
    data = client.post(
        "/api/v1/optimize", json={"product_name": "carton", "include_retrieval": True}
    ).json()
    assert data["retrieval"]["retrieval_version"] == "v4"
    assert data["retrieval"]["query_variant"] == "original"


def test_split_hyphens() -> None:
    assert split_hyphens("Pompe-Centrifuge!") == "Pompe Centrifuge!"
    assert split_hyphens("a – b—c") == "a b c"
    assert split_hyphens("no hyphen") == "no hyphen"


def test_fold_accents_keeps_base_letters() -> None:
    assert fold_accents("blé") == "ble"
    assert fold_accents("Éthanol polyéthylène") == "Ethanol polyethylene"
    assert fold_accents("coton") == "coton"


@pytest.mark.parametrize(
    "query, language, product_id, variant",
    [
        ("Pompe-Centrifuge!", "fr", "industrial-equipment-centrifugal-pump", "hyphen_split"),
        ("acide-citrique", "fr", "chemicals-citric-acid", "hyphen_split"),
        ("Printed-circuit BOARD", "en", "electronics-printed-circuit-board", "hyphen_split"),
        ("ble", "fr", "food-agriculture-wheat", "accent_folded"),
        ("BLE", None, "food-agriculture-wheat", "accent_folded"),
        ("farine de ble", "fr", "food-agriculture-wheat-flour", "accent_folded"),
    ],
)
def test_v4_fixes_inputs_v3_rejects(query, language, product_id, variant) -> None:
    assert v3.retrieve(query, language).decision_reason == "no_candidate"
    outcome = v4.retrieve_with_variant(query, language)
    assert outcome.result.decision_reason == "accepted"
    assert outcome.result.product.product_id == product_id
    assert outcome.query_variant == variant


def test_accent_folded_match_reports_original_catalog_term() -> None:
    outcome = v4.retrieve_with_variant("ble", "fr")
    assert outcome.result.candidate.matched_term == "blé"
    assert outcome.result.product is knowledge_base.products[
        [p.product_id for p in knowledge_base.products].index("food-agriculture-wheat")
    ]


def test_subsumed_ambiguity_accepts_the_longer_phrase() -> None:
    assert v3.retrieve("organic wheat flour", "en").decision_reason == "ambiguous"
    outcome = v4.retrieve_with_variant("organic wheat flour", "en")
    assert outcome.result.decision_reason == "accepted"
    assert outcome.result.product.product_id == "food-agriculture-wheat-flour"
    assert outcome.subsumption_resolved is True


def test_genuine_ambiguity_is_kept() -> None:
    outcome = v4.retrieve_with_variant("coton carton")
    assert outcome.result.decision_reason == "ambiguous"
    assert outcome.subsumption_resolved is False


@pytest.mark.parametrize("query", ["centrifugal pmup", "laptop", "pump", "fleece", "sel"])
def test_v4_does_not_invent_matches(query) -> None:
    assert v4.retrieve(query).decision_reason == "no_candidate"


@pytest.mark.parametrize("query, language", [("carton", None), ("cotton", "en"), ("circuit imprime", "fr")])
def test_v4_equals_v3_when_v3_decides(query, language) -> None:
    before, after = v3.retrieve(query, language), v4.retrieve(query, language)
    assert after.decision_reason == before.decision_reason
    assert after.product == before.product
    assert after.ranked_candidates == before.ranked_candidates


def test_frozen_v6_report_is_reproducible() -> None:
    frozen = json.loads(Path(OUTPUT).read_text(encoding="utf-8"))
    assert build_report() == frozen


def test_v6_report_shows_no_benchmark_regression() -> None:
    report = json.loads(Path(OUTPUT).read_text(encoding="utf-8"))
    for catalog in report["benchmark"].values():
        assert catalog["changed_examples"] == []
        assert catalog["expected_product_matches"]["v3"] == catalog["expected_product_matches"]["v4"]
