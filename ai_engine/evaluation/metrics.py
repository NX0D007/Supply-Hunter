import re
import unicodedata
from collections.abc import Iterable


def _term_key(term: str) -> str:
    normalized = unicodedata.normalize("NFC", term)
    return re.sub(r"\s+", " ", normalized).strip().casefold()


def _deduplicate(terms: Iterable[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for term in terms:
        key = _term_key(term)
        if key and key not in seen:
            result.append(term)
            seen.add(key)
    return result


def calculate_ranking_metrics(
    cases: Iterable[tuple[list[str], list[str]]],
    k: int = 5,
) -> dict[str, float | int | None]:
    if k < 1:
        raise ValueError("k must be at least 1")

    eligible_cases: list[tuple[list[str], list[str]]] = []
    for expected, predicted in cases:
        expected_terms = _deduplicate(expected)
        if expected_terms:
            eligible_cases.append((expected_terms, _deduplicate(predicted)))
    if not eligible_cases:
        return {
            "precision_at_k": None,
            "recall_at_k": None,
            "mean_reciprocal_rank": None,
            "eligible_example_count": 0,
        }

    precisions: list[float] = []
    recalls: list[float] = []
    reciprocal_ranks: list[float] = []

    for expected_terms, predictions in eligible_cases:
        top_predictions = predictions[:k]
        expected_keys = {_term_key(term) for term in expected_terms}
        relevant_ranks = [
            rank
            for rank, prediction in enumerate(top_predictions, start=1)
            if _term_key(prediction) in expected_keys
        ]
        relevant_count = len(relevant_ranks)

        precisions.append(
            relevant_count / len(top_predictions) if top_predictions else 0.0
        )
        recalls.append(relevant_count / len(expected_keys))
        reciprocal_ranks.append(1 / relevant_ranks[0] if relevant_ranks else 0.0)

    return {
        "precision_at_k": sum(precisions) / len(precisions),
        "recall_at_k": sum(recalls) / len(recalls),
        "mean_reciprocal_rank": sum(reciprocal_ranks) / len(reciprocal_ranks),
        "eligible_example_count": len(eligible_cases),
    }
