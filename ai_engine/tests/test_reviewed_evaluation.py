import json

import pytest
from pydantic import ValidationError

from app.services.knowledge_base import KnowledgeBaseService
from evaluation.reviewed_v1.create_queue import create_review_queue
from evaluation.reviewed_v1.evaluate import evaluate_adjudicated_records
from evaluation.reviewed_v1.schemas import (
    ReviewRecord,
    ReviewerJudgment,
    SeedLabels,
    load_review_queue,
)
from evaluation.v3.evaluate import DEFAULT_CATALOG, DEFAULT_DATASET


def test_review_queue_generation_marks_every_seed_label_pending(tmp_path) -> None:
    output = tmp_path / "queue.jsonl"

    ids = create_review_queue(output_path=output)
    records = load_review_queue(output)

    assert len(ids) == 100
    assert len(records) == 100
    assert all(record.review_status == "pending" for record in records)
    assert all(not record.seed_labels.domain_reviewed for record in records)
    assert all(not record.reviewer_judgments for record in records)


def test_review_schema_requires_explicit_product_or_abstention() -> None:
    with pytest.raises(ValidationError, match="should_abstain"):
        ReviewerJudgment.model_validate(
            {
                "reviewer_id": "reviewer-fr-1",
                "reviewer_languages": ["fr"],
                "domain_expertise": "industrial purchasing",
                "expected_product_id": None,
                "expected_category": None,
                "should_abstain": False,
                "term_judgments": [],
                "rationale": "The input is not represented in the seed catalog.",
                "evidence_references": ["domain-source-record"],
            }
        )


def test_adjudicated_record_requires_two_distinct_reviewers_and_decision(tmp_path) -> None:
    queue_path = tmp_path / "queue.jsonl"
    create_review_queue(output_path=queue_path)
    seed = load_review_queue(queue_path)[0]

    judgment = {
        "reviewer_id": "reviewer-one",
        "reviewer_languages": ["en"],
        "domain_expertise": "textile sourcing",
        "expected_product_id": "textiles-cotton",
        "expected_category": "Textiles",
        "should_abstain": False,
        "term_judgments": [
            {
                "term": "lint (cotton)",
                "language": "en",
                "relevance": "relevant",
                "rationale": "The catalog identifies this as a cotton label.",
            }
        ],
        "rationale": "The query clearly requests cotton for textile sourcing.",
        "evidence_references": ["reviewed supplier terminology record"],
    }
    payload = seed.model_dump(mode="json")
    payload["review_status"] = "adjudicated"
    payload["reviewer_judgments"] = [judgment]
    payload["adjudicated_judgment"] = judgment

    with pytest.raises(ValidationError, match="two reviewer judgments"):
        ReviewRecord.model_validate(payload)


def test_review_queue_preserves_seed_labels_separately_from_judgments(tmp_path) -> None:
    output = tmp_path / "queue.jsonl"
    create_review_queue(output_path=output)
    first_record = load_review_queue(output)[0]
    source_rows = [
        json.loads(line)
        for line in DEFAULT_DATASET.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    source = next(row for row in source_rows if row["id"] == first_record.id)

    assert first_record.seed_labels.expected_product_id == source["expected_product_id"]
    assert first_record.seed_labels.expected_relevant_terms == source[
        "expected_relevant_terms"
    ]
    assert first_record.review_status == "pending"


def test_human_metrics_require_adjudication_and_score_abstentions() -> None:
    knowledge_base = KnowledgeBaseService.from_directory(DEFAULT_CATALOG)
    known = _adjudicated_record(
        "reviewed-cotton",
        "cotton",
        "en",
        "textiles-cotton",
        "Textiles",
        False,
        [
            {
                "term": "lint (cotton)",
                "language": "en",
                "relevance": "relevant",
                "rationale": "Reviewed as an equivalent cotton supplier-search term.",
            }
        ],
    )
    unknown = _adjudicated_record(
        "reviewed-unknown",
        "rare alloy",
        "en",
        None,
        None,
        True,
        [],
    )

    report = evaluate_adjudicated_records([known, unknown], knowledge_base)

    assert report["status"] == "evaluated"
    assert report["adjudicated_example_count"] == 2
    assert report["candidate"]["product_decision_accuracy"]["rate"] == 1
    assert report["candidate"]["expected_product_match_coverage"]["rate"] == 1
    assert report["candidate"]["abstention_false_accept_rate"]["rate"] == 0
    assert report["candidate"]["term_ranking"]["eligible_example_count"] == 1


def _adjudicated_record(
    record_id: str,
    query: str,
    language: str,
    product_id: str | None,
    category: str | None,
    should_abstain: bool,
    terms: list[dict[str, str]],
) -> ReviewRecord:
    judgment = {
        "reviewer_languages": [language],
        "expected_product_id": product_id,
        "expected_category": category,
        "should_abstain": should_abstain,
        "term_judgments": terms,
        "rationale": "The label was reviewed for the query and sourcing context.",
        "evidence_references": ["curated-domain-review-record"],
    }
    return ReviewRecord.model_validate(
        {
            "id": record_id,
            "product_description": query,
            "language": language,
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
            "challenge_tags": [],
            "reviewer_judgments": [
                {**judgment, "reviewer_id": "reviewer-one", "domain_expertise": "sourcing"},
                {**judgment, "reviewer_id": "reviewer-two", "domain_expertise": "sourcing"},
            ],
            "adjudicated_judgment": {
                **judgment,
                "reviewer_id": "adjudicator",
                "domain_expertise": "sourcing adjudication",
            },
            "evaluation_split": "held_out",
        }
    )
