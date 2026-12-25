from collections import Counter, defaultdict
from collections.abc import Callable
from typing import Any

from evaluation.v2.metrics import calculate_ranking_metrics


_STRATEGIES = ("exact", "phrase", "token", "fuzzy", "rejected")


def analyze_strategies(rows: list[dict[str, Any]], k: int) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["match_type"] or "rejected"].append(row)

    summary: dict[str, Any] = {}
    for strategy in _STRATEGIES:
        selected = grouped.get(strategy, [])
        if not selected:
            summary[strategy] = {
                "count": 0,
                "score_range": None,
                "known_correct": 0,
                "known_wrong": 0,
                "known_rejected": 0,
                "unknown_accepted": 0,
                "unknown_rejected": 0,
                "relevance_metrics": None,
            }
            continue

        known = [row for row in selected if row["expected_product_id"] is not None]
        unknown = [row for row in selected if row["expected_product_id"] is None]
        scores = [row["match_score"] for row in selected if row["match_score"] is not None]
        eligible = [row for row in selected if row["expected_relevant_terms"]]
        relevance_metrics = (
            calculate_ranking_metrics(
                [
                    (row["expected_relevant_terms"], row["predicted_terms"])
                    for row in eligible
                ],
                k,
            )
            if eligible
            else None
        )
        summary[strategy] = {
            "count": len(selected),
            "score_range": (
                {
                    "min": min(scores),
                    "mean": sum(scores) / len(scores),
                    "max": max(scores),
                }
                if scores
                else None
            ),
            "known_correct": sum(
                row["matched_product_id"] == row["expected_product_id"]
                for row in known
            ),
            "known_wrong": sum(
                row["matched_product_id"] is not None
                and row["matched_product_id"] != row["expected_product_id"]
                for row in known
            ),
            "known_rejected": sum(
                row["matched_product_id"] is None for row in known
            ),
            "unknown_accepted": sum(
                row["matched_product_id"] is not None for row in unknown
            ),
            "unknown_rejected": sum(
                row["matched_product_id"] is None for row in unknown
            ),
            "relevance_metrics": relevance_metrics,
        }
    return summary


def build_false_positive_analysis(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_language = _group_rows(rows, lambda row: row["language"])
    by_category = _group_rows(
        rows,
        lambda row: row["expected_category"] or "outside_seed_taxonomy",
    )
    return {
        "label_status": "manually_authored_unreviewed",
        "verified_false_positive_count": None,
        "interpretation": (
            "Counts below are disagreements with unreviewed seed labels, not "
            "domain-verified false-positive judgments."
        ),
        **_label_disagreements(rows),
        "by_language": {
            key: _label_disagreements(group)
            for key, group in sorted(by_language.items())
        },
        "by_expected_category": {
            key: _label_disagreements(group)
            for key, group in sorted(by_category.items())
        },
    }


def _label_disagreements(rows: list[dict[str, Any]]) -> dict[str, Any]:
    unknown_rows = [row for row in rows if row["expected_product_id"] is None]
    known_rows = [row for row in rows if row["expected_product_id"] is not None]
    accepted_unknown = [
        row for row in unknown_rows if row["matched_product_id"] is not None
    ]
    wrong_known = [
        row
        for row in known_rows
        if row["matched_product_id"] is not None
        and row["matched_product_id"] != row["expected_product_id"]
    ]
    rejected_known = [
        row for row in known_rows if row["matched_product_id"] is None
    ]

    return {
        "unknown_label_disagreements": {
            "count": len(accepted_unknown),
            "denominator": len(unknown_rows),
            "rate": len(accepted_unknown) / len(unknown_rows) if unknown_rows else None,
            "examples": [
                _example_reference(row) for row in accepted_unknown
            ],
        },
        "known_wrong_product_matches": {
            "count": len(wrong_known),
            "denominator": len(known_rows),
            "examples": [_example_reference(row) for row in wrong_known],
        },
        "known_product_rejections": {
            "count": len(rejected_known),
            "denominator": len(known_rows),
            "examples": [_example_reference(row) for row in rejected_known],
        },
    }


def _group_rows(
    rows: list[dict[str, Any]],
    key: Callable[[dict[str, Any]], str],
) -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        group_key = key(row)
        groups.setdefault(group_key, []).append(row)
    return groups


def _example_reference(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "product_description": row["product_description"],
        "language": row["language"],
        "expected_product_id": row["expected_product_id"],
        "matched_product_id": row["matched_product_id"],
        "match_type": row["match_type"],
        "matched_term": row["matched_term"],
        "match_score": row["match_score"],
    }


def build_review_priorities(rows: list[dict[str, Any]]) -> dict[str, list[str]]:
    return {
        "all_unreviewed_examples": [row["id"] for row in rows],
        "relevance_labeled_examples": [
            row["id"] for row in rows if row["expected_relevant_terms"]
        ],
        "fuzzy_matches": [row["id"] for row in rows if row["match_type"] == "fuzzy"],
        "phrase_matches": [row["id"] for row in rows if row["match_type"] == "phrase"],
        "known_product_rejections": [
            row["id"]
            for row in rows
            if row["expected_product_id"] is not None
            and row["matched_product_id"] is None
        ],
        "expected_unknown_examples": [
            row["id"] for row in rows if row["expected_product_id"] is None
        ],
    }


def count_review_statuses(records: list[Any]) -> dict[str, int]:
    counts = Counter(record.review_status for record in records)
    return {
        status: counts.get(status, 0)
        for status in ("pending", "in_review", "reviewed", "adjudicated")
    }
