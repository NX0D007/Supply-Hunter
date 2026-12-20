import json
from collections import Counter

import pytest

from app.services.knowledge_base import KnowledgeBaseService
from evaluation.dataset import EvaluationDatasetError, EvaluationExample, load_examples
from evaluation.evaluate import DEFAULT_DATASET, evaluate_examples
from evaluation.metrics import calculate_ranking_metrics


def test_perfect_retrieval_metrics() -> None:
    metrics = calculate_ranking_metrics(
        [(["cotton", "linen"], ["cotton", "linen"])],
        k=5,
    )

    assert metrics["precision_at_k"] == 1
    assert metrics["recall_at_k"] == 1
    assert metrics["mean_reciprocal_rank"] == 1


def test_partial_retrieval_metrics() -> None:
    metrics = calculate_ranking_metrics(
        [(["cotton", "linen"], ["unrelated", "cotton"])],
        k=5,
    )

    assert metrics["precision_at_k"] == 0.5
    assert metrics["recall_at_k"] == 0.5
    assert metrics["mean_reciprocal_rank"] == 0.5


def test_no_relevant_results_scores_zero() -> None:
    metrics = calculate_ranking_metrics([(["cotton"], [])], k=5)

    assert metrics["precision_at_k"] == 0
    assert metrics["recall_at_k"] == 0
    assert metrics["mean_reciprocal_rank"] == 0


def test_empty_expected_terms_are_excluded_explicitly() -> None:
    metrics = calculate_ranking_metrics([([], ["some term"])], k=5)

    assert metrics["eligible_example_count"] == 0
    assert metrics["precision_at_k"] is None
    assert metrics["recall_at_k"] is None
    assert metrics["mean_reciprocal_rank"] is None


def test_duplicate_predictions_are_deduplicated_before_ranking() -> None:
    metrics = calculate_ranking_metrics(
        [(["cotton"], ["cotton", "COTTON", "linen"])],
        k=5,
    )

    assert metrics["precision_at_k"] == 0.5
    assert metrics["recall_at_k"] == 1
    assert metrics["mean_reciprocal_rank"] == 1


def test_ranking_metrics_ignore_relevant_predictions_beyond_k() -> None:
    metrics = calculate_ranking_metrics(
        [(["cotton"], ["one", "two", "three", "four", "five", "cotton"])],
        k=5,
    )

    assert metrics["precision_at_k"] == 0
    assert metrics["recall_at_k"] == 0
    assert metrics["mean_reciprocal_rank"] == 0


def test_evaluation_dataset_rejects_duplicate_ids(tmp_path) -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    example = {
        "id": "test-example",
        "product_description": "cotton",
        "language": "en",
        "expected_category": "Textiles",
        "expected_product_id": "textiles-cotton",
        "expected_relevant_terms": ["lint (cotton)"],
        "known_irrelevant_terms": [],
        "authorship_method": "manually_authored",
        "domain_reviewed": False,
        "reviewer": None,
    }
    dataset_path = tmp_path / "duplicate.jsonl"
    dataset_path.write_text(
        "\n".join(json.dumps(example) for _ in range(2)),
        encoding="utf-8",
    )

    with pytest.raises(EvaluationDatasetError, match="Duplicate"):
        load_examples(dataset_path, knowledge_base)


def test_evaluation_dataset_rejects_unreviewed_claim(tmp_path) -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    example = {
        "id": "bad-review-claim",
        "product_description": "cotton",
        "language": "en",
        "expected_category": "Textiles",
        "expected_product_id": "textiles-cotton",
        "expected_relevant_terms": ["lint (cotton)"],
        "known_irrelevant_terms": [],
        "authorship_method": "manually_authored",
        "domain_reviewed": True,
        "reviewer": None,
    }
    dataset_path = tmp_path / "bad-review.jsonl"
    dataset_path.write_text(json.dumps(example), encoding="utf-8")

    with pytest.raises(EvaluationDatasetError, match="reviewer is required"):
        load_examples(dataset_path, knowledge_base)


def test_benchmark_has_100_unreviewed_examples_across_languages_and_categories() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    examples = load_examples(DEFAULT_DATASET, knowledge_base)
    language_counts = Counter(example.language for example in examples)
    category_counts = Counter(
        example.expected_category or "outside_seed_taxonomy" for example in examples
    )

    assert len(examples) == 100
    assert language_counts == {"en": 50, "fr": 50}
    assert category_counts == {
        "Textiles": 15,
        "Electronics": 15,
        "Food and agriculture": 15,
        "Packaging": 15,
        "Chemicals": 15,
        "Industrial equipment": 15,
        "outside_seed_taxonomy": 10,
    }
    assert all(not example.domain_reviewed for example in examples)


def test_evaluation_dataset_rejects_unknown_expected_product_id(tmp_path) -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    example = {
        "id": "unknown-reference",
        "product_description": "cotton",
        "language": "en",
        "expected_category": "Textiles",
        "expected_product_id": "unlisted-cotton",
        "expected_relevant_terms": ["lint (cotton)"],
        "known_irrelevant_terms": [],
        "authorship_method": "manually_authored",
        "domain_reviewed": False,
        "reviewer": None,
    }
    dataset_path = tmp_path / "unknown-reference.jsonl"
    dataset_path.write_text(json.dumps(example), encoding="utf-8")

    with pytest.raises(EvaluationDatasetError, match="Unknown expected product ID"):
        load_examples(dataset_path, knowledge_base)


def test_unknown_product_is_counted_as_correctly_rejected() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    example = EvaluationExample(
        id="unknown-product",
        product_description="unlisted alloy",
        language="en",
        expected_category=None,
        expected_product_id=None,
        expected_relevant_terms=[],
        known_irrelevant_terms=[],
        authorship_method="manually_authored",
        domain_reviewed=False,
    )

    report = evaluate_examples([example], knowledge_base)

    assert report["overall"]["unknown_product_handling"] == {
        "correctly_rejected_unknown_products": 1,
        "unknown_product_examples": 1,
        "rate": 1,
    }
    assert report["overall"]["excluded_empty_relevant_term_examples"] == 1
