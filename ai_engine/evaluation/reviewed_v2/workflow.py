import unicodedata
from datetime import datetime

from .schemas import (
    AppliedLabelDecision,
    LabelDecision,
    ReviewDataError,
    ReviewEvent,
    ReviewRecord,
)


def _term_key(value: str) -> str:
    return unicodedata.normalize("NFC", value).casefold().strip()


def apply_review_events(
    records: list[ReviewRecord],
    events: list[ReviewEvent],
) -> list[ReviewRecord]:
    records_by_id = {record.id: record for record in records}
    unknown_ids = sorted({event.example_id for event in events} - set(records_by_id))
    if unknown_ids:
        raise ReviewDataError(
            f"Review events reference unknown examples: {', '.join(unknown_ids)}"
        )

    last_timestamp: datetime | None = None
    for event in events:
        event_order_timestamp = event.ingested_at or event.occurred_at
        if last_timestamp is not None and event_order_timestamp < last_timestamp:
            raise ReviewDataError("Review events must be ordered by occurred_at")
        last_timestamp = event_order_timestamp
        record = records_by_id[event.example_id]
        if event.event_id in record.review_event_ids:
            raise ReviewDataError(f"Duplicate event on record: {event.event_id}")
        _apply_event(record, event)
        record.review_event_ids.append(event.event_id)
    return records


def _apply_event(record: ReviewRecord, event: ReviewEvent) -> None:
    if record.review_status == "adjudicated":
        raise ReviewDataError(f"Cannot append events to adjudicated record {record.id}")

    if event.event_type == "split_assigned":
        if record.review_status != "pending" or record.evaluation_split is not None:
            raise ReviewDataError(
                f"Evaluation split must be assigned once before review starts: {record.id}"
            )
        record.evaluation_split = event.evaluation_split
        return

    if event.event_type == "review_started":
        if record.review_status != "pending":
            raise ReviewDataError(f"Review already started for {record.id}")
        record.review_status = "in_review"
        return

    if event.event_type == "label_action":
        if record.review_mode == "blind_two_pass" and len(record.reviewer_judgments) < 2:
            raise ReviewDataError(
                f"Seed-label audit is locked until two blind judgments exist: {record.id}"
            )
        for decision in event.label_decisions:
            _validate_seed_decision(record, decision)
            record.label_decisions.append(
                AppliedLabelDecision(
                    event_id=event.event_id,
                    actor_id=event.actor_id,
                    occurred_at=event.occurred_at,
                    decision=decision,
                )
            )
        if record.review_status == "pending":
            record.review_status = "in_review"
        return

    if event.event_type == "judgment_submitted":
        judgment = event.judgment
        if judgment is None:
            raise ReviewDataError("judgment_submitted event is missing its judgment")
        if any(
            item.reviewer_id == judgment.reviewer_id
            for item in record.reviewer_judgments
        ):
            raise ReviewDataError(
                f"Reviewer {judgment.reviewer_id} already judged {record.id}"
            )
        record.reviewer_judgments.append(judgment)
        record.review_status = (
            "disputed"
            if _has_disagreement(record.reviewer_judgments)
            else "reviewed"
        )
        return

    if event.event_type == "dispute_raised":
        record.review_status = "disputed"
        return

    if event.event_type == "adjudication_submitted":
        judgment = event.judgment
        if judgment is None:
            raise ReviewDataError("adjudication event is missing its judgment")
        if any(
            term.relevance == "uncertain"
            for term in judgment.term_judgments
        ):
            raise ReviewDataError(
                "Adjudication cannot leave term relevance marked uncertain"
            )
        reviewer_ids = {item.reviewer_id for item in record.reviewer_judgments}
        if len(reviewer_ids) < 2:
            raise ReviewDataError(
                f"Cannot adjudicate {record.id} before two independent judgments"
            )
        if judgment.reviewer_id in reviewer_ids:
            raise ReviewDataError("Adjudicator must be independent of reviewers")
        if record.review_status not in {"reviewed", "disputed"}:
            raise ReviewDataError(
                f"Record {record.id} is not ready for adjudication"
            )
        record.adjudicated_judgment = judgment
        record.review_status = "adjudicated"
        return

    raise ReviewDataError(f"Unsupported review event type: {event.event_type}")


def _validate_seed_decision(record: ReviewRecord, decision: LabelDecision) -> None:
    if decision.field == "expected_product_id":
        original = record.seed_labels.expected_product_id
    elif decision.field == "expected_category":
        original = record.seed_labels.expected_category
    else:
        if decision.term is None:
            raise ReviewDataError("Term decision is missing its term")
        seed_terms = {
            _term_key(term): "relevant"
            for term in record.seed_labels.expected_relevant_terms
        }
        seed_terms.update(
            {
                _term_key(term): "irrelevant"
                for term in record.seed_labels.known_irrelevant_terms
            }
        )
        original = seed_terms.get(_term_key(decision.term))
        if original is None:
            raise ReviewDataError(
                f"Seed labels do not contain term {decision.term!r} in {record.id}"
            )

    expected_original = "null" if original is None else str(original)
    if decision.original_value != expected_original:
        raise ReviewDataError(
            f"Label action original_value does not match seed label for {record.id}"
        )
    if decision.action == "approve" and decision.corrected_value not in {None, original}:
        raise ReviewDataError("Approved seed labels cannot be changed")
    if decision.action == "reject" and decision.corrected_value is not None:
        raise ReviewDataError("Rejecting a seed label cannot set corrected_value")


def _has_disagreement(judgments) -> bool:
    if any(
        term.relevance == "uncertain"
        for judgment in judgments
        for term in judgment.term_judgments
    ):
        return True
    if len(judgments) < 2:
        return False
    identities = {
        (judgment.expected_product_id, judgment.should_abstain)
        for judgment in judgments
    }
    categories = {judgment.expected_category for judgment in judgments}
    if len(identities) > 1 or len(categories) > 1:
        return True

    term_labels: dict[tuple[str, str], set[str]] = {}
    for judgment in judgments:
        for term in judgment.term_judgments:
            key = (term.language, _term_key(term.term))
            term_labels.setdefault(key, set()).add(term.relevance)
    return any(len(labels) > 1 for labels in term_labels.values())
