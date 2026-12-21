import argparse
import hashlib
import json
import platform
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from app.services.knowledge_base import DATA_DIRECTORY, KnowledgeBaseService
from app.services.optimization_service import optimize_with_knowledge_base
from evaluation.dataset import EvaluationExample, load_examples
from evaluation.report_io import write_json_report_create_only

from .metrics import calculate_ranking_metrics


V2_DIRECTORY = Path(__file__).resolve().parent
DEFAULT_DATASET = V2_DIRECTORY.parent / "data" / "sourcing_examples.jsonl"
DEFAULT_OUTPUT = V2_DIRECTORY / "results" / "baseline_results.json"
DEFAULT_K = 5


def _key(term: str) -> str:
    normalized = unicodedata.normalize("NFC", term)
    return re.sub(r"\s+", " ", normalized).strip().casefold()


def _sha256_files(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda item: item.name):
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _group_metrics(
    examples: list[EvaluationExample],
    predictions: dict[str, list[str]],
    matches: dict[str, str | None],
    k: int,
) -> dict[str, Any]:
    ranking = calculate_ranking_metrics(
        [
            (example.expected_relevant_terms, predictions[example.id])
            for example in examples
        ],
        k,
    )
    catalog_examples = [
        example for example in examples if example.expected_product_id is not None
    ]
    unknown_examples = [
        example for example in examples if example.expected_product_id is None
    ]
    correctly_matched = sum(
        matches[example.id] == example.expected_product_id
        for example in catalog_examples
    )
    correctly_rejected = sum(matches[example.id] is None for example in unknown_examples)

    return {
        "example_count": len(examples),
        **ranking,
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
    k: int = DEFAULT_K,
) -> dict[str, Any]:
    if k < 1:
        raise ValueError("k must be at least 1")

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

    by_language = {
        language: _group_metrics(
            [example for example in examples if example.language == language],
            predictions,
            matches,
            k,
        )
        for language in sorted({example.language for example in examples})
    }
    category_groups: dict[str, list[EvaluationExample]] = defaultdict(list)
    for example in examples:
        category_groups[example.expected_category or "outside_seed_taxonomy"].append(example)
    by_category = {
        category: _group_metrics(group, predictions, matches, k)
        for category, group in sorted(category_groups.items())
    }

    successes: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    irrelevant_hits = 0
    for example in examples:
        predicted_keys = {_key(term) for term in predictions[example.id]}
        expected_keys = {_key(term) for term in example.expected_relevant_terms}
        irrelevant_hits += len(
            predicted_keys & {_key(term) for term in example.known_irrelevant_terms}
        )
        if not expected_keys:
            continue
        if predicted_keys & expected_keys:
            successes.append(outcomes[example.id])
        else:
            failures.append(outcomes[example.id])

    languages = Counter(example.language for example in examples)
    categories = Counter(
        example.expected_category or "outside_seed_taxonomy" for example in examples
    )
    authorship = Counter(
        "domain_reviewed" if example.domain_reviewed else example.authorship_method
        for example in examples
    )
    return {
        "evaluation": {
            "evaluation_version": "2",
            "baseline": "exact_match_plus_curated_synonym_retrieval",
            "precision_contract": "fixed_k_denominator",
            "mrr_contract": "full_returned_ranking",
            "top_k": k,
            "dataset_example_count": len(examples),
            "language_counts": dict(sorted(languages.items())),
            "category_counts": dict(sorted(categories.items())),
            "authorship_counts": dict(sorted(authorship.items())),
            "knowledge_base_sha256": _sha256_files(
                list(DATA_DIRECTORY.glob("*.json"))
            ),
            "python_version": platform.python_version(),
            "known_irrelevant_suggestion_count": irrelevant_hits,
        },
        "overall": _group_metrics(examples, predictions, matches, k),
        "by_language": by_language,
        "by_category": by_category,
        "examples": {
            "successful_retrieval": successes[:5],
            "failed_retrieval": failures[:5],
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run version 2 deterministic retrieval evaluation.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--k", type=int, default=DEFAULT_K)
    args = parser.parse_args()

    knowledge_base = KnowledgeBaseService.from_directory()
    examples = load_examples(args.dataset, knowledge_base)
    report = evaluate_examples(examples, knowledge_base, args.k)
    report["evaluation"]["dataset_sha256"] = _sha256_files([args.dataset])

    output_path = write_json_report_create_only(args.output, report)
    print(f"Evaluated {len(examples)} examples; results written to {output_path}")
    print(json.dumps(report["overall"], indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
