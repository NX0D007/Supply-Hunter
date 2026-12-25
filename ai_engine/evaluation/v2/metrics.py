import re
import unicodedata
from collections.abc import Iterable


def _term_key(term: str) -> str:
    normalized = unicodedata.normalize("NFC", term)
    return re.sub(r"\s+", " ", normalized).strip().casefold()


def _deduplicate(terms: Iterable[str]) -> list[str]:
    unique_terms: list[str] = []
    seen: set[str] = set()
    for term in terms:
        key = _term_key(term)
        if key and key not in seen:
            unique_terms.append(term)
            seen.add(key)
    return unique_terms


def calculate_ranking_metrics(
    cases: Iterable[tuple[list[str], list[str]]],
    k: int = 5,
) -> dict[str, float | int | None]:
    if k < 1:
        raise ValueError("k must be at least 1")

    eligible_cases: list[tuple[list[str], list[str]]] = []
    excluded_empty = 0
    for expected, predicted in cases:
        expected_terms = _deduplicate(expected)
        if not expected_terms:
            excluded_empty += 1
            continue
        eligible_cases.append((expected_terms, _deduplicate(predicted)))

    precision_key = f"precision_at_{k}"
    recall_key = f"recall_at_{k}"
    if not eligible_cases:
        return {
            precision_key: None,
            recall_key: None,
            "mean_reciprocal_rank": None,
            "eligible_example_count": 0,
            "excluded_empty_relevant_term_examples": excluded_empty,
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

        precisions.append(relevant_count / k)
        recalls.append(relevant_count / len(expected_keys))

        first_relevant_rank = next(
            (
                rank
                for rank, prediction in enumerate(predictions, start=1)
                if _term_key(prediction) in expected_keys
            ),
            None,
        )
        reciprocal_ranks.append(
            1 / first_relevant_rank if first_relevant_rank is not None else 0.0
        )

    return {
        precision_key: sum(precisions) / len(precisions),
        recall_key: sum(recalls) / len(recalls),
        "mean_reciprocal_rank": sum(reciprocal_ranks) / len(reciprocal_ranks),
        "eligible_example_count": len(eligible_cases),
        "excluded_empty_relevant_term_examples": excluded_empty,
    }
