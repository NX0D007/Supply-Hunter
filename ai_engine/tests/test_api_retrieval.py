"""Opt-in retrieval diagnostics and equivalent terms on POST /api/v1/optimize."""

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)

ORIGINAL_RESPONSE_KEYS = {
    "normalized_product",
    "extracted_terms",
    "language",
    "method",
    "detected_category",
    "suggestions",
    "warnings",
}


def _optimize(product_name: str, language: str | None = None, include: bool = True) -> dict:
    body: dict = {"product_name": product_name}
    if language is not None:
        body["language"] = language
    if include:
        body["include_retrieval"] = True
    response = client.post("/api/v1/optimize", json=body)
    assert response.status_code == 200
    return response.json()


def test_default_response_keeps_original_shape() -> None:
    for product_name in ("carton", "coton carton", "laptop"):
        assert set(_optimize(product_name, "fr", include=False)) == ORIGINAL_RESPONSE_KEYS


def test_explicit_false_keeps_original_shape() -> None:
    response = client.post(
        "/api/v1/optimize",
        json={"product_name": "carton", "include_retrieval": False},
    )
    assert set(response.json()) == ORIGINAL_RESPONSE_KEYS


def test_opt_in_does_not_change_original_fields() -> None:
    for product_name, language in (("carton", "fr"), ("Industrial cotton fabric", "en"), ("laptop", None)):
        plain = _optimize(product_name, language, include=False)
        enriched = _optimize(product_name, language)
        assert {key: enriched[key] for key in ORIGINAL_RESPONSE_KEYS} == plain


def test_accepted_phrase_match_exposes_cross_language_equivalents() -> None:
    data = _optimize("tissu en coton industriel", "fr")

    assert data["detected_category"] == "Textiles"
    assert data["retrieval"]["status"] == "accepted"
    assert data["retrieval"]["product_id"] == "textiles-cotton"
    assert data["retrieval"]["match_type"] == "phrase"
    assert data["retrieval"]["matched_term"] == "coton"
    assert data["retrieval"]["verification_status"] == "source_checked"
    assert data["retrieval"]["threshold"] == 0.8
    # "coton" is already in the input, so only the other languages remain.
    assert {"term": "cotton", "language": "en", "source": "curated_terminology"} in data["equivalent_terms"]
    assert all(term["term"].casefold() != "coton" for term in data["equivalent_terms"])


def test_equivalents_put_requested_language_first() -> None:
    data = _optimize("paperboard", "fr")

    assert data["equivalent_terms"][0] == {
        "term": "carton",
        "language": "fr",
        "source": "curated_terminology",
    }
    languages = [term["language"] for term in data["equivalent_terms"]]
    assert languages == sorted(languages, key=lambda code: code != "fr")


def test_equivalents_do_not_repeat_suggestions_or_input() -> None:
    data = _optimize("carton")

    suggested = {(s["language"], s["term"].casefold()) for s in data["suggestions"]}
    equivalent = {(e["language"], e["term"].casefold()) for e in data["equivalent_terms"]}
    assert ("en", "cardboard") in suggested
    assert ("en", "paperboard") in equivalent
    assert not suggested & equivalent
    assert all(term != "carton" for _, term in equivalent)


def test_fuzzy_match_is_reported_as_fuzzy() -> None:
    data = _optimize("circuit imprime", "fr")

    assert data["retrieval"]["status"] == "accepted"
    assert data["retrieval"]["match_type"] == "fuzzy"
    assert data["retrieval"]["product_id"] == "electronics-printed-circuit-board"
    assert data["retrieval"]["ranking_score"] < 1.0


def test_ambiguous_query_is_distinguishable_from_unknown() -> None:
    ambiguous = _optimize("coton carton")
    unknown = _optimize("laptop")

    # The original fields cannot tell these two cases apart...
    assert ambiguous["detected_category"] is None and unknown["detected_category"] is None
    # ...the retrieval summary can.
    assert ambiguous["retrieval"]["status"] == "ambiguous"
    assert ambiguous["retrieval"]["product_id"] is None
    assert ambiguous["retrieval"]["match_type"] is None
    assert {c["product_id"] for c in ambiguous["retrieval"]["candidates"]} == {
        "packaging-paperboard",
        "textiles-cotton",
    }
    assert ambiguous["equivalent_terms"] == []

    assert unknown["retrieval"]["status"] == "no_candidate"
    assert unknown["retrieval"]["candidates"] == []
    assert unknown["equivalent_terms"] == []
    assert unknown["suggestions"] == []


def test_candidates_are_capped_and_ordered() -> None:
    candidates = _optimize("coton carton")["retrieval"]["candidates"]

    assert len(candidates) <= 3
    scores = [candidate["ranking_score"] for candidate in candidates]
    assert scores == sorted(scores, reverse=True)


def test_unsupported_language_returns_no_curated_terms() -> None:
    data = _optimize("carton", "de")

    assert data["retrieval"]["status"] == "accepted"
    assert data["equivalent_terms"] == []
    assert data["suggestions"] == []
    assert data["warnings"]


def test_openapi_documents_opt_in_fields() -> None:
    schema = client.get("/openapi.json").json()["components"]["schemas"]

    assert "include_retrieval" in schema["OptimizeRequest"]["properties"]
    assert {"retrieval", "equivalent_terms"} <= set(schema["OptimizeResponse"]["properties"])
