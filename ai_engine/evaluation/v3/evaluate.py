import argparse
import hashlib
import json
import platform
from collections import Counter
from pathlib import Path
from typing import Any

from app.services.knowledge_base import KnowledgeBaseService
from app.services.optimization_service import (
    optimize_with_knowledge_base,
    optimize_with_retriever,
)
from app.services.retrieval import ProductRetriever
from evaluation.dataset import EvaluationExample, load_examples
from evaluation.parity import metrics_match
from evaluation.report_io import write_json_report_create_only

from .metrics import calculate_variant_metrics, group_examples


V3_DIRECTORY = Path(__file__).resolve().parent
EVALUATION_DIRECTORY = V3_DIRECTORY.parent
DEFAULT_DATASET = EVALUATION_DIRECTORY / "data" / "sourcing_examples.jsonl"
DEFAULT_CATALOG = EVALUATION_DIRECTORY / "fixtures" / "v2_catalog_snapshot"
DEFAULT_V2_RESULTS = EVALUATION_DIRECTORY / "v2" / "results" / "baseline_results.json"
DEFAULT_OUTPUT = V3_DIRECTORY / "results" / "retrieval_comparison.json"
DEFAULT_K = 5


def _sha256_files(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda item: item.name):
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _run_variant(
    examples: list[EvaluationExample],
    knowledge_base: KnowledgeBaseService,
    retriever: ProductRetriever | None,
    k: int,
) -> dict[str, Any]:
    predictions: dict[str, list[str]] = {}
    matched_product_ids: dict[str, str | None] = {}
    detected_categories: dict[str, str | None] = {}
    ambiguous_matches: dict[str, bool] = {}
    example_results: list[dict[str, Any]] = []

    for example in examples:
        if retriever is None:
            response = optimize_with_knowledge_base(
                example.product_description,
                example.language,
                knowledge_base,
            )
            match = knowledge_base.find_product(response.normalized_product)
            ambiguous = False
            match_type = "exact" if match is not None else None
            score = 1.0 if match is not None else None
            matched_term = response.normalized_product if match is not None else None
        else:
            retrieval = retriever.retrieve(
                example.product_description,
                example.language,
            )
            response = optimize_with_retriever(
                example.product_description,
                example.language,
                retriever,
            )
            match = retrieval.product
            ambiguous = retrieval.ambiguous
            match_type = retrieval.candidate.match_type if retrieval.candidate else None
            score = retrieval.candidate.score if retrieval.candidate else None
            matched_term = (
                retrieval.candidate.matched_term if retrieval.candidate else None
            )

        predictions[example.id] = [suggestion.term for suggestion in response.suggestions]
        matched_product_ids[example.id] = match.product_id if match else None
        detected_categories[example.id] = response.detected_category
        ambiguous_matches[example.id] = ambiguous
        example_results.append(
            {
                "id": example.id,
                "product_description": example.product_description,
                "language": example.language,
                "expected_category": example.expected_category,
                "expected_product_id": example.expected_product_id,
                "expected_relevant_terms": example.expected_relevant_terms,
                "predicted_terms": predictions[example.id],
                "matched_product_id": matched_product_ids[example.id],
                "detected_category": detected_categories[example.id],
                "match_type": match_type,
                "matched_term": matched_term,
                "match_score": score,
                "ambiguous": ambiguous,
            }
        )

    def metrics_for(group: list[EvaluationExample]) -> dict[str, Any]:
        return calculate_variant_metrics(
            group,
            predictions,
            matched_product_ids,
            detected_categories,
            ambiguous_matches,
            k,
        )

    return {
        "overall": metrics_for(examples),
        "by_language": {
            language: metrics_for(group)
            for language, group in sorted(
                group_examples(examples, lambda row: row.language).items()
            )
        },
        "by_category": {
            category: metrics_for(group)
            for category, group in sorted(
                group_examples(
                    examples,
                    lambda row: row.expected_category or "outside_seed_taxonomy",
                ).items()
            )
        },
        "examples": example_results,
    }


def _assert_frozen_v2_parity(
    baseline: dict[str, Any],
    frozen_v2: dict[str, Any],
    dataset_hash: str,
    catalog_hash: str,
) -> None:
    frozen_metadata = frozen_v2["evaluation"]
    if frozen_metadata["dataset_sha256"] != dataset_hash:
        raise RuntimeError("The evaluation dataset does not match the frozen v2 hash.")
    if frozen_metadata["knowledge_base_sha256"] != catalog_hash:
        raise RuntimeError("The catalog snapshot does not match the frozen v2 hash.")

    metric_fields = (
        "precision_at_5",
        "recall_at_5",
        "mean_reciprocal_rank",
        "eligible_example_count",
        "excluded_empty_relevant_term_examples",
    )
    for group_name in ("overall", "by_language", "by_category"):
        expected_groups = frozen_v2[group_name]
        actual_groups = baseline[group_name]
        if group_name != "overall" and set(actual_groups) != set(expected_groups):
            raise RuntimeError(f"Frozen v2 {group_name} groups differ from the baseline.")
        if group_name == "overall":
            group_pairs = [("overall", actual_groups, expected_groups)]
        else:
            group_pairs = [
                (name, actual_groups[name], expected_groups[name])
                for name in expected_groups
            ]
        for name, actual, expected in group_pairs:
            scalar_mismatch = any(
                not metrics_match(actual.get(field), expected.get(field))
                for field in metric_fields
            )
            nested_mismatch = any(
                not metrics_match(actual.get(field, {}).get(key), value)
                for field in ("product_matching_coverage", "unknown_product_handling")
                for key, value in expected.get(field, {}).items()
            )
            if scalar_mismatch or nested_mismatch:
                raise RuntimeError(
                    f"Legacy retrieval metrics for {group_name}/{name} "
                    "do not reproduce the frozen v2 report."
                )


def evaluate_comparison(
    examples: list[EvaluationExample],
    knowledge_base: KnowledgeBaseService,
    frozen_v2_results: dict[str, Any],
    dataset_path: Path,
    catalog_directory: Path,
    frozen_v2_results_path: Path = DEFAULT_V2_RESULTS,
    k: int = DEFAULT_K,
) -> dict[str, Any]:
    if k < 1:
        raise ValueError("k must be at least 1")
    if k != frozen_v2_results["evaluation"]["top_k"]:
        raise ValueError("Comparison cutoff must match the frozen v2 top_k.")
    retriever = ProductRetriever(knowledge_base)
    legacy = _run_variant(examples, knowledge_base, None, k)
    candidate = _run_variant(examples, knowledge_base, retriever, k)
    dataset_hash = _sha256_files([dataset_path])
    catalog_hash = _sha256_files(list(catalog_directory.glob("*.json")))

    _assert_frozen_v2_parity(
        legacy,
        frozen_v2_results,
        dataset_hash,
        catalog_hash,
    )

    languages = Counter(example.language for example in examples)
    categories = Counter(
        example.expected_category or "outside_seed_taxonomy" for example in examples
    )
    return {
        "evaluation": {
            "evaluation_version": "3",
            "comparison": "legacy_exact_vs_deterministic_multistage",
            "baseline_metric_contract": "v2_fixed_k_precision_full_ranking_mrr",
            "top_k": k,
            "dataset_example_count": len(examples),
            "language_counts": dict(sorted(languages.items())),
            "category_counts": dict(sorted(categories.items())),
            "dataset_sha256": dataset_hash,
            "catalog_snapshot_sha256": catalog_hash,
            "frozen_v2_results_sha256": _sha256_files([frozen_v2_results_path]),
            "python_version": platform.python_version(),
        },
        "legacy_exact": legacy,
        "candidate": candidate,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare deterministic retrieval with the frozen v2 exact baseline."
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--v2-results", type=Path, default=DEFAULT_V2_RESULTS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--k", type=int, default=DEFAULT_K)
    args = parser.parse_args()

    knowledge_base = KnowledgeBaseService.from_directory(args.catalog)
    examples = load_examples(args.dataset, knowledge_base)
    frozen_v2_results = json.loads(args.v2_results.read_text(encoding="utf-8"))
    report = evaluate_comparison(
        examples,
        knowledge_base,
        frozen_v2_results,
        args.dataset,
        args.catalog,
        args.v2_results,
        args.k,
    )
    output_path = write_json_report_create_only(args.output, report)
    print(f"Evaluated {len(examples)} examples; results written to {output_path}")
    print(json.dumps(report["candidate"]["overall"], indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
