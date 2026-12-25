from collections import Counter
from typing import Any

from app.services.knowledge_base import KnowledgeBaseService
from app.services.optimization_service import (
    optimize_with_knowledge_base,
    optimize_with_retriever,
)
from app.services.retrieval import ProductRetriever
from evaluation.v2.metrics import calculate_ranking_metrics

from .schemas import ReviewRecord


def evaluate_adjudicated_records(
    records: list[ReviewRecord],
    knowledge_base: KnowledgeBaseService,
    k: int = 5,
) -> dict[str, Any]:
    if k < 1:
        raise ValueError("k must be at least 1")
    adjudicated = [record for record in records if record.review_status == "adjudicated"]
    status_counts = Counter(record.review_status for record in records)
    if not adjudicated:
        return {
            "status": "not_ready",
            "adjudicated_example_count": 0,
            "pending_example_count": status_counts.get("pending", 0),
            "metrics": None,
            "examples": [],
        }

    baseline = _evaluate_variant(adjudicated, knowledge_base, None, k)
    candidate = _evaluate_variant(
        adjudicated,
        knowledge_base,
        ProductRetriever(knowledge_base),
        k,
    )
    return {
        "status": "evaluated",
        "adjudicated_example_count": len(adjudicated),
        "pending_example_count": status_counts.get("pending", 0),
        "legacy_exact": baseline,
        "candidate": candidate,
    }


def _evaluate_variant(
    records: list[ReviewRecord],
    knowledge_base: KnowledgeBaseService,
    retriever: ProductRetriever | None,
    k: int,
) -> dict[str, Any]:
    examples: list[dict[str, Any]] = []
    metric_inputs: list[tuple[list[str], list[str]]] = []
    for record in records:
        judgment = record.adjudicated_judgment
        if judgment is None:
            raise ValueError(
                f"Adjudicated record {record.id} is missing its adjudicated judgment"
            )
        if retriever is None:
            response = optimize_with_knowledge_base(
                record.product_description,
                record.language,
                knowledge_base,
            )
            match = knowledge_base.find_product(response.normalized_product)
        else:
            response = optimize_with_retriever(
                record.product_description,
                record.language,
                retriever,
            )
            match = retriever.retrieve(
                record.product_description,
                record.language,
            ).product

        predictions = [suggestion.term for suggestion in response.suggestions]
        relevant_terms = [
            term.term
            for term in judgment.term_judgments
            if term.language == record.language and term.relevance == "relevant"
        ]
        metric_inputs.append((relevant_terms, predictions))
        examples.append(
            {
                "id": record.id,
                "language": record.language,
                "expected_product_id": judgment.expected_product_id,
                "should_abstain": judgment.should_abstain,
                "expected_category": judgment.expected_category,
                "matched_product_id": match.product_id if match else None,
                "detected_category": response.detected_category,
                "expected_relevant_terms": relevant_terms,
                "predicted_terms": predictions,
            }
        )

    expected_matches = [row for row in examples if not row["should_abstain"]]
    expected_abstentions = [row for row in examples if row["should_abstain"]]
    correct_matches = sum(
        row["matched_product_id"] == row["expected_product_id"]
        for row in expected_matches
    )
    correct_abstentions = sum(
        row["matched_product_id"] is None for row in expected_abstentions
    )
    accepted_expected_matches = sum(
        row["matched_product_id"] is not None for row in expected_matches
    )
    false_accepts = len(expected_abstentions) - correct_abstentions
    category_examples = [
        row for row in examples if row["expected_category"] is not None
    ]
    correct_categories = sum(
        row["detected_category"] == row["expected_category"]
        for row in category_examples
    )
    return {
        "example_count": len(examples),
        "term_ranking": calculate_ranking_metrics(metric_inputs, k),
        "product_decision_accuracy": {
            "correct_decisions": correct_matches + correct_abstentions,
            "adjudicated_examples": len(examples),
            "rate": (
                (correct_matches + correct_abstentions) / len(examples)
                if examples
                else None
            ),
        },
        "expected_product_match_coverage": {
            "correct_matches": correct_matches,
            "expected_match_examples": len(expected_matches),
            "rate": (
                correct_matches / len(expected_matches) if expected_matches else None
            ),
        },
        "accepted_match_precision": {
            "correct_matches": correct_matches,
            "accepted_expected_matches": accepted_expected_matches,
            "rate": (
                correct_matches / accepted_expected_matches
                if accepted_expected_matches
                else None
            ),
        },
        "abstention_false_accept_rate": {
            "false_accepts": false_accepts,
            "expected_abstentions": len(expected_abstentions),
            "rate": (
                false_accepts / len(expected_abstentions)
                if expected_abstentions
                else None
            ),
        },
        "category_accuracy": {
            "correct_categories": correct_categories,
            "labeled_examples": len(category_examples),
            "rate": (
                correct_categories / len(category_examples)
                if category_examples
                else None
            ),
        },
        "examples": examples,
    }
