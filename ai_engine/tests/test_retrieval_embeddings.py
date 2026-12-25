import pytest

from app.services.knowledge_base import KnowledgeBaseService
from app.services.retrieval_embeddings import EmbeddingRetriever
from evaluation.v7.compare import choose_threshold, compare
from evaluation.v7.dataset import load_queries
from evaluation.v7.diagnose import diagnose
from evaluation.v7.evaluate import DEFAULT_DATASET


# A tiny stand-in for the model: one direction per meaning
MEANINGS = {"jute": (1, 0, 0), "burlap roll": (0.9, 0.1, 0), "honey": (0, 1, 0)}


def fake_embed(texts: list[str]) -> list[tuple[float, float, float]]:
    return [MEANINGS.get(text, (0, 0, 1)) for text in texts]


@pytest.fixture(scope="module")
def knowledge_base() -> KnowledgeBaseService:
    return KnowledgeBaseService.from_directory()


def test_finds_a_product_by_meaning(knowledge_base) -> None:
    match = EmbeddingRetriever(knowledge_base, fake_embed).closest("burlap roll")
    assert match.product_id == "textiles-jute"
    assert match.matched_term == "jute"
    assert match.similarity == pytest.approx(0.9939, abs=1e-4)


def test_rejects_an_empty_vector(knowledge_base) -> None:
    with pytest.raises(ValueError, match="empty vector"):
        EmbeddingRetriever(knowledge_base, lambda texts: [(0.0, 0.0)] * len(texts))


def test_threshold_uses_only_the_development_split(knowledge_base) -> None:
    queries = load_queries(DEFAULT_DATASET, knowledge_base)
    # Right answers score 0.80 and the others 0.50; held-out scores are misleading
    matches = {
        row.query: (row.expected_product_id or "textiles-jute", 0.80 if row.expected_product_id else 0.50)
        if row.split == "development"
        else ("textiles-jute", 0.99)
        for row in queries
    }
    assert choose_threshold(queries, matches) == 0.80


def test_compare_reports_the_three_methods(knowledge_base) -> None:
    queries = load_queries(DEFAULT_DATASET, knowledge_base)
    report = compare(queries, knowledge_base, EmbeddingRetriever(knowledge_base, fake_embed))
    assert list(report["methods"]) == ["rules_v4", "embeddings", "combined"]
    assert report["methods"]["rules_v4"]["held_out"]["overall"]["correct"] == 25


def test_ranks_every_product_once(knowledge_base) -> None:
    ranking = EmbeddingRetriever(knowledge_base, fake_embed).rank("burlap roll")
    assert len({match.product_id for match in ranking}) == len(ranking) == 20
    assert ranking[0].product_id == "textiles-jute"


def test_diagnosis_uses_only_the_development_split(knowledge_base) -> None:
    queries = load_queries(DEFAULT_DATASET, knowledge_base)
    rows = diagnose(queries, EmbeddingRetriever(knowledge_base, fake_embed))
    assert {row["query"] for row in rows} == {
        row.query for row in queries if row.split == "development"
    }
    assert all((row["position"] is not None) == (row["kind"] == "catalog") for row in rows)
