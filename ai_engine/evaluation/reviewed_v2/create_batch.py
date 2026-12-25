import argparse
import hashlib
import json
from pathlib import Path

from app.services.knowledge_base import KnowledgeBaseService
from evaluation.dataset import load_examples
from evaluation.v3.evaluate import DEFAULT_CATALOG, DEFAULT_DATASET

from .schemas import ReviewRecord
from .seed_data import ReviewSeedRecord, load_seed_data


REVIEWED_DIRECTORY = Path(__file__).resolve().parent
DEFAULT_OUTPUT = REVIEWED_DIRECTORY / "batches" / "review_batch_001.jsonl"
DEFAULT_SEED_DATA = REVIEWED_DIRECTORY / "data" / "validation_seed.jsonl"


def _sha256_files(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda item: item.name):
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def create_review_batch(
    output_path: Path = DEFAULT_OUTPUT,
    source_dataset: Path = DEFAULT_DATASET,
    catalog_directory: Path = DEFAULT_CATALOG,
    seed_data_path: Path = DEFAULT_SEED_DATA,
) -> tuple[Path, Path, Path]:
    events_path = output_path.with_name(f"{output_path.stem}.events.jsonl")
    manifest_path = output_path.with_name(f"{output_path.stem}.manifest.json")
    existing = [path for path in (output_path, events_path, manifest_path) if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite review batch artifacts: "
            + ", ".join(str(path) for path in existing)
        )

    knowledge_base = KnowledgeBaseService.from_directory(catalog_directory)
    examples = load_examples(source_dataset, knowledge_base)
    seed_records = load_seed_data(seed_data_path)
    seeds_by_id = {record.id: record for record in seed_records}
    if not {example.id for example in examples}.issubset(seeds_by_id):
        raise ValueError("Review seed data is missing examples from the frozen benchmark.")

    records: list[ReviewRecord] = []
    frozen_examples = {example.id: example for example in examples}
    for seed_record in seed_records:
        example = frozen_examples.get(seed_record.id)
        if example is not None and (
            seed_record.seed_labels.expected_category != example.expected_category
            or seed_record.seed_labels.expected_product_id
            != example.expected_product_id
            or seed_record.seed_labels.expected_relevant_terms
            != example.expected_relevant_terms
            or seed_record.seed_labels.known_irrelevant_terms
            != example.known_irrelevant_terms
        ):
            raise ValueError(f"Seed labels differ from frozen source: {seed_record.id}")
        records.append(
            ReviewRecord(
                id=seed_record.id,
                product_description=seed_record.product_description,
                language=seed_record.language,
                locale=seed_record.locale,
                seed_labels=seed_record.seed_labels,
                review_status="pending",
                challenge_tags=seed_record.challenge_tags,
                evaluation_split=seed_record.evaluation_split,
            )
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with output_path.open("x", encoding="utf-8", newline="\n") as batch_file:
            for record in records:
                batch_file.write(
                    json.dumps(
                        record.model_dump(mode="json"),
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )
                    + "\n"
                )
        with events_path.open("x", encoding="utf-8", newline="\n"):
            pass
        manifest = {
            "schema_version": 2,
            "dataset_sha256": _sha256_files([source_dataset]),
            "catalog_snapshot_sha256": _sha256_files(
                list(catalog_directory.glob("*.json"))
            ),
            "seed_data_sha256": _sha256_files([seed_data_path]),
            "frozen_benchmark_example_count": len(examples),
            "record_count": len(records),
            "event_log": events_path.name,
        }
        with manifest_path.open("x", encoding="utf-8", newline="\n") as manifest_file:
            manifest_file.write(json.dumps(manifest, indent=2) + "\n")
    except OSError:
        for path in (output_path, events_path, manifest_path):
            if path.exists() and path.stat().st_size == 0:
                path.unlink()
        raise
    return output_path, events_path, manifest_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an immutable review batch.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--seed-data", type=Path, default=DEFAULT_SEED_DATA)
    args = parser.parse_args()
    batch, events, manifest = create_review_batch(
        args.output,
        args.dataset,
        args.catalog,
        args.seed_data,
    )
    print(f"Review batch: {batch}")
    print(f"Append-only event log: {events}")
    print(f"Manifest: {manifest}")


if __name__ == "__main__":
    main()
