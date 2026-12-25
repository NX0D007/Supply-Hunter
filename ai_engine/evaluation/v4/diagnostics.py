from typing import Any

from app.services.retrieval.config import (
    FUZZY_MAX_EDIT_DISTANCE,
    FUZZY_MIN_TOKEN_LENGTH,
    PHRASE_SCORE_BASE,
    SCORE_COVERAGE_WEIGHT,
    TOKEN_SCORE_BASE,
)
from app.services.retrieval.models import MatchCandidate, RetrievalResult
from app.services.retrieval.normalizer import levenshtein_distance, tokenize


def explain_retrieval(result: RetrievalResult, language: str | None) -> dict[str, Any]:
    ranked_candidates = [
        _candidate_diagnostic(
            ranked.candidate,
            ranked.adjusted_score,
            result.query_tokens,
        )
        for ranked in result.ranked_candidates
    ]
    return {
        "normalized_query": result.normalized_query,
        "requested_language": language,
        "query_tokens": list(result.query_tokens),
        "evaluated_strategies": [
            {
                "strategy": trace.strategy,
                "candidate_count": len(trace.candidates),
                "selected_for_ranking": bool(
                    result.candidates
                    and trace.candidates
                    and trace.strategy == result.candidates[0].match_type
                ),
                "candidates": [
                    {
                        **_candidate_diagnostic(
                            candidate,
                            round(
                                candidate.score
                                + (
                                result.language_bonus
                                if candidate.language == language
                                else 0.0
                                ),
                                6,
                            ),
                            result.query_tokens,
                        ),
                        "filter_reason": _filter_reason(
                            result,
                            trace.strategy,
                            candidate,
                        ),
                    }
                    for candidate in trace.candidates
                ],
            }
            for trace in result.evaluated_strategies
        ],
        "ranked_candidates": ranked_candidates,
        "selected_product_id": result.product.product_id if result.product else None,
        "decision_reason": result.decision_reason,
        "threshold": result.threshold,
        "language_preference_bonus": result.language_bonus,
        "score_margin": result.score_margin,
        "runner_up": ranked_candidates[1] if len(ranked_candidates) > 1 else None,
    }


def _filter_reason(
    result: RetrievalResult,
    strategy: str,
    candidate: MatchCandidate,
) -> str:
    if not result.candidates:
        return "no_strategy_selected"
    selected_strategy = result.candidates[0].match_type
    if strategy != selected_strategy:
        return f"lower_priority_than_{selected_strategy}"
    if candidate.product.product_id not in {
        ranked.candidate.product.product_id for ranked in result.ranked_candidates
    }:
        return "lower_ranked_candidate"
    if result.decision_reason == "below_threshold":
        return "below_confidence_threshold"
    if result.decision_reason == "ambiguous":
        return "withheld_due_to_ambiguity"
    if result.product is not None and candidate.product.product_id != result.product.product_id:
        return "ranked_below_selected_product"
    return "selected_candidate"


def _candidate_diagnostic(
    candidate: MatchCandidate,
    adjusted_score: float,
    query_tokens: tuple[str, ...],
) -> dict[str, Any]:
    label_tokens = tokenize(candidate.matched_term)
    alignments = _token_alignments(label_tokens, query_tokens)
    coverage = len(label_tokens) / len(query_tokens) if query_tokens else 0.0

    if candidate.match_type == "exact":
        score_components: dict[str, Any] = {"exact_label_score": 1.0}
    elif candidate.match_type == "phrase":
        score_components = {
            "base": PHRASE_SCORE_BASE,
            "label_token_coverage": round(coverage, 6),
            "coverage_weight": SCORE_COVERAGE_WEIGHT,
        }
    elif candidate.match_type == "token":
        score_components = {
            "base": TOKEN_SCORE_BASE,
            "label_token_coverage": round(coverage, 6),
            "coverage_weight": SCORE_COVERAGE_WEIGHT,
        }
    else:
        score_components = {
            "mean_token_similarity": round(
                sum(item["similarity"] for item in alignments) / len(alignments),
                6,
            )
            if alignments
            else 0.0,
            "max_edit_distance": FUZZY_MAX_EDIT_DISTANCE,
            "minimum_token_length": FUZZY_MIN_TOKEN_LENGTH,
        }

    return {
        "product_id": candidate.product.product_id,
        "category": candidate.product.category,
        "matched_term": candidate.matched_term,
        "matched_language": candidate.language,
        "label_source": candidate.source,
        "match_type": candidate.match_type,
        "raw_score": candidate.score,
        "language_bonus": round(adjusted_score - candidate.score, 6),
        "adjusted_score": adjusted_score,
        "tie_break_label_character_count": len(candidate.matched_term),
        "score_components": score_components,
        "token_alignments": alignments,
    }


def _token_alignments(
    label_tokens: tuple[str, ...],
    query_tokens: tuple[str, ...],
) -> list[dict[str, Any]]:
    unused_query_tokens = list(enumerate(query_tokens))
    alignments: list[dict[str, Any]] = []

    for label_token in label_tokens:
        exact_index = next(
            (
                index
                for index, (_, query_token) in enumerate(unused_query_tokens)
                if query_token == label_token
            ),
            None,
        )
        if exact_index is not None:
            query_index, query_token = unused_query_tokens.pop(exact_index)
            distance = 0
        else:
            possible = []
            for index, (query_index, query_token) in enumerate(unused_query_tokens):
                if (
                    len(label_token) < FUZZY_MIN_TOKEN_LENGTH
                    or len(query_token) < FUZZY_MIN_TOKEN_LENGTH
                ):
                    continue
                distance = levenshtein_distance(label_token, query_token)
                if distance <= FUZZY_MAX_EDIT_DISTANCE:
                    possible.append((distance, query_index, index, query_token))
            if not possible:
                alignments.append(
                    {
                        "catalog_token": label_token,
                        "query_token": None,
                        "edit_distance": None,
                        "similarity": 0.0,
                    }
                )
                continue
            distance, query_index, list_index, query_token = min(possible)
            unused_query_tokens.pop(list_index)

        similarity = 1 - distance / max(len(label_token), len(query_token))
        alignments.append(
            {
                "catalog_token": label_token,
                "query_token": query_token,
                "query_token_index": query_index,
                "edit_distance": distance,
                "similarity": round(similarity, 6),
            }
        )
    return alignments
