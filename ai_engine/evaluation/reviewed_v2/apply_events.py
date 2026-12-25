import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from .schemas import (
    ReviewDataError,
    ReviewEvent,
    ReviewRecord,
    load_events,
    load_records,
)
from .workflow import apply_review_events


def _validate_campaign_binding(
    batch_path: Path,
    records: list[ReviewRecord],
    event: ReviewEvent,
) -> None:
    if not any(record.review_mode == "blind_two_pass" for record in records):
        return
    manifest_path = batch_path.with_name(f"{batch_path.stem}.manifest.json")
    try:
        manifest: dict[str, Any] = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ReviewDataError("Blind campaign manifest is missing or invalid.") from error
    if manifest.get("batch_sha256") != hashlib.sha256(batch_path.read_bytes()).hexdigest():
        raise ReviewDataError("Blind campaign batch hash does not match its manifest.")
    packet_manifest_path = batch_path.parent / (
        f"{event.packet_id}.packet-manifest.json"
        if event.packet_id is not None
        else ""
    )
    try:
        packet_manifest: dict[str, Any] = json.loads(
            packet_manifest_path.read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError) as error:
        raise ReviewDataError("Blind campaign packet manifest is missing or invalid.") from error
    packet_file_name = packet_manifest.get("packet_file")
    if not isinstance(packet_file_name, str) or Path(packet_file_name).name != packet_file_name:
        raise ReviewDataError("Blind campaign packet manifest has an invalid packet path.")
    packet_path = batch_path.parent / packet_file_name
    if (
        packet_manifest.get("batch_id") != manifest.get("batch_id")
        or packet_manifest.get("batch_version") != str(manifest.get("batch_version"))
        or packet_manifest.get("batch_sha256") != manifest.get("batch_sha256")
        or packet_manifest.get("packet_sha256") != event.packet_sha256
        or packet_manifest.get("packet_id") != event.packet_id
        or (
            event.event_type == "adjudication_submitted"
            and packet_manifest.get("packet_mode") != "adjudication"
        )
        or packet_manifest.get("packet_file_sha256")
        != hashlib.sha256(packet_path.read_bytes()).hexdigest()
    ):
        raise ReviewDataError("Blind campaign event does not match its packet manifest.")
    if (
        event.batch_id != manifest.get("batch_id")
        or event.batch_version != str(manifest.get("batch_version"))
        or event.packet_id is None
        or event.packet_sha256 is None
    ):
        raise ReviewDataError("Blind campaign events must bind to the campaign and packet.")


def append_review_event(
    batch_path: Path,
    event_log_path: Path,
    event: ReviewEvent,
) -> None:
    records = load_records(batch_path)
    _validate_campaign_binding(batch_path, records, event)
    existing_events = load_events(event_log_path) if event_log_path.exists() else []
    if any(item.event_id == event.event_id for item in existing_events):
        raise ValueError(f"Duplicate review event ID: {event.event_id}")

    projected_records = [
        record.model_copy(deep=True)
        for record in records
    ]
    apply_review_events(projected_records, [*existing_events, event])

    event_log_path.parent.mkdir(parents=True, exist_ok=True)
    mode = "a" if event_log_path.exists() else "x"
    with event_log_path.open(mode, encoding="utf-8", newline="\n") as event_file:
        event_file.write(
            json.dumps(
                event.model_dump(mode="json"),
                ensure_ascii=False,
                separators=(",", ":"),
            )
            + "\n"
        )
        event_file.flush()
        os.fsync(event_file.fileno())


def build_review_snapshot(
    batch_path: Path,
    event_log_path: Path,
    output_path: Path,
) -> Path:
    manifest_path = output_path.with_name(f"{output_path.stem}.manifest.json")
    if output_path.exists() or manifest_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite review snapshot or manifest for {output_path}"
        )
    records = load_records(batch_path)
    events = load_events(event_log_path)
    reviewed = apply_review_events(records, events)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x", encoding="utf-8", newline="\n") as snapshot:
        for record in reviewed:
            snapshot.write(
                json.dumps(
                    record.model_dump(mode="json"),
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                + "\n"
            )
    manifest = {
        "schema_version": 2,
        "batch_sha256": hashlib.sha256(batch_path.read_bytes()).hexdigest(),
        "event_log_sha256": hashlib.sha256(event_log_path.read_bytes()).hexdigest(),
        "review_snapshot_sha256": hashlib.sha256(output_path.read_bytes()).hexdigest(),
        "record_count": len(reviewed),
        "review_status_counts": {
            status: sum(record.review_status == status for record in reviewed)
            for status in ("pending", "in_review", "reviewed", "disputed", "adjudicated")
        },
    }
    with manifest_path.open("x", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(manifest, indent=2) + "\n")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build a new immutable review snapshot from a batch and event log."
    )
    parser.add_argument("--batch", type=Path, required=True)
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = build_review_snapshot(args.batch, args.events, args.output)
    print(f"Review snapshot written to {output}")


if __name__ == "__main__":
    main()
