import json
from datetime import datetime, timedelta, timezone

import pytest

from evaluation.reviewed_v2.apply_events import append_review_event, build_review_snapshot
from evaluation.reviewed_v2.create_batch import create_review_batch
from evaluation.reviewed_v2.schemas import LabelDecision, ReviewEvent, load_records
from evaluation.reviewed_v3.create_campaign import create_campaign
from evaluation.reviewed_v3.create_split_template import create_split_template
from evaluation.reviewed_v3.export_packet import export_packet
from evaluation.reviewed_v3.import_submission import import_submission
from evaluation.reviewed_v3.schemas import ReviewerSubmission


def _campaign(tmp_path):
    source_batch, _, _ = create_review_batch(output_path=tmp_path / "source.jsonl")
    source_records = load_records(source_batch)
    split_map_path = tmp_path / "split-map.json"
    split_map_path.write_text(
        json.dumps({record.id: "development" for record in source_records}),
        encoding="utf-8",
    )
    campaign_dir = tmp_path / "campaign"
    batch, events, manifest = create_campaign(
        "pilot-001",
        split_map_path,
        source_batch_path=source_batch,
        output_directory=campaign_dir,
    )
    return batch, events, manifest, campaign_dir


def _export(batch, manifest, campaign_dir, reviewer_id):
    return export_packet(
        batch,
        manifest,
        reviewer_id,
        campaign_dir / f"{reviewer_id}.packet.json",
    )


def _make_submission(
    packet_path,
    reviewer_id,
    uncertain_first=False,
    packet_mode="first_pass",
):
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    metadata = packet["metadata"]
    submitted_at = datetime.now(timezone.utc)
    events = []
    for index, example in enumerate(packet["examples"]):
        reviewed_at = submitted_at + timedelta(microseconds=index)
        language = example["language"]
        event = {
            "event_id": f"evt-{reviewer_id}-{index}",
            "example_id": example["id"],
            "occurred_at": reviewed_at.isoformat(),
            "actor_id": reviewer_id,
            "batch_id": metadata["batch_id"],
            "batch_version": metadata["batch_version"],
            "packet_id": metadata["packet_id"],
            "packet_sha256": metadata["packet_sha256"],
            "event_type": (
                "judgment_submitted"
                if packet_mode == "first_pass"
                else "adjudication_submitted"
            ),
            "judgment": {
                "reviewer_id": reviewer_id,
                "reviewed_at": reviewed_at.isoformat(),
                "reviewer_languages": [language],
                "domain_expertise": "B2B sourcing review",
                "reviewed_fields": [
                    "product_identity",
                    "category",
                    "term_relevance",
                ],
                "expected_product_id": None,
                "expected_category": None,
                "should_abstain": True,
                "term_judgments": (
                    [
                        {
                            "term": "ambiguous term",
                            "language": language,
                            "relevance": "uncertain",
                            "rationale": "The intended product scope is unclear.",
                        }
                    ]
                    if uncertain_first and index == 0
                    else []
                ),
                "rationale": "The query was independently assessed against the catalog.",
                "evidence_references": ["review-session-001"],
            },
        }
        events.append(event)
    submission = {
        "metadata": {
            "packet_id": metadata["packet_id"],
            "packet_mode": packet_mode,
            "reviewer_id": reviewer_id,
            "batch_id": metadata["batch_id"],
            "batch_version": metadata["batch_version"],
            "batch_sha256": metadata["batch_sha256"],
            "packet_sha256": metadata["packet_sha256"],
            "catalog_sha256": metadata["catalog_sha256"],
            "rubric_sha256": metadata["rubric_sha256"],
            "rubric_version": metadata["rubric_version"],
            "submitted_at": (submitted_at + timedelta(seconds=1)).isoformat(),
        },
        "events": events,
    }
    return ReviewerSubmission.model_validate(submission)


def _write_submission(path, submission):
    path.write_text(
        json.dumps(submission.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def test_campaign_packet_is_blind_bound_and_create_only(tmp_path) -> None:
    batch, _, manifest, campaign_dir = _campaign(tmp_path)
    manifest_data = json.loads(manifest.read_text(encoding="utf-8"))
    packet_path = _export(batch, manifest, campaign_dir, "reviewer-one")
    packet_raw = packet_path.read_text(encoding="utf-8")
    packet = json.loads(packet_raw)

    assert "seed_labels" not in packet_raw
    assert "expected_product_id" not in packet_raw
    assert "challenge_tags" not in packet_raw
    assert set(manifest_data["task_id_map"]) == {
        example["id"] for example in packet["examples"]
    }
    assert all(
        internal_id not in packet_raw
        for internal_id in manifest_data["task_id_map"].values()
    )
    assert all(record.review_mode == "blind_two_pass" for record in load_records(batch))
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        _export(batch, manifest, campaign_dir, "reviewer-one")


def test_split_template_starts_in_development_and_is_create_only(tmp_path) -> None:
    source_batch, _, _ = create_review_batch(output_path=tmp_path / "source.jsonl")
    template = tmp_path / "split-map.json"

    create_split_template(source_batch, template)

    split_map = json.loads(template.read_text(encoding="utf-8"))
    assert len(split_map) == 100
    assert set(split_map.values()) == {"development"}
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        create_split_template(source_batch, template)


def test_submission_import_is_batch_bound_and_second_review_disputes(tmp_path) -> None:
    batch, event_log, manifest, campaign_dir = _campaign(tmp_path)
    first_packet = _export(batch, manifest, campaign_dir, "reviewer-one")
    second_packet = _export(batch, manifest, campaign_dir, "reviewer-two")
    first_submission = _make_submission(first_packet, "reviewer-one", uncertain_first=True)
    second_submission = _make_submission(second_packet, "reviewer-two")
    first_path = campaign_dir / "reviewer-one.submission.json"
    second_path = campaign_dir / "reviewer-two.submission.json"
    _write_submission(first_path, first_submission)
    _write_submission(second_path, second_submission)

    imported = import_submission(
        batch, manifest, first_packet, first_path, event_log
    )
    assert imported == 100
    first_event = json.loads(event_log.read_text(encoding="utf-8").splitlines()[0])
    assert first_event["task_id"].startswith("task-")
    assert first_event["example_id"] != first_event["task_id"]
    assert first_event["batch_version"] == "1"

    first_record = load_records(batch)[0]
    packet_metadata = json.loads(first_packet.read_text(encoding="utf-8"))["metadata"]
    correction = LabelDecision(
        field="expected_product_id",
        action="reject",
        original_value=str(first_record.seed_labels.expected_product_id),
        rationale="A blind two-review comparison is required before seed auditing.",
        evidence_references=["review-policy"],
    )
    early_action = ReviewEvent(
        event_id="evt-too-early",
        example_id=first_record.id,
        occurred_at=datetime.now(timezone.utc) + timedelta(seconds=1),
        actor_id="reviewer-one",
        batch_id=packet_metadata["batch_id"],
        batch_version=packet_metadata["batch_version"],
        packet_id=packet_metadata["packet_id"],
        packet_sha256=packet_metadata["packet_sha256"],
        event_type="label_action",
        label_decisions=[correction],
    )
    with pytest.raises(ValueError, match="locked until two blind judgments"):
        append_review_event(batch, event_log, early_action)

    import_submission(
        batch, manifest, second_packet, second_path, event_log
    )
    adjudication_packet = export_packet(
        batch,
        manifest,
        "adjudicator-one",
        campaign_dir / "adjudicator-one.packet.json",
        packet_mode="adjudication",
        event_log_path=event_log,
    )
    adjudication_data = json.loads(
        adjudication_packet.read_text(encoding="utf-8")
    )
    assert len(adjudication_data["examples"]) == 100
    assert len(adjudication_data["examples"][0]["prior_judgments"]) == 2
    assert "seed_labels" not in adjudication_packet.read_text(encoding="utf-8")
    adjudication_submission_path = campaign_dir / "adjudication.submission.json"
    _write_submission(
        adjudication_submission_path,
        _make_submission(
            adjudication_packet,
            "adjudicator-one",
            packet_mode="adjudication",
        ),
    )
    correction_after_blind_review = LabelDecision(
        field="expected_product_id",
        action="correct",
        original_value=str(first_record.seed_labels.expected_product_id),
        corrected_value="<null>",
        rationale="The first two independent reviewers found no reliable catalog match.",
        evidence_references=["review-session-001"],
    )
    append_review_event(
        batch,
        event_log,
        ReviewEvent(
            event_id="evt-correction-after-blind-review",
            example_id=first_record.id,
            occurred_at=datetime.now(timezone.utc) + timedelta(seconds=1),
            actor_id="reviewer-one",
            batch_id=packet_metadata["batch_id"],
            batch_version=packet_metadata["batch_version"],
            packet_id=packet_metadata["packet_id"],
            packet_sha256=packet_metadata["packet_sha256"],
            event_type="label_action",
            label_decisions=[correction_after_blind_review],
        ),
    )
    import_submission(
        batch,
        manifest,
        adjudication_packet,
        adjudication_submission_path,
        event_log,
    )
    snapshot = campaign_dir / "reviewed-snapshot.jsonl"
    build_review_snapshot(batch, event_log, snapshot)
    reviewed = load_records(snapshot)
    assert reviewed[0].review_status == "adjudicated"
    assert len(reviewed[0].reviewer_judgments) == 2
    assert reviewed[0].label_decisions[0].decision.action == "correct"
    assert all(record.review_status == "adjudicated" for record in reviewed)


def test_submission_rejects_tampered_packet_without_appending(tmp_path) -> None:
    batch, event_log, manifest, campaign_dir = _campaign(tmp_path)
    packet_path = _export(batch, manifest, campaign_dir, "reviewer-one")
    submission_path = campaign_dir / "submission.json"
    _write_submission(
        submission_path,
        _make_submission(packet_path, "reviewer-one"),
    )
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    packet["examples"][0]["product_description"] = "tampered query"
    packet_path.write_text(json.dumps(packet), encoding="utf-8")

    with pytest.raises(ValueError, match="contents have changed"):
        import_submission(batch, manifest, packet_path, submission_path, event_log)
    assert event_log.read_text(encoding="utf-8") == ""
