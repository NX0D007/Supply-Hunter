import json
from pathlib import Path

from app.services.knowledge_base import KnowledgeBaseService
from evaluation.dataset import load_examples
from evaluation.v3.evaluate import DEFAULT_CATALOG, DEFAULT_DATASET

from .schemas import review_record_from_seed


REVIEWED_DIRECTORY = Path(__file__).resolve().parent
DEFAULT_OUTPUT = REVIEWED_DIRECTORY / "data" / "review_queue.jsonl"


def create_review_queue(
    source_dataset: Path = DEFAULT_DATASET,
    catalog_directory: Path = DEFAULT_CATALOG,
    output_path: Path = DEFAULT_OUTPUT,
) -> list[str]:
    knowledge_base = KnowledgeBaseService.from_directory(catalog_directory)
    examples = load_examples(source_dataset, knowledge_base)
    records = [review_record_from_seed(example) for example in examples]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "".join(
            json.dumps(
                record.model_dump(mode="json"),
                ensure_ascii=False,
                separators=(",", ":"),
            )
            + "\n"
            for record in records
        ),
        encoding="utf-8",
    )
    return [record.id for record in records]


def main() -> None:
    record_ids = create_review_queue()
    print(f"Created {len(record_ids)} pending review records at {DEFAULT_OUTPUT}")


if __name__ == "__main__":
    main()
