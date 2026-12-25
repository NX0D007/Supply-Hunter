"""Let a Groq model choose the product, or "none" (evaluation v7).

Compares two ways to give it candidates:
- all_products: the 20 products of the catalog
- embeddings_first: only the 5 products closest to the query

Run from ai_engine, after installing requirements-embeddings.txt:
    $env:GROQ_API_KEY = "gsk_..."
    .\\.venv\\Scripts\\python.exe -m evaluation.v7.with_groq

This scores the development split and uses 8 Groq requests. When the method is
final, add --held-out to score the other queries once (12 requests).
"""

import argparse
import json
import os
import time
from pathlib import Path

from app.services.knowledge_base import KnowledgeBaseService
from app.services.product_selector import (
    MODEL,
    Candidate,
    Search,
    SelectorError,
    Send,
    groq_sender,
    select_products,
)
from app.services.retrieval_embeddings import MODEL_NAME, EmbeddingRetriever, load_model

from .dataset import BuyerQuery, load_queries
from .evaluate import DEFAULT_DATASET, evaluate


CANDIDATE_COUNT = 5
BATCH_SIZE = 10
# The free plan allows 8,000 tokens per minute, and a request uses about 3,000
DELAY_SECONDS = 25


def run_method(
    queries: list[BuyerQuery],
    candidates: dict[str, tuple[Candidate, ...]],
    send: Send,
    delay: float = DELAY_SECONDS,
) -> dict[str, str | None]:
    answers: dict[str, str | None] = {}
    for start in range(0, len(queries), BATCH_SIZE):
        batch = queries[start : start + BATCH_SIZE]
        searches = [Search(row.query, candidates[row.query]) for row in batch]
        chosen = select_products(searches, send)
        answers.update(zip((row.query for row in batch), chosen, strict=True))
        time.sleep(delay)
    return answers


def build_candidates(
    queries: list[BuyerQuery],
    knowledge_base: KnowledgeBaseService,
    retriever: EmbeddingRetriever,
) -> dict[str, dict[str, tuple[Candidate, ...]]]:
    catalog = {
        product.product_id: Candidate(product.product_id, product.canonical_name)
        for product in knowledge_base.products
    }
    return {
        "all_products": {row.query: tuple(catalog.values()) for row in queries},
        "embeddings_first": {
            row.query: tuple(
                catalog[match.product_id] for match in retriever.rank(row.query)[:CANDIDATE_COUNT]
            )
            for row in queries
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--held-out", action="store_true", help="score the final 60 queries")
    parser.add_argument("--output", type=Path, help="also save the report as JSON")
    args = parser.parse_args()

    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise SystemExit('Set your key first: $env:GROQ_API_KEY = "gsk_..."')

    split = "held_out" if args.held_out else "development"
    knowledge_base = KnowledgeBaseService.from_directory()
    queries = [
        row for row in load_queries(DEFAULT_DATASET, knowledge_base) if row.split == split
    ]
    candidates = build_candidates(
        queries, knowledge_base, EmbeddingRetriever(knowledge_base, load_model())
    )

    report = {"split": split, "groq_model": MODEL, "embedding_model": MODEL_NAME, "methods": {}}
    print(f"{split:<17} overall  catalog  trap   unlisted")
    for name, choices in candidates.items():
        try:
            answers = run_method(queries, choices, groq_sender(api_key))
        except SelectorError as error:
            raise SystemExit(f"{name}: {error}") from error
        result = evaluate(queries, lambda query, language: answers[query])
        report["methods"][name] = result[split]
        cells = [result[split][key] for key in ("overall", "catalog", "trap", "unlisted")]
        print(f"{name:<17} " + "    ".join(f"{cell['correct']}/{cell['total']}" for cell in cells))
        # Always empty for the held-out split, so nobody tunes on it
        for mistake in result["development_mistakes"]:
            print(f"    {mistake['query']}: {mistake['found']} instead of {mistake['expected']}")

    if args.output:
        with args.output.open("x", encoding="utf-8", newline="\n") as output:
            output.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
