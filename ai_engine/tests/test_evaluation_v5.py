import hashlib
import json

from evaluation.v5.evaluate import evaluate_human_validation
from evaluation.reviewed_v2.schemas import load_records
from evaluation.v5.evaluate import DEFAULT_REVIEW_SNAPSHOT


def test_v5_report_preserves_baseline_parity_and_excludes_pending_reviews() -> None:
    report = evaluate_human_validation()

    assert report["evaluation"]["evaluation_version"] == "5"
    assert report["baseline_parity"] == {
        "legacy_metrics_match_v2": True,
        "legacy_and_candidate_metrics_match_v3": True,
        "v4_dataset_and_catalog_hashes_match": True,
    }
    assert report["review_status_counts"] == {
        "pending": 100,
        "in_review": 0,
        "reviewed": 0,
        "disputed": 0,
        "adjudicated": 0,
    }
    assert report["reviewed_evaluation"]["status"] == "not_ready"
    assert report["reviewed_evaluation"]["legacy_exact"] is None
    assert report["reviewed_evaluation"]["candidate"] is None
    assert report["unreviewed_seed_baseline"]["label_status"] == (
        "manually_authored_unreviewed"
    )
    assert len(report["retrieval_diagnostics"]) == 100


def test_v5_accepts_additional_multilingual_review_records(tmp_path) -> None:
    records = load_records(DEFAULT_REVIEW_SNAPSHOT)
    template = records[0]
    arabic = template.model_copy(
        update={
            "id": "review-arabic-cotton",
            "product_description": "قطن",
            "language": "ar",
            "locale": "ar",
            "challenge_tags": ["arabic", "native_review_required"],
            "review_event_ids": [],
            "evaluation_split": None,
        }
    )
    snapshot = tmp_path / "multilingual_snapshot.jsonl"
    snapshot.write_text(
        "".join(
            json.dumps(record.model_dump(mode="json"), ensure_ascii=False) + "\n"
            for record in [*records, arabic]
        ),
        encoding="utf-8",
    )
    manifest = {
        "review_snapshot_sha256": hashlib.sha256(snapshot.read_bytes()).hexdigest()
    }
    snapshot.with_name("multilingual_snapshot.manifest.json").write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )

    report = evaluate_human_validation(review_snapshot=snapshot)

    assert report["review_status_counts"]["pending"] == 101
    assert report["reviewed_evaluation"]["status"] == "not_ready"
    assert report["baseline_parity"]["legacy_and_candidate_metrics_match_v3"]
