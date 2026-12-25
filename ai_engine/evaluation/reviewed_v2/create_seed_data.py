import argparse
import json
from pathlib import Path

from app.services.knowledge_base import KnowledgeBaseService
from evaluation.dataset import load_examples
from evaluation.reviewed_v1.schemas import load_review_queue
from evaluation.v3.evaluate import DEFAULT_CATALOG, DEFAULT_DATASET

from .seed_data import ReviewSeedRecord


REVIEWED_DIRECTORY = Path(__file__).resolve().parent
DEFAULT_OUTPUT = REVIEWED_DIRECTORY / "data" / "validation_seed.jsonl"


def create_seed_data(
    output_path: Path = DEFAULT_OUTPUT,
    source_dataset: Path = DEFAULT_DATASET,
    catalog_directory: Path = DEFAULT_CATALOG,
) -> Path:
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite review seed data: {output_path}")
    knowledge_base = KnowledgeBaseService.from_directory(catalog_directory)
    examples = load_examples(source_dataset, knowledge_base)
    queue_path = REVIEWED_DIRECTORY.parent / "reviewed_v1" / "data" / "review_queue.jsonl"
    seed_records = load_review_queue(queue_path)
    seeds = {record.id: record for record in seed_records}
    if set(seeds) != {example.id for example in examples}:
        raise ValueError("Source review queue does not match the frozen benchmark.")

    records = []
    for example in examples:
        seed = seeds[example.id].seed_labels
        if (
            seed.expected_category != example.expected_category
            or seed.expected_product_id != example.expected_product_id
            or seed.expected_relevant_terms != example.expected_relevant_terms
            or seed.known_irrelevant_terms != example.known_irrelevant_terms
        ):
            raise ValueError(f"Seed labels differ from frozen benchmark: {example.id}")
        records.append(
            ReviewSeedRecord(
                id=example.id,
                product_description=example.product_description,
                language=example.language,
                seed_labels=seed.model_dump(),
                challenge_tags=[],
            )
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x", encoding="utf-8", newline="\n") as file:
        for record in records:
            file.write(
                json.dumps(
                    record.model_dump(mode="json"),
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                + "\n"
            )
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Create versioned review seed data.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    args = parser.parse_args()
    output = create_seed_data(args.output, args.dataset, args.catalog)
    print(f"Created review seed dataset: {output}")


if __name__ == "__main__":
    main()
