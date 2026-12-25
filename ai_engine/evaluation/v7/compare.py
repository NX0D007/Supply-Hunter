"""Compare the rules with embeddings on the buyer queries (evaluation v7).

Run from ai_engine, after installing requirements-embeddings.txt:
    .\\.venv\\Scripts\\python.exe -m evaluation.v7.compare --output evaluation\\v7\\results\\embeddings.json

The similarity threshold of each method is chosen on the development split.
"""

import argparse
import json
from importlib.metadata import version
from pathlib import Path

from app.services.knowledge_base import KnowledgeBaseService
from app.services.retrieval_embeddings import MODEL_NAME, EmbeddingRetriever, load_model

from .dataset import BuyerQuery, load_queries
from .evaluate import DEFAULT_DATASET, Predict, evaluate, rules_predictor


THRESHOLDS = [step / 100 for step in range(30, 100)]


def choose_threshold(queries: list[BuyerQuery], matches: dict[str, tuple[str, float]]) -> float:
    """Threshold with the most correct development answers; the strictest if tied."""
    development = [row for row in queries if row.split == "development"]

    def correct(threshold: float) -> int:
        return sum(
            _accept(matches[row.query], threshold) == row.expected_product_id for row in development
        )

    return max(THRESHOLDS, key=lambda threshold: (correct(threshold), threshold))


def _accept(match: tuple[str, float], threshold: float) -> str | None:
    product_id, similarity = match
    return product_id if similarity >= threshold else None


def compare(
    queries: list[BuyerQuery],
    knowledge_base: KnowledgeBaseService,
    retriever: EmbeddingRetriever,
) -> dict:
    rules = rules_predictor(knowledge_base)
    closest = {row.query: retriever.closest(row.query) for row in queries}
    embeddings = {query: (match.product_id, match.similarity) for query, match in closest.items()}

    # Combined: a rule match counts only if embeddings agree on the product, and
    # then needs a lower similarity than a match found by embeddings alone.
    agreed = {
        row.query: rules(row.query, row.language) == embeddings[row.query][0] for row in queries
    }
    alone = choose_threshold(queries, embeddings)
    boost = max(
        (step / 100 for step in range(0, 31, 5)),
        key=lambda value: (_development_correct(queries, embeddings, agreed, alone, value), -value),
    )

    def embeddings_only(query: str, language: str) -> str | None:
        return _accept(embeddings[query], alone)

    def combined(query: str, language: str) -> str | None:
        return _accept(embeddings[query], alone - boost if agreed[query] else alone)

    methods: dict[str, Predict] = {
        "rules_v4": rules,
        "embeddings": embeddings_only,
        "combined": combined,
    }
    return {
        "settings": {"threshold": alone, "threshold_reduction_when_rules_agree": boost},
        "methods": {name: evaluate(queries, predict) for name, predict in methods.items()},
    }


def _development_correct(
    queries: list[BuyerQuery],
    matches: dict[str, tuple[str, float]],
    agreed: dict[str, bool],
    threshold: float,
    boost: float,
) -> int:
    return sum(
        _accept(matches[row.query], threshold - boost if agreed[row.query] else threshold)
        == row.expected_product_id
        for row in queries
        if row.split == "development"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="also save the report as JSON")
    args = parser.parse_args()

    knowledge_base = KnowledgeBaseService.from_directory()
    queries = load_queries(DEFAULT_DATASET, knowledge_base)
    retriever = EmbeddingRetriever(knowledge_base, load_model())
    report = {
        "model": MODEL_NAME,
        "fastembed_version": version("fastembed"),
        **compare(queries, knowledge_base, retriever),
    }
    if args.output:
        with args.output.open("x", encoding="utf-8", newline="\n") as output:
            output.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")

    print("settings", report["settings"])
    for split in ("development", "held_out"):
        print(f"\n{split:<12} overall  catalog  trap   unlisted")
        for name, scores in report["methods"].items():
            cells = [scores[split][key] for key in ("overall", "catalog", "trap", "unlisted")]
            print(f"{name:<12} " + "    ".join(f"{cell['correct']}/{cell['total']}" for cell in cells))


if __name__ == "__main__":
    main()
