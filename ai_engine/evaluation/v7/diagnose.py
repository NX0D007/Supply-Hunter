"""Show how embeddings rank the development queries, without any threshold.

Run from ai_engine, after installing requirements-embeddings.txt:
    .\\.venv\\Scripts\\python.exe -m evaluation.v7.diagnose

Uses the development split only, so the held-out split stays a fair test.
"""

from app.services.knowledge_base import KnowledgeBaseService
from app.services.retrieval_embeddings import EmbeddingRetriever, load_model

from .dataset import BuyerQuery, load_queries
from .evaluate import DEFAULT_DATASET


def diagnose(queries: list[BuyerQuery], retriever: EmbeddingRetriever) -> list[dict]:
    rows = []
    for row in queries:
        if row.split != "development":
            continue
        ranking = retriever.rank(row.query)
        positions = [match.product_id for match in ranking]
        rows.append(
            {
                "query": row.query,
                "kind": row.kind,
                "closest": ranking[0].product_id,
                "similarity": ranking[0].similarity,
                # Position of the right product, starting at 1; None if there is none
                "position": positions.index(row.expected_product_id) + 1
                if row.expected_product_id
                else None,
            }
        )
    return rows


def main() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    queries = load_queries(DEFAULT_DATASET, knowledge_base)
    rows = diagnose(queries, EmbeddingRetriever(knowledge_base, load_model()))

    for kind in ("catalog", "trap", "unlisted"):
        print(f"\n{kind}")
        for row in sorted(
            (row for row in rows if row["kind"] == kind), key=lambda row: -row["similarity"]
        ):
            position = f"  right product: #{row['position']}" if row["position"] else ""
            print(f"  {row['similarity']:.2f}  {row['closest']}{position}  <- {row['query']}")

    positions = [row["position"] for row in rows if row["position"]]
    print()
    for size in (1, 3, 5):
        found = sum(position <= size for position in positions)
        print(f"right product in the first {size}: {found}/{len(positions)}")


if __name__ == "__main__":
    main()
