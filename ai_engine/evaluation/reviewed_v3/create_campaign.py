import argparse
import hashlib
import json
import re
from pathlib import Path
from evaluation.reviewed_v2.schemas import ReviewRecord, load_records

from .integrity import json_directory_sha256, task_id_for


REVIEWED_V3_DIRECTORY = Path(__file__).resolve().parent
REVIEWED_V2_DIRECTORY = REVIEWED_V3_DIRECTORY.parent / "reviewed_v2"
EVALUATION_DIRECTORY = REVIEWED_V3_DIRECTORY.parent
DEFAULT_CATALOG = EVALUATION_DIRECTORY / "fixtures" / "v2_catalog_snapshot"
DEFAULT_RUBRIC = REVIEWED_V3_DIRECTORY / "data" / "rubric.json"
DEFAULT_SOURCE_BATCH = (
    REVIEWED_V2_DIRECTORY / "batches" / "review_batch_002.jsonl"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create_campaign(
    campaign_id: str,
    split_map_path: Path,
    source_batch_path: Path = DEFAULT_SOURCE_BATCH,
    output_directory: Path | None = None,
    catalog_directory: Path = DEFAULT_CATALOG,
    rubric_path: Path = DEFAULT_RUBRIC,
) -> tuple[Path, Path, Path]:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", campaign_id):
        raise ValueError("campaign_id must contain lowercase letters, digits, '_' or '-'.")

    source_records = load_records(source_batch_path)
    if any(record.review_status != "pending" for record in source_records):
        raise ValueError("A campaign must be created from a pending source batch.")

    try:
        split_map = json.loads(split_map_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Unable to read split map: {split_map_path}") from error
    allowed_splits = {"development", "held_out", "challenge"}
    if not isinstance(split_map, dict) or any(
        not isinstance(value, str) or value not in allowed_splits
        for value in split_map.values()
    ):
        raise ValueError(
            "Split map must be a JSON object mapping every example ID to "
            "development, held_out, or challenge."
        )
    expected_ids = {record.id for record in source_records}
    if set(split_map) != expected_ids:
        missing = sorted(expected_ids - set(split_map))
        unknown = sorted(set(split_map) - expected_ids)
        raise ValueError(
            f"Split map must cover the batch exactly; missing={missing}, unknown={unknown}"
        )

    output_directory = output_directory or (
        REVIEWED_V3_DIRECTORY / "batches" / campaign_id
    )
    batch_path = output_directory / "review_batch.jsonl"
    event_path = output_directory / "review_batch.events.jsonl"
    manifest_path = output_directory / "review_batch.manifest.json"
    existing = [path for path in (batch_path, event_path, manifest_path) if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite campaign artifacts: "
            + ", ".join(str(path) for path in existing)
        )

    records = [
        record.model_copy(
            update={
                "review_mode": "blind_two_pass",
                "evaluation_split": split_map[record.id],
            }
        )
        for record in source_records
    ]
    output_directory.mkdir(parents=True, exist_ok=True)
    with batch_path.open("x", encoding="utf-8", newline="\n") as batch_file:
        for record in records:
            batch_file.write(
                json.dumps(
                    record.model_dump(mode="json"),
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                + "\n"
            )
    with event_path.open("x", encoding="utf-8", newline="\n"):
        pass

    manifest = {
        "schema_version": 1,
        "batch_id": campaign_id,
        "batch_version": "1",
        "review_mode": "blind_two_pass",
        "source_batch_sha256": _sha256(source_batch_path),
        "split_map_sha256": _sha256(split_map_path),
        "catalog_sha256": json_directory_sha256(catalog_directory),
        "rubric_sha256": _sha256(rubric_path),
        "batch_sha256": _sha256(batch_path),
        "record_count": len(records),
        "event_log": event_path.name,
        "task_id_map": {
            task_id_for(campaign_id, record.id): record.id
            for record in records
        },
    }
    with manifest_path.open("x", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(manifest, indent=2) + "\n")
    return batch_path, event_path, manifest_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create an immutable blinded review campaign."
    )
    parser.add_argument("--campaign-id", required=True)
    parser.add_argument("--source-batch", type=Path, default=DEFAULT_SOURCE_BATCH)
    parser.add_argument("--split-map", type=Path, required=True)
    parser.add_argument("--output-directory", type=Path)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--rubric", type=Path, default=DEFAULT_RUBRIC)
    args = parser.parse_args()
    batch, events, manifest = create_campaign(
        args.campaign_id,
        args.split_map,
        args.source_batch,
        args.output_directory,
        args.catalog,
        args.rubric,
    )
    print(f"Blind campaign batch: {batch}")
    print(f"Append-only event log: {events}")
    print(f"Manifest: {manifest}")


if __name__ == "__main__":
    main()
