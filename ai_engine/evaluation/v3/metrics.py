from collections.abc import Callable, Iterable
from typing import Any

from evaluation.dataset import EvaluationExample
from evaluation.v2.metrics import calculate_ranking_metrics


def calculate_variant_metrics(
    examples: list[EvaluationExample],
    predictions: dict[str, list[str]],
    matched_product_ids: dict[str, str | None],
    detected_categories: dict[str, str | None],
    ambiguous_matches: dict[str, bool],
    k: int,
) -> dict[str, Any]:
    ranking_metrics = calculate_ranking_metrics(
        [
            (example.expected_relevant_terms, predictions[example.id])
            for example in examples
        ],
        k,
    )
    known_examples = [
        example for example in examples if example.expected_product_id is not None
    ]
    unknown_examples = [
        example for example in examples if example.expected_product_id is None
    ]
    correctly_matched = sum(
        matched_product_ids[example.id] == example.expected_product_id
        for example in known_examples
    )
    accepted_known = sum(
        matched_product_ids[example.id] is not None for example in known_examples
    )
    correctly_rejected_unknown = sum(
        matched_product_ids[example.id] is None for example in unknown_examples
    )
    labeled_categories = [
        example for example in examples if example.expected_category is not None
    ]
    correctly_categorized = sum(
        detected_categories[example.id] == example.expected_category
        for example in labeled_categories
    )

    return {
        "example_count": len(examples),
        **ranking_metrics,
        "product_matching_coverage": {
            "matched_expected_products": correctly_matched,
            "known_product_examples": len(known_examples),
            "rate": correctly_matched / len(known_examples) if known_examples else None,
        },
        "known_product_match_precision": {
            "correct_matches": correctly_matched,
            "accepted_matches": accepted_known,
            "rate": correctly_matched / accepted_known if accepted_known else None,
        },
        "unknown_product_handling": {
            "correctly_rejected_unknown_products": correctly_rejected_unknown,
            "unknown_product_examples": len(unknown_examples),
            "rate": (
                correctly_rejected_unknown / len(unknown_examples)
                if unknown_examples
                else None
            ),
            "false_accepts": len(unknown_examples) - correctly_rejected_unknown,
            "false_accept_rate": (
                (len(unknown_examples) - correctly_rejected_unknown)
                / len(unknown_examples)
                if unknown_examples
                else None
            ),
        },
        "category_accuracy": {
            "correct_categories": correctly_categorized,
            "labeled_examples": len(labeled_categories),
            "rate": (
                correctly_categorized / len(labeled_categories)
                if labeled_categories
                else None
            ),
        },
        "ambiguous_match_count": sum(
            ambiguous_matches[example.id] for example in examples
        ),
    }


def group_examples(
    examples: Iterable[EvaluationExample],
    key: Callable[[EvaluationExample], str],
) -> dict[str, list[EvaluationExample]]:
    groups: dict[str, list[EvaluationExample]] = {}
    for example in examples:
        group_key = key(example)
        groups.setdefault(group_key, []).append(example)
    return groups
