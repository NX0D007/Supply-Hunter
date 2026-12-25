import json

import pytest

from app.services.knowledge_base import KnowledgeBaseService
from evaluation.dataset import load_examples
from evaluation.v3.evaluate import (
    DEFAULT_CATALOG,
    DEFAULT_DATASET,
    DEFAULT_V2_RESULTS,
    evaluate_comparison,
)
from evaluation.v3.metrics import calculate_variant_metrics


def test_v3_reproduces_legacy_results_and_reports_candidate_diagnostics() -> None:
    knowledge_base = KnowledgeBaseService.from_directory(DEFAULT_CATALOG)
    examples = load_examples(DEFAULT_DATASET, knowledge_base)
    frozen_v2 = json.loads(DEFAULT_V2_RESULTS.read_text(encoding="utf-8"))

    report = evaluate_comparison(
        examples,
        knowledge_base,
        frozen_v2,
        DEFAULT_DATASET,
        DEFAULT_CATALOG,
    )

    assert report["evaluation"]["evaluation_version"] == "3"
    assert report["legacy_exact"]["overall"]["precision_at_5"] == pytest.approx(
        frozen_v2["overall"]["precision_at_5"]
    )
    assert report["legacy_exact"]["overall"]["product_matching_coverage"] == (
        frozen_v2["overall"]["product_matching_coverage"]
    )
    assert report["candidate"]["overall"]["example_count"] == 100
    assert "false_accept_rate" in report["candidate"]["overall"]["unknown_product_handling"]
    assert len(report["candidate"]["examples"]) == 100


def test_v3_metrics_report_known_precision_and_unknown_false_accepts() -> None:
    knowledge_base = KnowledgeBaseService.from_directory(DEFAULT_CATALOG)
    examples = load_examples(DEFAULT_DATASET, knowledge_base)
    known = next(example for example in examples if example.expected_product_id)
    unknown = next(example for example in examples if example.expected_product_id is None)
    selected = [known, unknown]

    metrics = calculate_variant_metrics(
        selected,
        {known.id: [], unknown.id: []},
        {known.id: known.expected_product_id, unknown.id: "unexpected-product"},
        {
            known.id: known.expected_category,
            unknown.id: None,
        },
        {known.id: False, unknown.id: True},
        k=5,
    )

    assert metrics["product_matching_coverage"]["rate"] == 1
    assert metrics["known_product_match_precision"]["rate"] == 1
    assert metrics["unknown_product_handling"]["false_accepts"] == 1
    assert metrics["unknown_product_handling"]["false_accept_rate"] == 1
    assert metrics["ambiguous_match_count"] == 1


def test_v3_requires_the_frozen_v2_cutoff() -> None:
    knowledge_base = KnowledgeBaseService.from_directory(DEFAULT_CATALOG)
    examples = load_examples(DEFAULT_DATASET, knowledge_base)
    frozen_v2 = json.loads(DEFAULT_V2_RESULTS.read_text(encoding="utf-8"))

    with pytest.raises(ValueError, match="cutoff must match"):
        evaluate_comparison(
            examples,
            knowledge_base,
            frozen_v2,
            DEFAULT_DATASET,
            DEFAULT_CATALOG,
            k=3,
        )
