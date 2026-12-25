import argparse
import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from evaluation.reviewed_v2.schemas import (
    ReviewDataError,
    load_events,
    load_records,
)
from evaluation.reviewed_v2.workflow import apply_review_events

from .integrity import packet_sha256, task_id_for
from .schemas import ReviewerPacket, ReviewerSubmission


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def import_submission(
    batch_path: Path,
    manifest_path: Path,
    packet_path: Path,
    submission_path: Path,
    event_log_path: Path,
) -> int:
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        raw_packet = json.loads(packet_path.read_text(encoding="utf-8"))
        raw_submission = json.loads(submission_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("Unable to read campaign, packet, or submission file.") from error

    packet = ReviewerPacket.model_validate(raw_packet)
    submission = ReviewerSubmission.model_validate(raw_submission)
    metadata = submission.metadata
    expected_batch_hash = _file_sha256(batch_path)
    packet_manifest_path = batch_path.parent / (
        f"{packet.metadata.packet_id}.packet-manifest.json"
    )
    try:
        packet_manifest = json.loads(
            packet_manifest_path.read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("Coordinator packet manifest is missing or invalid.") from error
    if manifest.get("review_mode") != "blind_two_pass":
        raise ValueError("Submission target is not a blind two-pass campaign.")
    if manifest.get("batch_sha256") != expected_batch_hash:
        raise ValueError("Campaign batch hash does not match its manifest.")
    if metadata.batch_id != manifest.get("batch_id"):
        raise ValueError("Submission batch ID does not match the campaign.")
    if metadata.batch_version != str(manifest.get("batch_version")):
        raise ValueError("Submission batch version does not match the campaign.")
    if metadata.batch_sha256 != expected_batch_hash:
        raise ValueError("Submission references a different campaign batch.")
    if metadata.packet_id != packet.metadata.packet_id:
        raise ValueError("Submission packet ID does not match the exported packet.")
    if metadata.packet_mode != packet.metadata.packet_mode:
        raise ValueError("Submission mode does not match the exported packet.")
    if metadata.reviewer_id != packet.metadata.reviewer_id:
        raise ValueError("Submission reviewer does not match the assigned reviewer.")
    if metadata.packet_sha256 != packet.metadata.packet_sha256:
        raise ValueError("Submission packet hash does not match the assigned packet.")
    if packet_sha256(raw_packet) != packet.metadata.packet_sha256:
        raise ValueError("Reviewer packet contents have changed since export.")
    if (
        packet_manifest.get("packet_id") != packet.metadata.packet_id
        or packet_manifest.get("packet_file") != packet_path.name
        or packet_manifest.get("packet_sha256") != packet.metadata.packet_sha256
        or packet_manifest.get("packet_mode") != packet.metadata.packet_mode
        or packet_manifest.get("packet_file_sha256") != _file_sha256(packet_path)
        or packet_manifest.get("batch_sha256") != expected_batch_hash
    ):
        raise ValueError("Reviewer packet does not match its coordinator manifest.")
    if metadata.batch_id != packet.metadata.batch_id:
        raise ValueError("Packet and submission batch IDs differ.")
    if metadata.batch_version != packet.metadata.batch_version:
        raise ValueError("Packet and submission batch versions differ.")
    if metadata.rubric_version != packet.metadata.rubric_version:
        raise ValueError("Submission rubric version does not match the packet.")
    if (
        metadata.catalog_sha256 != packet.metadata.catalog_sha256
        or metadata.catalog_sha256 != manifest.get("catalog_sha256")
    ):
        raise ValueError("Submission catalog fingerprint does not match the campaign.")
    if (
        metadata.rubric_sha256 != packet.metadata.rubric_sha256
        or metadata.rubric_sha256 != manifest.get("rubric_sha256")
    ):
        raise ValueError("Submission rubric fingerprint does not match the campaign.")

    expected_ids = {example.id for example in packet.examples}
    task_id_map = manifest.get("task_id_map")
    if not isinstance(task_id_map, dict) or not expected_ids.issubset(task_id_map):
        raise ValueError("Campaign manifest does not map every blinded task ID.")
    batch_record_ids = {record.id for record in load_records(batch_path)}
    if set(task_id_map.values()) != batch_record_ids or len(task_id_map) != len(batch_record_ids):
        raise ValueError("Campaign task map does not bijectively cover the source batch.")
    if any(
        task_id_for(metadata.batch_id, example_id) != task_id
        for task_id, example_id in task_id_map.items()
    ):
        raise ValueError("Campaign task IDs do not match the batch ID mapping.")
    event_ids = [event.example_id for event in submission.events]
    if len(event_ids) != len(set(event_ids)) or set(event_ids) != expected_ids:
        raise ValueError("Submission must contain exactly one judgment for every packet example.")
    for event in submission.events:
        expected_event_type = (
            "judgment_submitted"
            if metadata.packet_mode == "first_pass"
            else "adjudication_submitted"
        )
        if event.event_type != expected_event_type:
            raise ValueError(
                f"{metadata.packet_mode} packets require {expected_event_type} events."
            )
        if event.actor_id != metadata.reviewer_id or event.judgment is None:
            raise ValueError("Every event must be a judgment from the assigned reviewer.")
        if event.judgment.reviewer_id != metadata.reviewer_id:
            raise ValueError("Judgment reviewer ID does not match the assigned reviewer.")
        if event.judgment.reviewed_at != event.occurred_at:
            raise ValueError("Event and judgment timestamps must match.")
        if event.occurred_at > metadata.submitted_at:
            raise ValueError("Review timestamps cannot be later than submission time.")
        if set(event.judgment.reviewed_fields) != {
            "product_identity",
            "category",
            "term_relevance",
        }:
            raise ValueError("Every first-pass judgment must cover all review fields.")
        if event.batch_id != metadata.batch_id:
            raise ValueError("Event batch ID does not match its submission.")
        if event.batch_version != metadata.batch_version:
            raise ValueError("Event batch version does not match its submission.")
        if event.packet_id != metadata.packet_id:
            raise ValueError("Event packet ID does not match its submission.")
        if event.packet_sha256 != metadata.packet_sha256:
            raise ValueError("Event packet hash does not match its submission.")

    records = load_records(batch_path)
    if any(record.review_mode != "blind_two_pass" for record in records):
        raise ValueError("Campaign batch contains records outside blind two-pass mode.")
    existing_events = load_events(event_log_path) if event_log_path.exists() else []
    existing_ids = {event.event_id for event in existing_events}
    submitted_ids = [event.event_id for event in submission.events]
    if len(submitted_ids) != len(set(submitted_ids)) or existing_ids.intersection(submitted_ids):
        raise ReviewDataError("Submission contains duplicate event IDs.")

    previous_timestamp = max(
        (
            event.ingested_at or event.occurred_at
            for event in existing_events
        ),
        default=None,
    )
    ingest_time = datetime.now(timezone.utc)
    if previous_timestamp is not None and ingest_time <= previous_timestamp:
        ingest_time = previous_timestamp + timedelta(microseconds=1)
    bound_events = [
        event.model_copy(
            update={
                "example_id": task_id_map[event.example_id],
                "ingested_at": ingest_time + timedelta(microseconds=index),
                "batch_id": metadata.batch_id,
                "batch_version": metadata.batch_version,
                "packet_id": metadata.packet_id,
                "packet_sha256": metadata.packet_sha256,
                "task_id": event.example_id,
            }
        )
        for index, event in enumerate(submission.events)
    ]

    projected_records = [record.model_copy(deep=True) for record in records]
    apply_review_events(projected_records, [*existing_events, *bound_events])

    if not event_log_path.exists():
        raise FileNotFoundError(f"Campaign event log not found: {event_log_path}")
    event_log_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = "".join(
        json.dumps(
            event.model_dump(mode="json"),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n"
        for event in bound_events
    )
    with event_log_path.open("a", encoding="utf-8", newline="\n") as event_file:
        event_file.write(serialized)
        event_file.flush()
        os.fsync(event_file.fileno())
    return len(bound_events)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate and append a complete blind reviewer submission."
    )
    parser.add_argument("--batch", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--submission", type=Path, required=True)
    parser.add_argument("--events", type=Path, required=True)
    args = parser.parse_args()
    count = import_submission(
        args.batch,
        args.manifest,
        args.packet,
        args.submission,
        args.events,
    )
    print(f"Imported {count} independent judgments.")


if __name__ == "__main__":
    main()
