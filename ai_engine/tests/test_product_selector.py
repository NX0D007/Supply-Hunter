import json

import httpx
import pytest

from app.services import product_selector
from app.services.knowledge_base import KnowledgeBaseService
from app.services.product_selector import (
    Candidate,
    Search,
    SelectorError,
    groq_sender,
    select_products,
)
from app.services.retrieval_embeddings import EmbeddingRetriever
from evaluation.v7.dataset import load_queries
from evaluation.v7.evaluate import DEFAULT_DATASET
from evaluation.v7.with_groq import build_candidates, run_method


JUTE = Candidate("textiles-jute", "jute")
WOOL = Candidate("textiles-wool", "wool")
SEARCHES = [Search("sac en jute brut", (JUTE,)), Search("laine", (WOOL, JUTE))]


def answers(*pairs: tuple[int, str]):
    return lambda body: {"answers": [{"number": n, "product_id": p} for n, p in pairs]}


def test_returns_answers_in_order() -> None:
    send = answers((2, "textiles-wool"), (1, "none"))
    assert select_products(SEARCHES, send) == [None, "textiles-wool"]


def test_refuses_a_product_that_was_not_a_candidate() -> None:
    send = answers((1, "textiles-wool"), (2, "none"))
    assert select_products(SEARCHES, send) == [None, None]


@pytest.mark.parametrize("pairs", [((1, "none"),), ((1, "none"), (1, "none")), ((1, "none"), (3, "none"))])
def test_rejects_missing_or_repeated_answers(pairs) -> None:
    with pytest.raises(SelectorError, match="exactly one answer"):
        select_products(SEARCHES, answers(*pairs))


def test_waits_and_retries_when_groq_is_busy(monkeypatch) -> None:
    content = json.dumps({"answers": []})
    replies = [
        httpx.Response(429, headers={"retry-after": "2"}),
        httpx.Response(200, json={"choices": [{"message": {"content": content}}]}),
    ]
    waits: list[float] = []
    monkeypatch.setattr(product_selector.httpx, "post", lambda *args, **kwargs: replies.pop(0))
    monkeypatch.setattr(product_selector.time, "sleep", waits.append)
    assert groq_sender("key")({}) == {"answers": []}
    assert waits == [3.0]


def test_refused_key_is_reported(monkeypatch) -> None:
    monkeypatch.setattr(
        product_selector.httpx, "post", lambda *args, **kwargs: httpx.Response(401)
    )
    with pytest.raises(SelectorError, match="refused the key"):
        groq_sender("key")({})


def test_evaluation_sends_each_query_once_without_its_label() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    queries = [
        row for row in load_queries(DEFAULT_DATASET, knowledge_base) if row.split == "development"
    ]
    retriever = EmbeddingRetriever(knowledge_base, lambda texts: [(1.0, len(t)) for t in texts])
    candidates = build_candidates(queries, knowledge_base, retriever)
    assert {len(items) for items in candidates["all_products"].values()} == {20}
    assert {len(items) for items in candidates["embeddings_first"].values()} == {5}

    sent = []

    def send(body: dict) -> dict:
        question = json.loads(body["messages"][1]["content"])
        sent.extend(question)
        return {"answers": [{"number": item["number"], "product_id": "none"} for item in question]}

    result = run_method(queries, candidates["all_products"], send, delay=0)
    assert result == {row.query: None for row in queries}
    assert [item["search"] for item in sent] == [row.query for row in queries]
    assert {frozenset(item) for item in sent} == {frozenset({"number", "search", "candidates"})}
