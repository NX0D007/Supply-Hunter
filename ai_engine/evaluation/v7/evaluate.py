"""Score a retriever on buyer-style queries (evaluation v7).

Run from ai_engine:
    .\\.venv\\Scripts\\python.exe -m evaluation.v7.evaluate

Tune only on the development split. Compare methods on the held-out split.
"""

import argparse
import json
from collections.abc import Callable
from pathlib import Path

from app.services.knowledge_base import KnowledgeBaseService
from app.services.retrieval_v4 import ProductRetrieverV4

from .dataset import BuyerQuery, load_queries


DIRECTORY = Path(__file__).resolve().parent
DEFAULT_DATASET = DIRECTORY / "data" / "buyer_queries.jsonl"

# Takes a query and its language, returns a product ID or None (no match)
Predict = Callable[[str, str], str | None]


def rules_predictor(knowledge_base: KnowledgeBaseService) -> Predict:
    retriever = ProductRetrieverV4(knowledge_base)

    def predict(query: str, language: str) -> str | None:
        result = retriever.retrieve(query, language)
        return result.product.product_id if result.product else None

    return predict


def _ratio(correct: int, total: int) -> dict:
    return {"correct": correct, "total": total, "rate": correct / total if total else None}


def _summary(rows: list[tuple[BuyerQuery, str | None]]) -> dict:
    def score(group: list[tuple[BuyerQuery, str | None]]) -> dict:
        return _ratio(sum(found == row.expected_product_id for row, found in group), len(group))

    return {
        "overall": score(rows),
        **{
            kind: score([pair for pair in rows if pair[0].kind == kind])
            for kind in ("catalog", "trap", "unlisted")
        },
        "by_language": {
            language: score([pair for pair in rows if pair[0].language == language])
            for language in ("fr", "en", "ar")
        },
    }


def evaluate(queries: list[BuyerQuery], predict: Predict) -> dict:
    rows = [(row, predict(row.query, row.language)) for row in queries]
    return {
        **{
            split: _summary([pair for pair in rows if pair[0].split == split])
            for split in ("development", "held_out")
        },
        # Held-out mistakes are counted but not listed, so nobody tunes on them
        "development_mistakes": [
            {"query": row.query, "expected": row.expected_product_id, "found": found}
            for row, found in rows
            if row.split == "development" and found != row.expected_product_id
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, help="also save the report as JSON")
    args = parser.parse_args()

    knowledge_base = KnowledgeBaseService.from_directory()
    queries = load_queries(args.dataset, knowledge_base)
    report = {"method": "rules_v4", **evaluate(queries, rules_predictor(knowledge_base))}
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8", newline="\n") as output:
            output.write(text)

    for split in ("development", "held_out"):
        print(split)
        for name in ("overall", "catalog", "trap", "unlisted"):
            result = report[split][name]
            print(f"  {name:<9} {result['correct']}/{result['total']}")


if __name__ == "__main__":
    main()
