import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from app.services.knowledge_base import KnowledgeBaseService
from app.services.optimization_service import optimize_with_knowledge_base

from .dataset import EvaluationExample, load_examples
from .metrics import calculate_ranking_metrics


EVALUATION_DIRECTORY = Path(__file__).resolve().parent
DEFAULT_DATASET = EVALUATION_DIRECTORY / "data" / "sourcing_examples.jsonl"
DEFAULT_OUTPUT = EVALUATION_DIRECTORY / "results" / "baseline_results.json"
TOP_K = 5


def _key(term: str) -> str:
    normalized = unicodedata.normalize("NFC", term)
    return re.sub(r"\s+", " ", normalized).strip().casefold()


def _group_metrics(
    examples: list[EvaluationExample],
    predictions: dict[str, list[str]],
    matches: dict[str, str | None],
    k: int,
) -> dict[str, Any]:
    ranking_cases = [
        (example.expected_relevant_terms, predictions[example.id])
        for example in examples
    ]
    ranking = calculate_ranking_metrics(ranking_cases, k)
    excluded_empty = sum(not example.expected_relevant_terms for example in examples)

    catalog_examples = [
        example for example in examples if example.expected_product_id is not None
    ]
    correctly_matched = sum(
        matches[example.id] == example.expected_product_id
        for example in catalog_examples
    )
    unknown_examples = [
        example for example in examples if example.expected_product_id is None
    ]
    correctly_rejected = sum(matches[example.id] is None for example in unknown_examples)

    return {
        "example_count": len(examples),
        "excluded_empty_relevant_term_examples": excluded_empty,
        "precision_at_5": ranking["precision_at_k"],
        "recall_at_5": ranking["recall_at_k"],
        "mean_reciprocal_rank": ranking["mean_reciprocal_rank"],
        "term_metric_example_count": ranking["eligible_example_count"],
        "product_matching_coverage": {
            "matched_expected_products": correctly_matched,
            "known_product_examples": len(catalog_examples),
            "rate": correctly_matched / len(catalog_examples) if catalog_examples else None,
        },
        "unknown_product_handling": {
            "correctly_rejected_unknown_products": correctly_rejected,
            "unknown_product_examples": len(unknown_examples),
            "rate": correctly_rejected / len(unknown_examples) if unknown_examples else None,
        },
    }


def _example_summary(
    example: EvaluationExample,
    predictions: list[str],
    matched_product_id: str | None,
) -> dict[str, Any]:
    return {
        "id": example.id,
        "product_description": example.product_description,
        "language": example.language,
        "expected_category": example.expected_category,
        "expected_product_id": example.expected_product_id,
        "expected_relevant_terms": example.expected_relevant_terms,
        "predicted_terms": predictions,
        "matched_product_id": matched_product_id,
    }


def evaluate_examples(
    examples: list[EvaluationExample],
    knowledge_base: KnowledgeBaseService,
    k: int = TOP_K,
) -> dict[str, Any]:
    predictions: dict[str, list[str]] = {}
    matches: dict[str, str | None] = {}
    outcomes: dict[str, dict[str, Any]] = {}

    for example in examples:
        result = optimize_with_knowledge_base(
            example.product_description,
            example.language,
            knowledge_base,
        )
        matched_product = knowledge_base.find_product(result.normalized_product)
        predicted_terms = [suggestion.term for suggestion in result.suggestions]
        predictions[example.id] = predicted_terms
        matches[example.id] = matched_product.product_id if matched_product else None
        outcomes[example.id] = _example_summary(
            example,
            predicted_terms,
            matches[example.id],
        )

    by_language: dict[str, Any] = {}
    for language in sorted({example.language for example in examples}):
        by_language[language] = _group_metrics(
            [example for example in examples if example.language == language],
            predictions,
            matches,
            k,
        )

    category_groups: dict[str, list[EvaluationExample]] = defaultdict(list)
    for example in examples:
        category_groups[example.expected_category or "outside_seed_taxonomy"].append(example)
    by_category = {
        category: _group_metrics(group, predictions, matches, k)
        for category, group in sorted(category_groups.items())
    }

    successful = []
    failed = []
    known_irrelevant_hits = 0
    for example in examples:
        actual_keys = {_key(term) for term in predictions[example.id]}
        expected_keys = {_key(term) for term in example.expected_relevant_terms}
        known_irrelevant_hits += len(
            actual_keys & {_key(term) for term in example.known_irrelevant_terms}
        )
        if not expected_keys:
            continue
        summary = outcomes[example.id]
        if actual_keys & expected_keys:
            successful.append(summary)
        else:
            failed.append(summary)

    language_counts = Counter(example.language for example in examples)
    category_counts = Counter(
        example.expected_category or "outside_seed_taxonomy" for example in examples
    )
    authorship_counts = Counter(
        "domain_reviewed" if example.domain_reviewed else example.authorship_method
        for example in examples
    )

    return {
        "evaluation": {
            "baseline": "exact_match_plus_curated_synonym_retrieval",
            "top_k": k,
            "dataset_example_count": len(examples),
            "language_counts": dict(sorted(language_counts.items())),
            "category_counts": dict(sorted(category_counts.items())),
            "authorship_counts": dict(sorted(authorship_counts.items())),
            "known_irrelevant_suggestion_count": known_irrelevant_hits,
        },
        "overall": _group_metrics(examples, predictions, matches, k),
        "by_language": by_language,
        "by_category": by_category,
        "examples": {
            "successful_retrieval": successful[:5],
            "failed_retrieval": failed[:5],
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate deterministic product retrieval.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    knowledge_base = KnowledgeBaseService.from_directory()
    examples = load_examples(args.dataset, knowledge_base)
    report = evaluate_examples(examples, knowledge_base)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(f"Evaluated {len(examples)} examples; results written to {args.output}")
    print(json.dumps(report["overall"], indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
