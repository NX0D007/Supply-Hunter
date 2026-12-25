"""Catalog expansion of 2026-12-21: 14 AGROVOC-sourced products.

Expected values were measured against the live catalog. Known quirks are
pinned on purpose so that any future retrieval change makes them visible.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.knowledge_base import KnowledgeBaseService


client = TestClient(app)
knowledge_base = KnowledgeBaseService.from_directory()

NEW_PRODUCTS = {
    # product_id: (fr, en, ar or None)
    "food-agriculture-olive-oil": ("huile d'olive", "olive oil", "زيت الزيتون"),
    "food-agriculture-dates": ("datte", "dates", "تمور"),
    "food-agriculture-wheat-flour": ("farine de blé", "wheat flour", "دقيق القمح"),
    "food-agriculture-sugar": ("sucre", "sugar", "سكر"),
    "food-agriculture-honey": ("miel", "honey", "عسل"),
    "textiles-wool": ("laine", "wool", "صوف"),
    "textiles-jute": ("jute", "jute", "جوت"),
    "textiles-flax": ("lin", "flax", "كتان"),
    "chemicals-citric-acid": ("acide citrique", "citric acid", "حمض الستريك"),
    "chemicals-sodium-chloride": ("chlorure de sodium", "sodium chloride", "كلوريد الصوديوم"),
    "chemicals-ethanol": ("éthanol", "ethanol", "إيثانول"),
    "chemicals-fertilizers": ("engrais", "fertilizers", "أسمدة"),
    "chemicals-polyethylene": ("polyéthylène", "polyethylene", "متعدد الاثيلين"),
    "packaging-pallets": ("palette", "pallets", None),
}


def _products_by_id() -> dict:
    return {product.product_id: product for product in knowledge_base.products}


def _retrieve(product_name: str, language: str | None = None) -> dict:
    body: dict = {"product_name": product_name, "include_retrieval": True}
    if language:
        body["language"] = language
    response = client.post("/api/v1/optimize", json=body)
    assert response.status_code == 200
    return response.json()


def test_every_new_product_cites_its_agrovoc_page() -> None:
    products = _products_by_id()
    for product_id in NEW_PRODUCTS:
        references = products[product_id].source_references
        assert len(references) == 1
        assert str(references[0].url).startswith("https://agrovoc.fao.org/browse/agrovoc/en/page/c_")
        assert "terminology.fr" in references[0].supports
        assert "terminology.en" in references[0].supports


@pytest.mark.parametrize("product_id", NEW_PRODUCTS)
def test_new_product_terminology_matches_agrovoc_labels(product_id: str) -> None:
    fr, en, ar = NEW_PRODUCTS[product_id]
    product = _products_by_id()[product_id]
    assert product.terminology == {"fr": [fr], "en": [en], "ar": [ar] if ar else []}


@pytest.mark.parametrize("product_id", NEW_PRODUCTS)
@pytest.mark.parametrize("position, language", [(0, "fr"), (1, "en")])
def test_new_products_match_exactly_in_french_and_english(product_id, position, language) -> None:
    data = _retrieve(NEW_PRODUCTS[product_id][position], language)
    assert data["retrieval"]["status"] == "accepted"
    assert data["retrieval"]["product_id"] == product_id
    assert data["retrieval"]["match_type"] == "exact"


def test_french_input_now_gets_english_equivalent() -> None:
    data = _retrieve("huile d'olive", "fr")
    assert data["equivalent_terms"] == [
        {"term": "olive oil", "language": "en", "source": "curated_terminology"},
        {"term": "زيت الزيتون", "language": "ar", "source": "curated_terminology"},
    ]


def test_ethanol_alternative_labels_are_curated_synonyms() -> None:
    for query, language in (("alcool éthylique", "fr"), ("ethyl alcohol", "en")):
        data = _retrieve(query, language)
        assert data["retrieval"]["product_id"] == "chemicals-ethanol"
        assert data["retrieval"]["match_type"] == "exact"


def test_plural_forms_are_caught_by_fuzzy_matching() -> None:
    assert _retrieve("dattes", "fr")["retrieval"]["product_id"] == "food-agriculture-dates"
    assert _retrieve("palettes", "fr")["retrieval"]["product_id"] == "packaging-pallets"
    assert _retrieve("dattes", "fr")["retrieval"]["match_type"] == "fuzzy"


def test_pallets_have_no_arabic_term_because_agrovoc_label_is_wrong() -> None:
    product = _products_by_id()["packaging-pallets"]
    assert product.terminology["ar"] == []
    assert product.verification_status == "needs_native_review"
    assert "صمامات مفصلية" in product.review_notes


def test_wool_does_not_claim_fleece() -> None:
    assert _retrieve("fleece", "en")["retrieval"]["status"] == "no_candidate"


def test_bicarbonate_de_soude_stays_deliberately_omitted() -> None:
    product = _products_by_id()["chemicals-sodium-bicarbonate"]
    assert product.synonyms["fr"] == []
    assert _retrieve("bicarbonate de soude", "fr")["retrieval"]["status"] == "no_candidate"


def test_salt_is_not_mapped_to_sodium_chloride() -> None:
    assert _retrieve("sel", "fr")["retrieval"]["status"] == "no_candidate"


def test_existing_behaviour_is_unchanged() -> None:
    assert _retrieve("coton carton")["retrieval"]["status"] == "ambiguous"
    assert _retrieve("carton")["retrieval"]["product_id"] == "packaging-paperboard"
    assert _retrieve("chaussures de sport", "fr")["retrieval"]["status"] == "no_candidate"


# ----- Known quirks, pinned so a future retrieval stage must change them deliberately -----

def test_longer_phrase_within_margin_is_resolved_by_v4() -> None:
    # v3 rejected this as ambiguous (0.03 margin rule); v4 accepts the longer
    # phrase because "wheat" is contained in "wheat flour".
    data = _retrieve("organic wheat flour", "en")
    assert data["retrieval"]["status"] == "accepted"
    assert data["retrieval"]["product_id"] == "food-agriculture-wheat-flour"
    assert data["retrieval"]["subsumption_resolved"] is True
    assert [c["product_id"] for c in data["retrieval"]["candidates"]] == [
        "food-agriculture-wheat-flour",
        "food-agriculture-wheat",
    ]


def test_known_quirk_sugar_cane_matches_sugar() -> None:
    assert _retrieve("canne à sucre", "fr")["retrieval"]["product_id"] == "food-agriculture-sugar"


def test_known_quirk_linen_fabric_matches_flax() -> None:
    assert _retrieve("toile de lin", "fr")["retrieval"]["product_id"] == "textiles-flax"
