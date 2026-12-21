import unicodedata

import pytest

from app.dataset_schemas import ProductKnowledge
from app.services.knowledge_base import KnowledgeBaseService
from app.services.retrieval.matcher import CatalogMatcher
from app.services.retrieval.models import MatchCandidate
from app.services.retrieval.normalizer import (
    levenshtein_distance,
    normalize_match_text,
    tokenize,
)
from app.services.retrieval.ranking import rank_candidates, select_candidate
from app.services.retrieval.retriever import ProductRetriever
from evaluation.v4.diagnostics import explain_retrieval


def _product(
    product_id: str,
    canonical_name: str,
    category: str,
    french_label: str | None = None,
) -> ProductKnowledge:
    return ProductKnowledge.model_validate(
        {
            "product_id": product_id,
            "canonical_name": canonical_name,
            "category": category,
            "terminology": {
                "fr": [french_label] if french_label else [],
                "en": [canonical_name],
                "ar": [],
            },
            "synonyms": {"fr": [], "en": [], "ar": []},
            "industry_terms": {"fr": [], "en": [], "ar": []},
            "source_references": [
                {
                    "name": "Test terminology",
                    "url": "https://example.org/terminology",
                    "supports": ["terminology.en"],
                }
            ],
            "verification_status": "source_checked",
            "review_notes": "Test entry used only for retrieval unit tests.",
        }
    )


def test_normalizer_handles_nfc_case_and_whitespace() -> None:
    decomposed = unicodedata.normalize("NFD", "circuit imprimé")

    assert normalize_match_text(f"  {decomposed}\t ") == "circuit imprimé"
    assert normalize_match_text("circuit imprime") != normalize_match_text(
        "circuit imprimé"
    )
    assert tokenize("Printed-circuit BOARD") == ("printed-circuit", "board")


def test_tokenizer_preserves_arabic_letters_and_marks() -> None:
    assert tokenize("قُطْن، ورق") == ("قُطْن", "ورق")


def test_levenshtein_distance_is_deterministic() -> None:
    assert levenshtein_distance("paperboard", "paperboad") == 1
    assert levenshtein_distance("kitten", "sitting") == 3


def test_matcher_prefers_exact_over_other_strategies() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    matcher = CatalogMatcher(knowledge_base)

    candidates = matcher.match("PAPERBOARD")

    assert len(candidates) == 1
    assert candidates[0].match_type == "exact"
    assert candidates[0].score == 1


def test_phrase_match_finds_curated_label_inside_sourcing_description() -> None:
    retriever = ProductRetriever(KnowledgeBaseService.from_directory())

    result = retriever.retrieve("Recyclable cardboard packaging", "en")

    assert result.product is not None
    assert result.product.product_id == "packaging-paperboard"
    assert result.candidate is not None
    assert result.candidate.match_type == "phrase"
    assert result.candidate.matched_term == "cardboard"


def test_token_match_handles_reordered_multilingual_label_tokens() -> None:
    retriever = ProductRetriever(KnowledgeBaseService.from_directory())

    result = retriever.retrieve("board printed circuit", "en")

    assert result.product is not None
    assert result.product.product_id == "electronics-printed-circuit-board"
    assert result.candidate is not None
    assert result.candidate.match_type == "token"


def test_fuzzy_match_accepts_single_edit_on_long_catalog_token() -> None:
    retriever = ProductRetriever(KnowledgeBaseService.from_directory())

    result = retriever.retrieve("paperboad", "en")

    assert result.product is not None
    assert result.product.product_id == "packaging-paperboard"
    assert result.candidate is not None
    assert result.candidate.match_type == "fuzzy"


def test_fuzzy_threshold_boundary_exposes_single_edit_collision_risk() -> None:
    retriever = ProductRetriever(KnowledgeBaseService.from_directory())

    result = retriever.retrieve("cheat", "en")

    assert result.product is not None
    assert result.product.product_id == "food-agriculture-wheat"
    assert result.candidate is not None
    assert result.candidate.score == 0.8


def test_fuzzy_match_does_not_match_short_fragments() -> None:
    retriever = ProductRetriever(KnowledgeBaseService.from_directory())

    assert retriever.retrieve("whea", "en").product is None
    assert retriever.retrieve("papxrbxard", "en").product is None
    assert retriever.retrieve("pumpkin", "en").product is None


def test_unknown_product_is_rejected() -> None:
    retriever = ProductRetriever(KnowledgeBaseService.from_directory())

    result = retriever.retrieve("unlisted rare alloy", "en")

    assert result.product is None
    assert result.candidate is None
    assert not result.ambiguous


def test_token_tie_abstains_instead_of_selecting_arbitrarily() -> None:
    knowledge_base = KnowledgeBaseService(
        [
            _product("test-blue-red", "blue red", "Test A"),
            _product("test-red-blue", "red blue", "Test B"),
        ]
    )
    retriever = ProductRetriever(knowledge_base)

    result = retriever.retrieve("red and blue item", "en")

    assert result.product is None
    assert result.candidate is None
    assert result.ambiguous
    assert len(result.candidates) == 2
    assert result.decision_reason == "ambiguous"
    assert result.score_margin == 0


@pytest.mark.parametrize("match_type", ["exact", "phrase", "token", "fuzzy"])
def test_ranker_abstains_for_near_tied_candidates_in_each_strategy(
    match_type: str,
) -> None:
    first = _product("test-blue", "blue widget", "Test")
    second = _product("test-red", "red widget", "Test")
    candidates = (
        MatchCandidate(first, "blue widget", "en", "terminology", match_type, 0.90),
        MatchCandidate(second, "red widget", "en", "terminology", match_type, 0.87),
    )

    result = select_candidate(candidates)

    assert result.product is None
    assert result.decision_reason == "ambiguous"
    assert result.score_margin == 0.03


def test_ranker_accepts_candidate_outside_ambiguity_margin() -> None:
    first = _product("test-blue", "blue widget", "Test")
    second = _product("test-red", "red widget", "Test")
    candidates = (
        MatchCandidate(first, "blue widget", "en", "terminology", "phrase", 0.90),
        MatchCandidate(second, "red widget", "en", "terminology", "phrase", 0.86),
    )

    result = select_candidate(candidates)

    assert result.product == first
    assert result.decision_reason == "accepted"
    assert result.score_margin == 0.04


def test_phrase_match_treats_punctuation_as_a_token_boundary() -> None:
    retriever = ProductRetriever(KnowledgeBaseService.from_directory())

    result = retriever.retrieve("paperboard, supplier", "en")

    assert result.product is not None
    assert result.product.product_id == "packaging-paperboard"
    assert result.candidate is not None
    assert result.candidate.match_type == "phrase"


def test_accent_omission_is_treated_as_fuzzy_not_exact() -> None:
    retriever = ProductRetriever(KnowledgeBaseService.from_directory())

    result = retriever.retrieve("circuit imprime", "fr")

    assert result.product is not None
    assert result.product.product_id == "electronics-printed-circuit-board"
    assert result.candidate is not None
    assert result.candidate.match_type == "fuzzy"


def test_retrieval_trace_explains_phrase_acceptance_and_score() -> None:
    retriever = ProductRetriever(KnowledgeBaseService.from_directory())
    result = retriever.retrieve("Recyclable paperboard packaging", "en")

    diagnostic = explain_retrieval(result, "en")

    assert diagnostic["decision_reason"] == "accepted"
    assert diagnostic["evaluated_strategies"] == [
        {
            "strategy": "exact",
            "candidate_count": 0,
            "selected_for_ranking": False,
            "candidates": [],
        },
        {
            "strategy": "phrase",
            "candidate_count": 1,
            "selected_for_ranking": True,
            "candidates": [
                {
                    "product_id": "packaging-paperboard",
                    "category": "Packaging",
                    "matched_term": "paperboard",
                    "matched_language": "en",
                    "label_source": "terminology",
                    "match_type": "phrase",
                    "raw_score": 0.93,
                    "language_bonus": 0.02,
                    "adjusted_score": 0.95,
                    "tie_break_label_character_count": 10,
                    "score_components": {
                        "base": 0.9,
                        "label_token_coverage": 0.333333,
                        "coverage_weight": 0.09,
                    },
                    "token_alignments": [
                        {
                            "catalog_token": "paperboard",
                            "query_token": "paperboard",
                            "query_token_index": 1,
                            "edit_distance": 0,
                            "similarity": 1.0,
                        }
                    ],
                    "filter_reason": "selected_candidate",
                }
            ],
        },
        {
            "strategy": "token",
            "candidate_count": 0,
            "selected_for_ranking": False,
            "candidates": [],
        },
        {
            "strategy": "fuzzy",
            "candidate_count": 1,
            "selected_for_ranking": False,
            "candidates": [
                {
                    "product_id": "packaging-paperboard",
                    "category": "Packaging",
                    "matched_term": "paperboard",
                    "matched_language": "en",
                    "label_source": "terminology",
                    "match_type": "fuzzy",
                    "raw_score": 1.0,
                    "language_bonus": 0.02,
                    "adjusted_score": 1.02,
                    "tie_break_label_character_count": 10,
                    "score_components": {
                        "mean_token_similarity": 1.0,
                        "max_edit_distance": 1,
                        "minimum_token_length": 5,
                    },
                    "token_alignments": [
                        {
                            "catalog_token": "paperboard",
                            "query_token": "paperboard",
                            "query_token_index": 1,
                            "edit_distance": 0,
                            "similarity": 1.0,
                        }
                    ],
                    "filter_reason": "lower_priority_than_phrase",
                }
            ],
        },
    ]
    assert diagnostic["ranked_candidates"][0]["matched_language"] == "en"
    assert diagnostic["ranked_candidates"][0]["label_source"] == "terminology"
    assert diagnostic["ranked_candidates"][0]["language_bonus"] == 0.02
    assert diagnostic["ranked_candidates"][0]["score_components"]["base"] == 0.9


def test_fuzzy_diagnostics_explain_edit_distance() -> None:
    retriever = ProductRetriever(KnowledgeBaseService.from_directory())
    result = retriever.retrieve("paperboad", "en")
    diagnostic = explain_retrieval(result, "en")

    assert diagnostic["decision_reason"] == "accepted"
    assert diagnostic["ranked_candidates"][0]["token_alignments"] == [
        {
            "catalog_token": "paperboard",
            "query_token": "paperboad",
            "query_token_index": 0,
            "edit_distance": 1,
            "similarity": 0.9,
        }
    ]


def test_ranker_uses_requested_language_as_secondary_preference() -> None:
    product = _product("test-paperboard", "paperboard", "Test", "paperboard")
    candidates = (
        MatchCandidate(product, "paperboard", "en", "terminology", "exact", 1.0),
        MatchCandidate(product, "paperboard", "fr", "terminology", "exact", 1.0),
    )

    ranked = rank_candidates(candidates, "en")
    assert ranked[0].language == "en"
    ranked = rank_candidates(candidates, "fr")
    assert ranked[0].language == "fr"


def test_confidence_threshold_rejects_low_score_candidate() -> None:
    product = KnowledgeBaseService.from_directory().products[0]
    candidate = MatchCandidate(
        product=product,
        matched_term=product.canonical_name,
        language="en",
        source="terminology",
        match_type="fuzzy",
        score=0.79,
    )

    result = select_candidate((candidate,))

    assert result.product is None
    assert result.candidate is None
    assert not result.ambiguous
    assert result.decision_reason == "below_threshold"


def test_threshold_accepts_exact_boundary_and_margin_selects_clear_winner() -> None:
    first = _product("test-blue", "blue widget", "Test")
    second = _product("test-red", "red widget", "Test")
    boundary_candidate = MatchCandidate(
        first,
        "blue widget",
        "en",
        "terminology",
        "token",
        0.80,
    )
    assert select_candidate((boundary_candidate,)).product == first

    close_candidates = (
        MatchCandidate(first, "blue widget", "en", "terminology", "token", 0.90),
        MatchCandidate(second, "red widget", "en", "terminology", "token", 0.88),
    )
    assert select_candidate(close_candidates).decision_reason == "ambiguous"

    separated_candidates = (
        MatchCandidate(first, "blue widget", "en", "terminology", "token", 0.90),
        MatchCandidate(second, "red widget", "en", "terminology", "token", 0.85),
    )
    selected = select_candidate(separated_candidates)
    assert selected.product == first
    assert selected.decision_reason == "accepted"
