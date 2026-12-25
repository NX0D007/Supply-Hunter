from .models import MatchCandidate, RetrievalResult
from .config import (
    AMBIGUITY_MARGIN,
    LANGUAGE_PREFERENCE_BONUS,
    MIN_ACCEPTED_SCORE,
)
from .models import RankedCandidate, StrategyTrace


def rank_candidates(
    candidates: tuple[MatchCandidate, ...],
    language: str | None = None,
) -> tuple[MatchCandidate, ...]:
    return tuple(
        sorted(
            candidates,
            key=lambda candidate: (
                -_ranking_score(candidate, language),
                -candidate.score,
                -len(candidate.matched_term),
                candidate.product.product_id,
                candidate.matched_term,
            ),
        )
    )


def select_candidate(
    candidates: tuple[MatchCandidate, ...],
    language: str | None = None,
    normalized_query: str = "",
    query_tokens: tuple[str, ...] = (),
    evaluated_strategies: tuple[StrategyTrace, ...] = (),
) -> RetrievalResult:
    ranked = rank_candidates(candidates, language)
    ranked_details = tuple(
        RankedCandidate(
            candidate=candidate,
            adjusted_score=round(_ranking_score(candidate, language), 6),
        )
        for candidate in ranked
    )
    language_bonus = (
        LANGUAGE_PREFERENCE_BONUS
        if ranked and language == ranked[0].language
        else 0.0
    )
    if not ranked:
        return RetrievalResult(
            None,
            None,
            (),
            False,
            normalized_query=normalized_query,
            query_tokens=query_tokens,
            evaluated_strategies=tuple(evaluated_strategies),
            decision_reason="no_candidate",
            threshold=MIN_ACCEPTED_SCORE,
        )

    best = ranked[0]
    score_margin = (
        round(ranked_details[0].adjusted_score - ranked_details[1].adjusted_score, 6)
        if len(ranked_details) > 1
        else None
    )
    result_values = {
        "normalized_query": normalized_query,
        "query_tokens": query_tokens,
        "evaluated_strategies": tuple(evaluated_strategies),
        "ranked_candidates": ranked_details,
        "threshold": MIN_ACCEPTED_SCORE,
        "language_bonus": language_bonus,
        "score_margin": score_margin,
    }
    if best.score < MIN_ACCEPTED_SCORE:
        return RetrievalResult(
            None,
            None,
            ranked,
            False,
            decision_reason="below_threshold",
            **result_values,
        )

    if len(ranked) > 1:
        if (
            ranked[1].match_type == best.match_type
            and (score_margin or 0.0) <= AMBIGUITY_MARGIN
        ):
            return RetrievalResult(
                None,
                None,
                ranked,
                True,
                decision_reason="ambiguous",
                **result_values,
            )

    return RetrievalResult(
        best.product,
        best,
        ranked,
        False,
        decision_reason="accepted",
        **result_values,
    )


def _ranking_score(candidate: MatchCandidate, language: str | None) -> float:
    if language is not None and language == candidate.language:
        return candidate.score + LANGUAGE_PREFERENCE_BONUS
    return candidate.score
