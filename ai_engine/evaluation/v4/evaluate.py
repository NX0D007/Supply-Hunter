import argparse
import hashlib
import json
import platform
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from app.services.knowledge_base import KnowledgeBaseService
from app.services.retrieval import ProductRetriever
from app.services.retrieval.config import retrieval_configuration
from evaluation.dataset import load_examples
from evaluation.reviewed_v1.evaluate import evaluate_adjudicated_records
from evaluation.reviewed_v1.schemas import load_review_queue
from evaluation.parity import metrics_match
from evaluation.report_io import write_json_report_create_only
from evaluation.v3.evaluate import (
    DEFAULT_CATALOG,
    DEFAULT_DATASET,
    DEFAULT_V2_RESULTS,
    evaluate_comparison,
)

from .analysis import (
    analyze_strategies,
    build_false_positive_analysis,
    build_review_priorities,
    count_review_statuses,
)
from .diagnostics import explain_retrieval


V4_DIRECTORY = Path(__file__).resolve().parent
EVALUATION_DIRECTORY = V4_DIRECTORY.parent
DEFAULT_V3_RESULTS = EVALUATION_DIRECTORY / "v3" / "results" / "retrieval_comparison.json"
DEFAULT_REVIEW_QUEUE = (
    EVALUATION_DIRECTORY / "reviewed_v1" / "data" / "review_queue.jsonl"
)
DEFAULT_OUTPUT = V4_DIRECTORY / "results" / "quality_validation.json"
AI_ENGINE_DIRECTORY = V4_DIRECTORY.parents[1]
RETRIEVAL_SOURCE_FILES = (
    *sorted((AI_ENGINE_DIRECTORY / "app" / "services" / "retrieval").glob("*.py")),
    AI_ENGINE_DIRECTORY / "app" / "services" / "optimization_service.py",
    EVALUATION_DIRECTORY / "v3" / "evaluate.py",
)
EVALUATION_SOURCE_FILES = (
    *sorted(V4_DIRECTORY.glob("*.py")),
    *sorted((EVALUATION_DIRECTORY / "reviewed_v1").glob("*.py")),
)


def _bundle_sha256(paths: list[Path], root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda item: item.relative_to(root).as_posix()):
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _assert_frozen_v3_parity(
    current: dict[str, Any],
    frozen_v3: dict[str, Any],
    dataset_hash: str,
    catalog_hash: str,
) -> None:
    metadata = frozen_v3["evaluation"]
    if metadata["dataset_sha256"] != dataset_hash:
        raise RuntimeError("The dataset does not match the saved v3 report hash.")
    if metadata["catalog_snapshot_sha256"] != catalog_hash:
        raise RuntimeError("The catalog does not match the saved v3 report hash.")

    for variant in ("legacy_exact", "candidate"):
        for group in ("overall", "by_language", "by_category"):
            if not metrics_match(current[variant][group], frozen_v3[variant][group]):
                raise RuntimeError(
                    f"Current {variant} {group} metrics do not reproduce the saved v3 report."
                )


def _diagnostic_examples(
    rows: list[dict[str, Any]],
    legacy_rows: list[dict[str, Any]],
    retriever: ProductRetriever,
) -> list[dict[str, Any]]:
    legacy_by_id = {row["id"]: row for row in legacy_rows}
    output: list[dict[str, Any]] = []
    for row in rows:
        retrieval = retriever.retrieve(row["product_description"], row["language"])
        enriched = dict(row)
        legacy = legacy_by_id[row["id"]]
        enriched["legacy_exact"] = {
            "matched_product_id": legacy["matched_product_id"],
            "predicted_terms": legacy["predicted_terms"],
            "detected_category": legacy["detected_category"],
        }
        enriched["paired_change"] = _paired_change(
            legacy["matched_product_id"],
            row["matched_product_id"],
        )
        legacy_term_keys = {
            _term_key(term) for term in legacy["predicted_terms"]
        }
        candidate_term_keys = {_term_key(term) for term in row["predicted_terms"]}
        enriched["term_suggestion_delta"] = {
            "added_terms": [
                term
                for term in row["predicted_terms"]
                if _term_key(term) not in legacy_term_keys
            ],
            "removed_terms": [
                term
                for term in legacy["predicted_terms"]
                if _term_key(term) not in candidate_term_keys
            ],
        }
        enriched["diagnostics"] = explain_retrieval(retrieval, row["language"])
        output.append(enriched)
    return output


def _term_key(term: str) -> str:
    normalized = unicodedata.normalize("NFC", term).casefold()
    return re.sub(r"\s+", " ", normalized).strip()


def _paired_change(
    legacy_product_id: str | None,
    candidate_product_id: str | None,
) -> str:
    if legacy_product_id == candidate_product_id:
        return "both_rejected" if legacy_product_id is None else "same_match"
    if legacy_product_id is None:
        return "candidate_added_match"
    if candidate_product_id is None:
        return "candidate_lost_match"
    return "candidate_changed_product"


def _metric_deltas(
    legacy: dict[str, Any],
    candidate: dict[str, Any],
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    metric_paths = (
        ("precision_at_5",),
        ("recall_at_5",),
        ("mean_reciprocal_rank",),
        ("product_matching_coverage", "rate"),
        ("known_product_match_precision", "rate"),
        ("unknown_product_handling", "false_accept_rate"),
        ("category_accuracy", "rate"),
    )
    for group in ("overall", "by_language", "by_category"):
        previous = legacy[group]
        current = candidate[group]
        group_names = (
            ("overall",)
            if group == "overall"
            else tuple(sorted(set(previous) & set(current)))
        )
        deltas: dict[str, Any] = {}
        for group_name in group_names:
            left = previous if group == "overall" else previous[group_name]
            right = current if group == "overall" else current[group_name]
            group_deltas: dict[str, float | None] = {}
            for path in metric_paths:
                left_value = left
                right_value = right
                for key in path:
                    left_value = left_value.get(key) if isinstance(left_value, dict) else None
                    right_value = right_value.get(key) if isinstance(right_value, dict) else None
                if isinstance(left_value, (int, float)) and isinstance(
                    right_value,
                    (int, float),
                ):
                    group_deltas[".".join(path)] = round(right_value - left_value, 6)
                else:
                    group_deltas[".".join(path)] = None
            deltas[group_name] = group_deltas
        result[group] = deltas
    return result


def _paired_outcome_summary(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts = Counter(row["paired_change"] for row in rows)
    return {
        outcome: counts.get(outcome, 0)
        for outcome in (
            "both_rejected",
            "same_match",
            "candidate_added_match",
            "candidate_lost_match",
            "candidate_changed_product",
        )
    }


def evaluate_quality(
    dataset_path: Path = DEFAULT_DATASET,
    catalog_directory: Path = DEFAULT_CATALOG,
    v2_results_path: Path = DEFAULT_V2_RESULTS,
    v3_results_path: Path = DEFAULT_V3_RESULTS,
    review_queue_path: Path = DEFAULT_REVIEW_QUEUE,
) -> dict[str, Any]:
    knowledge_base = KnowledgeBaseService.from_directory(catalog_directory)
    examples = load_examples(dataset_path, knowledge_base)
    v2_results = json.loads(v2_results_path.read_text(encoding="utf-8"))
    frozen_v3 = json.loads(v3_results_path.read_text(encoding="utf-8"))
    review_records = load_review_queue(review_queue_path)
    examples_by_id = {example.id: example for example in examples}
    records_by_id = {record.id: record for record in review_records}
    if set(records_by_id) != set(examples_by_id):
        raise RuntimeError("Review queue IDs do not match the evaluation dataset.")
    for example_id, example in examples_by_id.items():
        seed = records_by_id[example_id].seed_labels
        if (
            seed.expected_category != example.expected_category
            or seed.expected_product_id != example.expected_product_id
            or seed.expected_relevant_terms != example.expected_relevant_terms
            or seed.known_irrelevant_terms != example.known_irrelevant_terms
        ):
            raise RuntimeError(
                f"Review queue seed labels differ from the frozen source: {example_id}"
            )

    comparison = evaluate_comparison(
        examples,
        knowledge_base,
        v2_results,
        dataset_path,
        catalog_directory,
        v2_results_path,
    )
    dataset_hash = comparison["evaluation"]["dataset_sha256"]
    catalog_hash = comparison["evaluation"]["catalog_snapshot_sha256"]
    _assert_frozen_v3_parity(comparison, frozen_v3, dataset_hash, catalog_hash)

    retriever = ProductRetriever(knowledge_base)
    diagnostic_rows = _diagnostic_examples(
        comparison["candidate"]["examples"],
        comparison["legacy_exact"]["examples"],
        retriever,
    )
    strategy_by_language = {
        language: analyze_strategies(
            [row for row in diagnostic_rows if row["language"] == language],
            comparison["evaluation"]["top_k"],
        )
        for language in sorted({row["language"] for row in diagnostic_rows})
    }
    strategy_by_category = {
        category: analyze_strategies(
            [
                row
                for row in diagnostic_rows
                if (row["expected_category"] or "outside_seed_taxonomy") == category
            ],
            comparison["evaluation"]["top_k"],
        )
        for category in sorted(
            {
                row["expected_category"] or "outside_seed_taxonomy"
                for row in diagnostic_rows
            }
        )
    }
    strategy_analysis = analyze_strategies(
        diagnostic_rows,
        comparison["evaluation"]["top_k"],
    )
    false_positive_analysis = build_false_positive_analysis(diagnostic_rows)
    configuration = retrieval_configuration()
    configuration_sha256 = hashlib.sha256(
        json.dumps(configuration, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    source_sha256 = _bundle_sha256(
        list(RETRIEVAL_SOURCE_FILES),
        AI_ENGINE_DIRECTORY,
    )
    evaluation_source_sha256 = _bundle_sha256(
        list(EVALUATION_SOURCE_FILES),
        AI_ENGINE_DIRECTORY,
    )
    reviewed_statuses = count_review_statuses(review_records)
    review_queue_hash = _file_sha256(review_queue_path)

    return {
        "evaluation": {
            "evaluation_version": "4",
            "purpose": "retrieval_quality_diagnostics_and_review_triage",
            "label_status": "manually_authored_unreviewed",
            "top_k": comparison["evaluation"]["top_k"],
            "dataset_example_count": len(examples),
            "dataset_sha256": dataset_hash,
            "catalog_snapshot_sha256": catalog_hash,
            "v2_results_sha256": _file_sha256(v2_results_path),
            "v3_report_sha256": _file_sha256(v3_results_path),
            "review_queue_sha256": review_queue_hash,
            "retrieval_configuration": configuration,
            "retrieval_configuration_sha256": configuration_sha256,
            "retrieval_source_sha256": source_sha256,
            "evaluation_source_sha256": evaluation_source_sha256,
            "python_version": platform.python_version(),
        },
        "baseline_parity": {
            "legacy_metrics_match_v2": True,
            "legacy_and_candidate_metrics_match_saved_v3": True,
        },
        "review_queue": {
            "record_count": len(review_records),
            "status_counts": reviewed_statuses,
            "reviewed_count": reviewed_statuses["reviewed"]
            + reviewed_statuses["adjudicated"],
        },
        "human_reviewed_evaluation": evaluate_adjudicated_records(
            review_records,
            knowledge_base,
            comparison["evaluation"]["top_k"],
        ),
        "legacy_exact": {
            key: comparison["legacy_exact"][key]
            for key in ("overall", "by_language", "by_category")
        },
        "metric_deltas_candidate_minus_legacy": _metric_deltas(
            comparison["legacy_exact"],
            comparison["candidate"],
        ),
        "paired_product_match_outcomes": _paired_outcome_summary(diagnostic_rows),
        "candidate": {
            "overall": comparison["candidate"]["overall"],
            "by_language": comparison["candidate"]["by_language"],
            "by_category": comparison["candidate"]["by_category"],
            "strategy_analysis": strategy_analysis,
            "strategy_analysis_by_language": strategy_by_language,
            "strategy_analysis_by_category": strategy_by_category,
            "per_example_diagnostics": diagnostic_rows,
        },
        "false_positive_analysis": false_positive_analysis,
        "review_priorities": build_review_priorities(diagnostic_rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate retrieval diagnostics and a pending human-review analysis."
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = evaluate_quality()
    output_path = write_json_report_create_only(args.output, report)
    print(f"Quality report written to {output_path}")
    print(json.dumps(report["candidate"]["strategy_analysis"], indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
