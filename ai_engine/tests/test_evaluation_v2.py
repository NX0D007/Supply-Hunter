import pytest

from app.services.knowledge_base import KnowledgeBaseService
from evaluation.dataset import load_examples
from evaluation.v2.evaluate import DEFAULT_DATASET, evaluate_examples
from evaluation.v2.metrics import calculate_ranking_metrics


def test_v2_precision_uses_fixed_k_denominator() -> None:
    metrics = calculate_ranking_metrics(
        [(["cotton", "linen"], ["cotton", "linen"])],
        k=5,
    )

    assert metrics["precision_at_5"] == 0.4
    assert metrics["recall_at_5"] == 1
    assert metrics["mean_reciprocal_rank"] == 1


def test_v2_mrr_uses_full_returned_ranking() -> None:
    metrics = calculate_ranking_metrics(
        [(["cotton"], ["one", "two", "three", "four", "five", "cotton"])],
        k=5,
    )

    assert metrics["precision_at_5"] == 0
    assert metrics["recall_at_5"] == 0
    assert metrics["mean_reciprocal_rank"] == 1 / 6


def test_v2_metric_keys_follow_selected_k() -> None:
    metrics = calculate_ranking_metrics([(["cotton"], ["cotton"])], k=3)

    assert metrics["precision_at_3"] == 1 / 3
    assert metrics["recall_at_3"] == 1
    assert "precision_at_5" not in metrics


def test_v2_excludes_empty_gold_and_deduplicates_predictions() -> None:
    metrics = calculate_ranking_metrics(
        [
            ([], ["extra"]),
            (["cotton"], ["cotton", "COTTON"]),
        ],
        k=5,
    )

    assert metrics["eligible_example_count"] == 1
    assert metrics["excluded_empty_relevant_term_examples"] == 1
    assert metrics["precision_at_5"] == 0.2
    assert metrics["recall_at_5"] == 1


def test_v2_baseline_report_has_fixed_k_precision() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    examples = load_examples(DEFAULT_DATASET, knowledge_base)

    report = evaluate_examples(examples, knowledge_base)

    assert report["evaluation"]["evaluation_version"] == "2"
    assert report["overall"]["precision_at_5"] == pytest.approx(7 / 75)
    assert report["overall"]["recall_at_5"] == 0.4
    assert report["overall"]["mean_reciprocal_rank"] == 0.4
    assert report["overall"]["product_matching_coverage"]["matched_expected_products"] == 17
    assert report["overall"]["unknown_product_handling"]["correctly_rejected_unknown_products"] == 40
