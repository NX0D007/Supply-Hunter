import json

import pytest

from app.services.knowledge_base import KnowledgeBaseService
from evaluation.v7.dataset import BuyerQuery, load_queries
from evaluation.v7.evaluate import DEFAULT_DATASET, DIRECTORY, evaluate, rules_predictor


@pytest.fixture(scope="module")
def knowledge_base() -> KnowledgeBaseService:
    return KnowledgeBaseService.from_directory()


@pytest.fixture(scope="module")
def queries(knowledge_base: KnowledgeBaseService) -> list[BuyerQuery]:
    return load_queries(DEFAULT_DATASET, knowledge_base)


def test_dataset_covers_every_product_in_three_languages(queries, knowledge_base) -> None:
    assert len(queries) == 100
    for product in knowledge_base.products:
        rows = [row for row in queries if row.expected_product_id == product.product_id]
        assert {row.language for row in rows} == {"fr", "en", "ar"}
        assert {row.split for row in rows} == {"development", "held_out"}


def test_perfect_and_empty_predictions(queries) -> None:
    answers = {row.query: row.expected_product_id for row in queries}
    perfect = evaluate(queries, lambda query, language: answers[query])
    assert perfect["held_out"]["overall"] == {"correct": 60, "total": 60, "rate": 1.0}
    assert perfect["development_mistakes"] == []

    nothing = evaluate(queries, lambda query, language: None)
    assert nothing["held_out"]["catalog"]["correct"] == 0
    assert nothing["held_out"]["trap"]["rate"] == 1.0


def test_saved_rules_report_is_reproducible(queries, knowledge_base) -> None:
    saved = json.loads((DIRECTORY / "results" / "rules_v4.json").read_text(encoding="utf-8"))
    assert {"method": "rules_v4", **evaluate(queries, rules_predictor(knowledge_base))} == saved


def test_rejects_a_trap_with_an_expected_product() -> None:
    with pytest.raises(ValueError, match="only catalog queries"):
        BuyerQuery(
            id="trap-fr-99", query="canne à sucre", language="fr", kind="trap",
            expected_product_id="food-agriculture-sugar", split="held_out",
            authorship_method="ai_generated", human_reviewed=False,
        )
