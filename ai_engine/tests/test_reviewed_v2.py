import json

import pytest

from app.services.knowledge_base import KnowledgeBaseService
from evaluation.reviewed_v2.apply_events import (
    append_review_event,
    build_review_snapshot,
)
from evaluation.reviewed_v2.create_batch import create_review_batch
from evaluation.reviewed_v2.create_seed_data import create_seed_data
from evaluation.reviewed_v2.evaluate import evaluate_reviewed_records
from evaluation.reviewed_v2.schemas import (
    LabelDecision,
    ReviewDataError,
    ReviewEvent,
    load_records,
)
from evaluation.reviewed_v2.seed_data import ReviewSeedRecord, load_seed_data
from evaluation.v3.evaluate import DEFAULT_CATALOG


def _event(
    event_id: str,
    example_id: str,
    actor_id: str,
    event_type: str,
    occurred_at: str,
    **kwargs,
) -> ReviewEvent:
    return ReviewEvent.model_validate(
        {
            "event_id": event_id,
            "example_id": example_id,
            "occurred_at": occurred_at,
            "actor_id": actor_id,
            "event_type": event_type,
            **kwargs,
        }
    )


def _judgment(
    reviewer_id: str,
    expected_product_id: str | None,
    category: str | None,
    should_abstain: bool,
    relevant_term: str | None = None,
    relevance: str = "relevant",
) -> dict:
    return {
        "reviewer_id": reviewer_id,
        "reviewed_at": "2026-12-20T12:00:00Z",
        "reviewer_languages": ["en"],
        "domain_expertise": "B2B sourcing",
        "reviewed_fields": ["product_identity", "category", "term_relevance"],
        "expected_product_id": expected_product_id,
        "expected_category": category,
        "should_abstain": should_abstain,
        "term_judgments": (
            [
                {
                    "term": relevant_term,
                    "language": "en",
                    "relevance": relevance,
                    "rationale": "Reviewed against supplier search intent.",
                }
            ]
            if relevant_term
            else []
        ),
        "rationale": "The product identity and supplier search intent were reviewed.",
        "evidence_references": ["domain-review-ticket-1"],
    }


def test_batch_creation_is_versioned_and_refuses_overwrite(tmp_path) -> None:
    batch = tmp_path / "round-001.jsonl"

    batch_path, event_path, manifest_path = create_review_batch(output_path=batch)

    assert batch_path.exists()
    assert event_path.exists()
    assert json.loads(manifest_path.read_text(encoding="utf-8"))["record_count"] == 100
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        create_review_batch(output_path=batch)


def test_review_batch_accepts_arabic_validation_cases(tmp_path) -> None:
    seed_path = tmp_path / "seeds.jsonl"
    create_seed_data(output_path=seed_path)
    seed = ReviewSeedRecord.model_validate(
        {
            "id": "review-arabic-cotton",
            "product_description": "قطن",
            "language": "ar",
            "locale": "ar",
            "seed_labels": {
                "expected_category": "Textiles",
                "expected_product_id": "textiles-cotton",
                "expected_relevant_terms": [],
                "known_irrelevant_terms": [],
                "authorship_method": "manually_authored",
                "domain_reviewed": False,
                "reviewer": None,
            },
            "challenge_tags": ["arabic", "native_review_required"],
        }
    )
    with seed_path.open("a", encoding="utf-8") as file:
        file.write(
            json.dumps(seed.model_dump(mode="json"), ensure_ascii=False) + "\n"
        )

    batch, _, _ = create_review_batch(
        output_path=tmp_path / "arabic-batch.jsonl",
        seed_data_path=seed_path,
    )
    records = load_records(batch)

    assert len(records) == 101
    arabic = records[-1]
    assert arabic.language == "ar"
    assert arabic.review_status == "pending"
    assert arabic.challenge_tags == ["arabic", "native_review_required"]


def test_review_events_record_label_corrections_without_mutating_seed(tmp_path) -> None:
    batch, event_log, _ = create_review_batch(output_path=tmp_path / "batch.jsonl")
    record_id = load_records(batch)[0].id
    decision = LabelDecision(
        field="term_relevance",
        action="correct",
        original_value="relevant",
        corrected_value="irrelevant",
        term="lint (cotton)",
        term_language="en",
        rationale="A reviewed sourcing glossary confirms this seed label is not relevant.",
        evidence_references=["glossary-entry-1"],
    )
    event = _event(
        "event-correction-1",
        record_id,
        "reviewer-one",
        "label_action",
        "2026-12-20T10:00:00Z",
        label_decisions=[decision.model_dump()],
    )

    append_review_event(batch, event_log, event)
    snapshot = tmp_path / "revision-001.jsonl"
    build_review_snapshot(batch, event_log, snapshot)
    original = next(row for row in load_records(batch) if row.id == record_id)
    corrected = next(row for row in load_records(snapshot) if row.id == record_id)

    assert original.review_status == "pending"
    assert original.seed_labels.expected_relevant_terms == ["lint (cotton)"]
    assert corrected.review_status == "in_review"
    assert corrected.label_decisions[0].actor_id == "reviewer-one"
    assert corrected.label_decisions[0].event_id == "event-correction-1"
    assert corrected.label_decisions[0].decision.action == "correct"
    assert corrected.label_decisions[0].decision.corrected_value == "irrelevant"
    assert corrected.review_event_ids == ["event-correction-1"]


def test_disagreement_is_marked_disputed_and_adjudicator_must_be_independent(
    tmp_path,
) -> None:
    batch, event_log, _ = create_review_batch(output_path=tmp_path / "batch.jsonl")
    record_id = load_records(batch)[0].id
    events = [
        _event(
            "event-review-1",
            record_id,
            "reviewer-one",
            "judgment_submitted",
            "2026-12-20T10:00:00Z",
            judgment=_judgment(
                "reviewer-one", "textiles-cotton", "Textiles", False, "lint (cotton)"
            ),
        ),
        _event(
            "event-review-2",
            record_id,
            "reviewer-two",
            "judgment_submitted",
            "2026-12-20T10:05:00Z",
            judgment=_judgment("reviewer-two", None, None, True),
        ),
    ]
    for event in events:
        append_review_event(batch, event_log, event)
    disputed_snapshot = tmp_path / "disputed.jsonl"
    build_review_snapshot(batch, event_log, disputed_snapshot)
    disputed = next(
        row for row in load_records(disputed_snapshot) if row.id == record_id
    )

    assert disputed.review_status == "disputed"
    assert len(disputed.reviewer_judgments) == 2
    reliability = evaluate_reviewed_records(
        [disputed],
        KnowledgeBaseService.from_directory(DEFAULT_CATALOG),
    )
    assert reliability["status"] == "not_ready"
    assert reliability["inter_reviewer_agreement"]["pairwise_comparison_count"] == 1
    assert (
        reliability["inter_reviewer_agreement"]["product_decision"][
            "observed_agreement"
        ]
        == 0
    )

    non_independent = _event(
        "event-adjudication-bad",
        record_id,
        "reviewer-one",
        "adjudication_submitted",
        "2026-12-20T10:10:00Z",
        judgment=_judgment("reviewer-one", "textiles-cotton", "Textiles", False),
    )
    with pytest.raises(ReviewDataError, match="independent"):
        append_review_event(batch, event_log, non_independent)


def test_adjudicator_cannot_mark_term_relevance_uncertain(tmp_path) -> None:
    batch, event_log, _ = create_review_batch(output_path=tmp_path / "batch.jsonl")
    record_id = load_records(batch)[0].id
    for index, reviewer_id in enumerate(("reviewer-one", "reviewer-two")):
        append_review_event(
            batch,
            event_log,
            _event(
                f"event-review-{index}",
                record_id,
                reviewer_id,
                "judgment_submitted",
                f"2026-12-20T10:0{index}:00Z",
                judgment=_judgment(
                    reviewer_id,
                    "textiles-cotton",
                    "Textiles",
                    False,
                ),
            ),
        )
    unresolved = _event(
        "event-adjudication-uncertain",
        record_id,
        "adjudicator",
        "adjudication_submitted",
        "2026-12-20T10:10:00Z",
        judgment=_judgment(
            "adjudicator",
            "textiles-cotton",
            "Textiles",
            False,
            "cotton sourcing",
            "uncertain",
        ),
    )

    with pytest.raises(ReviewDataError, match="cannot leave term relevance marked uncertain"):
        append_review_event(batch, event_log, unresolved)


def test_review_event_rejects_out_of_order_timestamp(tmp_path) -> None:
    batch, event_log, _ = create_review_batch(output_path=tmp_path / "batch.jsonl")
    record_id = load_records(batch)[0].id
    append_review_event(
        batch,
        event_log,
        _event(
            "event-later",
            record_id,
            "reviewer-one",
            "review_started",
            "2026-12-20T11:00:00Z",
        ),
    )
    earlier = _event(
        "event-earlier",
        record_id,
        "reviewer-two",
        "dispute_raised",
        "2026-12-20T10:00:00Z",
        rationale="The initial query wording is ambiguous for the taxonomy.",
        evidence_references=["review-policy-1"],
    )

    with pytest.raises(ReviewDataError, match="ordered by occurred_at"):
        append_review_event(batch, event_log, earlier)
    assert len(event_log.read_text(encoding="utf-8").splitlines()) == 1


def test_split_must_be_assigned_before_review_starts(tmp_path) -> None:
    batch, event_log, _ = create_review_batch(output_path=tmp_path / "batch.jsonl")
    record_id = load_records(batch)[0].id
    split_event = _event(
        "event-split",
        record_id,
        "dataset-steward",
        "split_assigned",
        "2026-12-20T09:00:00Z",
        evaluation_split="held_out",
    )
    append_review_event(batch, event_log, split_event)
    review_event = _event(
        "event-review-start",
        record_id,
        "reviewer-one",
        "review_started",
        "2026-12-20T09:05:00Z",
    )
    append_review_event(batch, event_log, review_event)
    snapshot = tmp_path / "snapshot.jsonl"
    build_review_snapshot(batch, event_log, snapshot)
    record = next(row for row in load_records(snapshot) if row.id == record_id)

    assert record.evaluation_split == "held_out"
    assert record.review_status == "in_review"
    assert record.review_event_ids == ["event-split", "event-review-start"]


def test_reviewed_evaluation_excludes_unreviewed_and_reports_agreement() -> None:
    knowledge_base = KnowledgeBaseService.from_directory(DEFAULT_CATALOG)
    from evaluation.reviewed_v2.schemas import ReviewRecord, SeedLabels

    shared = {
        "reviewer_languages": ["en"],
        "domain_expertise": "textile sourcing",
        "reviewed_fields": ["product_identity", "category", "term_relevance"],
        "expected_product_id": "textiles-cotton",
        "expected_category": "Textiles",
        "should_abstain": False,
        "term_judgments": [
            {
                "term": "lint (cotton)",
                "language": "en",
                "relevance": "relevant",
                "rationale": "This label is relevant to the sourcing query.",
            }
        ],
        "rationale": "The query clearly requests a cotton sourcing supplier.",
        "evidence_references": ["review-evidence-1"],
    }
    judgments = [
        {**shared, "reviewer_id": "reviewer-one", "reviewed_at": "2026-12-20T10:00:00Z"},
        {**shared, "reviewer_id": "reviewer-two", "reviewed_at": "2026-12-20T10:05:00Z"},
    ]
    adjudication = {
        **shared,
        "reviewer_id": "adjudicator",
        "reviewed_at": "2026-12-20T10:10:00Z",
        "rationale": "Both independent reviewers agree; adjudication confirms the labels.",
    }
    reviewed = ReviewRecord.model_validate(
        {
            "id": "reviewed-cotton",
            "product_description": "cotton",
            "language": "en",
            "seed_labels": SeedLabels(
                expected_category=None,
                expected_product_id=None,
                expected_relevant_terms=[],
                known_irrelevant_terms=[],
                authorship_method="manually_authored",
                domain_reviewed=False,
                reviewer=None,
            ).model_dump(),
            "review_status": "adjudicated",
            "reviewer_judgments": judgments,
            "adjudicated_judgment": adjudication,
            "review_event_ids": ["one", "two", "three"],
            "evaluation_split": "held_out",
        }
    )
    pending = reviewed.model_copy(
        update={
            "id": "pending-cotton",
            "review_status": "pending",
            "reviewer_judgments": [],
            "adjudicated_judgment": None,
            "review_event_ids": [],
            "evaluation_split": None,
        }
    )

    report = evaluate_reviewed_records([reviewed, pending], knowledge_base)

    assert report["status"] == "evaluated"
    assert report["held_out_adjudicated_count"] == 1
    assert report["excluded_counts"]["pending"] == 1
    agreement = report["inter_reviewer_agreement"]
    assert agreement["product_decision"]["observed_agreement"] == 1
    assert agreement["product_decision"]["cohens_kappa"] is None
    assert agreement["term_relevance"]["paired_judgment_count"] == 1
    assert agreement["by_reviewer_pair"]["reviewer-one__reviewer-two"][
        "product_decision"
    ]["observed_agreement"] == 1
    assert report["candidate"]["expected_product_match_coverage"]["rate"] == 1


def test_reviewed_evaluation_refuses_incomplete_held_out_judgments() -> None:
    from evaluation.reviewed_v2.schemas import ReviewRecord, SeedLabels

    partial_judgment = _judgment(
        "reviewer-one",
        "textiles-cotton",
        "Textiles",
        False,
        "lint (cotton)",
    )
    partial_judgment["reviewed_fields"] = ["product_identity"]
    partial_judgment["term_judgments"] = []
    second_judgment = {
        **partial_judgment,
        "reviewer_id": "reviewer-two",
        "reviewed_at": "2026-12-20T10:05:00Z",
    }
    adjudication = {
        **partial_judgment,
        "reviewer_id": "adjudicator",
        "reviewed_at": "2026-12-20T10:10:00Z",
        "rationale": "Adjudication cannot replace the missing independent review fields.",
    }
    record = ReviewRecord.model_validate(
        {
            "id": "incomplete-heldout",
            "product_description": "cotton",
            "language": "en",
            "seed_labels": SeedLabels(
                expected_category=None,
                expected_product_id=None,
                expected_relevant_terms=[],
                known_irrelevant_terms=[],
                authorship_method="manually_authored",
                domain_reviewed=False,
                reviewer=None,
            ).model_dump(),
            "review_status": "adjudicated",
            "reviewer_judgments": [partial_judgment, second_judgment],
            "adjudicated_judgment": adjudication,
            "review_event_ids": ["event"],
            "evaluation_split": "held_out",
        }
    )
    with pytest.raises(ValueError, match="incomplete independent judgments"):
        evaluate_reviewed_records(
            [record],
            KnowledgeBaseService.from_directory(DEFAULT_CATALOG),
        )
