import argparse
import hashlib
import json
import platform
from pathlib import Path
from typing import Any

from app.services.knowledge_base import KnowledgeBaseService
from app.services.retrieval import ProductRetriever
from evaluation.dataset import load_examples
from evaluation.reviewed_v2.evaluate import evaluate_reviewed_records
from evaluation.reviewed_v2.schemas import load_records
from evaluation.parity import metrics_match
from evaluation.report_io import write_json_report_create_only
from evaluation.v3.evaluate import (
    DEFAULT_CATALOG,
    DEFAULT_DATASET,
    DEFAULT_V2_RESULTS,
    evaluate_comparison,
)
from evaluation.v4.diagnostics import explain_retrieval


V5_DIRECTORY = Path(__file__).resolve().parent
EVALUATION_DIRECTORY = V5_DIRECTORY.parent
DEFAULT_V3_RESULTS = EVALUATION_DIRECTORY / "v3" / "results" / "retrieval_comparison.json"
DEFAULT_V4_RESULTS = EVALUATION_DIRECTORY / "v4" / "results" / "quality_validation.json"
DEFAULT_REVIEW_SNAPSHOT = (
    EVALUATION_DIRECTORY
    / "reviewed_v2"
    / "snapshots"
    / "review_snapshot_001.jsonl"
)
DEFAULT_OUTPUT = V5_DIRECTORY / "results" / "human_validation_run_001.json"
AI_ENGINE_DIRECTORY = V5_DIRECTORY.parents[1]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _bundle_sha256(paths: list[Path], root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda item: item.relative_to(root).as_posix()):
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _reviewed_comparison_details(reviewed: dict[str, Any]) -> dict[str, Any]:
    if reviewed["status"] != "evaluated":
        return {
            "metric_deltas_candidate_minus_legacy": None,
            "paired_examples": [],
            "paired_match_outcomes": None,
        }

    legacy = reviewed["legacy_exact"]
    candidate = reviewed["candidate"]
    metric_paths = (
        ("product_decision_accuracy", "rate"),
        ("expected_product_match_coverage", "rate"),
        ("accepted_match_precision", "rate"),
        ("abstention_false_accept_rate", "rate"),
        ("category_accuracy", "rate"),
        ("term_ranking", "precision_at_5"),
        ("term_ranking", "recall_at_5"),
        ("term_ranking", "mean_reciprocal_rank"),
    )
    deltas: dict[str, float | None] = {}
    for path in metric_paths:
        left = legacy
        right = candidate
        for key in path:
            left = left.get(key) if isinstance(left, dict) else None
            right = right.get(key) if isinstance(right, dict) else None
        deltas[".".join(path)] = (
            round(right - left, 6)
            if isinstance(left, (int, float)) and isinstance(right, (int, float))
            else None
        )

    legacy_by_id = {row["id"]: row for row in legacy["examples"]}
    paired: list[dict[str, Any]] = []
    outcome_counts = Counter()
    for candidate_row in candidate["examples"]:
        legacy_row = legacy_by_id[candidate_row["id"]]
        legacy_product = legacy_row["matched_product_id"]
        candidate_product = candidate_row["matched_product_id"]
        if legacy_product == candidate_product:
            outcome = "both_rejected" if legacy_product is None else "same_match"
        elif legacy_product is None:
            outcome = "candidate_added_match"
        elif candidate_product is None:
            outcome = "candidate_lost_match"
        else:
            outcome = "candidate_changed_product"
        outcome_counts[outcome] += 1
        paired.append(
            {
                "id": candidate_row["id"],
                "expected_product_id": candidate_row["expected_product_id"],
                "should_abstain": candidate_row["should_abstain"],
                "legacy_product_id": legacy_product,
                "candidate_product_id": candidate_product,
                "match_outcome": outcome,
                "candidate_term_suggestions": candidate_row["predicted_terms"],
                "legacy_term_suggestions": legacy_row["predicted_terms"],
            }
        )
    return {
        "metric_deltas_candidate_minus_legacy": deltas,
        "paired_examples": paired,
        "paired_match_outcomes": dict(sorted(outcome_counts.items())),
    }


def evaluate_human_validation(
    review_snapshot: Path = DEFAULT_REVIEW_SNAPSHOT,
    dataset_path: Path = DEFAULT_DATASET,
    catalog_directory: Path = DEFAULT_CATALOG,
    v2_results_path: Path = DEFAULT_V2_RESULTS,
    v3_results_path: Path = DEFAULT_V3_RESULTS,
    v4_results_path: Path = DEFAULT_V4_RESULTS,
) -> dict[str, Any]:
    knowledge_base = KnowledgeBaseService.from_directory(catalog_directory)
    examples = load_examples(dataset_path, knowledge_base)
    v2_results = json.loads(v2_results_path.read_text(encoding="utf-8"))
    v3_results = json.loads(v3_results_path.read_text(encoding="utf-8"))
    v4_results = json.loads(v4_results_path.read_text(encoding="utf-8"))
    records = load_records(review_snapshot)
    review_manifest_path = review_snapshot.with_name(
        f"{review_snapshot.stem}.manifest.json"
    )
    review_manifest = json.loads(review_manifest_path.read_text(encoding="utf-8"))
    if review_manifest.get("review_snapshot_sha256") != _sha256(review_snapshot):
        raise ValueError("Review snapshot does not match its immutable manifest hash.")

    records_by_id = {record.id: record for record in records}
    example_ids = {example.id for example in examples}
    if not example_ids.issubset(records_by_id):
        raise ValueError("Review snapshot is missing frozen benchmark records.")
    for example in examples:
        seed = records_by_id[example.id].seed_labels
        if (
            seed.expected_category != example.expected_category
            or seed.expected_product_id != example.expected_product_id
            or seed.expected_relevant_terms != example.expected_relevant_terms
            or seed.known_irrelevant_terms != example.known_irrelevant_terms
        ):
            raise ValueError(
                f"Review snapshot seed labels changed frozen example {example.id}."
            )

    comparison = evaluate_comparison(
        examples,
        knowledge_base,
        v2_results,
        dataset_path,
        catalog_directory,
        v2_results_path,
    )
    if v3_results["evaluation"]["dataset_sha256"] != comparison["evaluation"]["dataset_sha256"]:
        raise ValueError("Frozen v3 dataset hash does not match the evaluation dataset.")
    if (
        v3_results["evaluation"]["catalog_snapshot_sha256"]
        != comparison["evaluation"]["catalog_snapshot_sha256"]
    ):
        raise ValueError("Frozen v3 catalog hash does not match the catalog snapshot.")
    for variant in ("legacy_exact", "candidate"):
        for group in ("overall", "by_language", "by_category"):
            if not metrics_match(comparison[variant][group], v3_results[variant][group]):
                raise ValueError(f"Current {variant}/{group} does not match frozen v3.")

    v4_metadata = v4_results["evaluation"]
    if v4_metadata["dataset_sha256"] != comparison["evaluation"]["dataset_sha256"]:
        raise ValueError("Frozen v4 dataset hash does not match the evaluation dataset.")
    if (
        v4_metadata["catalog_snapshot_sha256"]
        != comparison["evaluation"]["catalog_snapshot_sha256"]
    ):
        raise ValueError("Frozen v4 catalog hash does not match the catalog snapshot.")
    if v4_metadata["v2_results_sha256"] != _sha256(v2_results_path):
        raise ValueError("Frozen v4 report references a different v2 results file.")
    if v4_metadata["v3_report_sha256"] != _sha256(v3_results_path):
        raise ValueError("Frozen v4 report references a different v3 report.")
    if (
        v4_results["baseline_parity"]["legacy_metrics_match_v2"] is not True
        or v4_results["baseline_parity"][
            "legacy_and_candidate_metrics_match_saved_v3"
        ]
        is not True
    ):
        raise ValueError("Frozen v4 report does not record successful baseline parity.")

    human_evaluation = evaluate_reviewed_records(
        records,
        knowledge_base,
        comparison["evaluation"]["top_k"],
    )
    reviewed_comparison = _reviewed_comparison_details(human_evaluation)
    retriever = ProductRetriever(knowledge_base)
    diagnostics = []
    for example in examples:
        result = retriever.retrieve(example.product_description, example.language)
        diagnostics.append(
            {
                "id": example.id,
                "expected_product_id_seed_unreviewed": example.expected_product_id,
                "diagnostics": explain_retrieval(result, example.language),
            }
        )

    return {
        "evaluation": {
            "evaluation_version": "5",
            "purpose": "human_reviewed_multilingual_retrieval_validation",
            "dataset_sha256": comparison["evaluation"]["dataset_sha256"],
            "catalog_snapshot_sha256": comparison["evaluation"][
                "catalog_snapshot_sha256"
            ],
            "review_snapshot_sha256": _sha256(review_snapshot),
            "v2_report_sha256": _sha256(v2_results_path),
            "v3_report_sha256": _sha256(v3_results_path),
            "v4_report_sha256": _sha256(v4_results_path),
            "review_evaluator_sha256": _bundle_sha256(
                [
                    *sorted(
                        (EVALUATION_DIRECTORY / "reviewed_v2").glob("*.py")
                    ),
                    Path(__file__),
                ],
                AI_ENGINE_DIRECTORY,
            ),
            "python_version": platform.python_version(),
            "top_k": comparison["evaluation"]["top_k"],
        },
        "baseline_parity": {
            "legacy_metrics_match_v2": True,
            "legacy_and_candidate_metrics_match_v3": True,
            "v4_dataset_and_catalog_hashes_match": True,
        },
        "review_status_counts": {
            status: sum(record.review_status == status for record in records)
            for status in ("pending", "in_review", "reviewed", "disputed", "adjudicated")
        },
        "reviewed_evaluation": human_evaluation,
        "reviewed_comparison": reviewed_comparison,
        "unreviewed_seed_baseline": {
            "label_status": "manually_authored_unreviewed",
            "legacy_exact": {
                "overall": comparison["legacy_exact"]["overall"],
            },
            "candidate": {
                "overall": comparison["candidate"]["overall"],
            },
        },
        "retrieval_diagnostics": diagnostics,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate only adjudicated held-out human review records."
    )
    parser.add_argument("--review-snapshot", type=Path, default=DEFAULT_REVIEW_SNAPSHOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = evaluate_human_validation(review_snapshot=args.review_snapshot)
    output_path = write_json_report_create_only(args.output, report)
    print(f"Human validation report written to {output_path}")
    print(
        json.dumps(
            {
                "reviewed_status_counts": report["review_status_counts"],
                "reviewed_evaluation": {
                    "status": report["reviewed_evaluation"]["status"],
                    "held_out_adjudicated_count": report["reviewed_evaluation"][
                        "held_out_adjudicated_count"
                    ],
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
