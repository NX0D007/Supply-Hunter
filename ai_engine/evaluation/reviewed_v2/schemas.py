from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, ValidationError, model_validator

from evaluation.reviewed_v1.schemas import ReviewLanguage, TermJudgment


ReviewStatus = Literal["pending", "in_review", "reviewed", "disputed", "adjudicated"]
LabelField = Literal[
    "expected_product_id",
    "expected_category",
    "term_relevance",
]
ReviewAction = Literal["approve", "reject", "correct"]
EventType = Literal[
    "split_assigned",
    "review_started",
    "label_action",
    "judgment_submitted",
    "dispute_raised",
    "adjudication_submitted",
]
ReviewField = Literal["product_identity", "category", "term_relevance"]


class SeedLabels(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_category: str | None
    expected_product_id: str | None
    expected_relevant_terms: list[str]
    known_irrelevant_terms: list[str]
    authorship_method: Literal["manually_authored"]
    domain_reviewed: StrictBool
    reviewer: str | None


class LabelDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: LabelField
    action: ReviewAction
    original_value: str = Field(min_length=1)
    corrected_value: str | None = None
    term: str | None = None
    term_language: ReviewLanguage | None = None
    rationale: str = Field(min_length=10)
    evidence_references: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_action(self) -> "LabelDecision":
        if self.action == "correct" and self.original_value == self.corrected_value:
            raise ValueError("corrected_value must differ from original_value")
        if self.field == "term_relevance" and (
            self.term is None or self.term_language is None
        ):
            raise ValueError("term_relevance decisions require term and term_language")
        if self.field != "term_relevance" and (
            self.term is not None or self.term_language is not None
        ):
            raise ValueError("only term_relevance decisions may identify a term")
        if self.action == "approve" and self.corrected_value is not None:
            raise ValueError("approve decisions cannot set corrected_value")
        if self.action == "reject" and self.corrected_value is not None:
            raise ValueError("reject decisions cannot set corrected_value")
        if self.action == "correct" and self.corrected_value is None:
            raise ValueError("correct decisions require corrected_value")
        if self.field == "term_relevance":
            allowed = {"relevant", "irrelevant"}
            if self.original_value is not None and self.original_value not in allowed:
                raise ValueError("term_relevance original_value must be relevant or irrelevant")
            if self.corrected_value is not None and self.corrected_value not in allowed:
                raise ValueError("term_relevance corrected_value must be relevant or irrelevant")
        return self


class ReviewerJudgment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reviewer_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    reviewed_at: AwareDatetime
    reviewer_languages: list[ReviewLanguage] = Field(min_length=1)
    domain_expertise: str = Field(min_length=1)
    reviewed_fields: list[ReviewField] = Field(min_length=1)
    expected_product_id: str | None
    expected_category: str | None
    should_abstain: StrictBool
    term_judgments: list[TermJudgment]
    rationale: str = Field(min_length=10)
    evidence_references: list[str] = Field(min_length=1)
    label_decisions: list[LabelDecision] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_judgment(self) -> "ReviewerJudgment":
        if self.should_abstain == (self.expected_product_id is not None):
            raise ValueError(
                "should_abstain must be true exactly when expected_product_id is null"
            )
        judged_languages = {
            term.language for term in self.term_judgments
        } | {
            decision.term_language
            for decision in self.label_decisions
            if decision.term_language is not None
        }
        if not judged_languages.issubset(self.reviewer_languages):
            raise ValueError(
                "reviewer_languages must include every judged term language"
            )
        if len(self.reviewed_fields) != len(set(self.reviewed_fields)):
            raise ValueError("reviewed_fields must not contain duplicates")
        if self.term_judgments and "term_relevance" not in self.reviewed_fields:
            raise ValueError("term_judgments require term_relevance in reviewed_fields")
        return self


class ReviewEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    example_id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    occurred_at: AwareDatetime
    ingested_at: AwareDatetime | None = None
    actor_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    batch_id: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    batch_version: str | None = None
    packet_id: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    packet_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    task_id: str | None = Field(default=None, pattern=r"^task-[a-f0-9]{16}$")
    event_type: EventType
    label_decisions: list[LabelDecision] = Field(default_factory=list)
    judgment: ReviewerJudgment | None = None
    evaluation_split: Literal["development", "held_out", "challenge"] | None = None
    rationale: str | None = None
    evidence_references: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_event_payload(self) -> "ReviewEvent":
        binding_fields = (
            self.batch_id,
            self.batch_version,
            self.packet_id,
            self.packet_sha256,
        )
        if any(value is not None for value in binding_fields) and any(
            value is None for value in binding_fields
        ):
            raise ValueError("campaign-bound events require all packet binding fields")
        if self.event_type == "split_assigned" and self.evaluation_split is None:
            raise ValueError("split_assigned events require evaluation_split")
        if self.event_type != "split_assigned" and self.evaluation_split is not None:
            raise ValueError("evaluation_split is only valid on split_assigned events")
        if self.event_type == "label_action" and not self.label_decisions:
            raise ValueError("label_action events require at least one label decision")
        if self.event_type in {"judgment_submitted", "adjudication_submitted"}:
            if self.judgment is None:
                raise ValueError(f"{self.event_type} events require a judgment")
            if self.judgment.reviewer_id != self.actor_id:
                raise ValueError("judgment reviewer_id must match event actor_id")
        elif self.judgment is not None:
            raise ValueError(f"{self.event_type} events cannot include a judgment")
        if self.event_type == "dispute_raised" and not self.rationale:
            raise ValueError("dispute_raised events require a rationale")
        if self.event_type == "dispute_raised" and not self.evidence_references:
            raise ValueError("dispute_raised events require evidence references")
        return self


class AppliedLabelDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    actor_id: str
    occurred_at: AwareDatetime
    decision: LabelDecision


class ReviewRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    product_description: str = Field(min_length=1, max_length=500)
    language: ReviewLanguage
    locale: str | None = None
    review_mode: Literal["standard", "blind_two_pass"] = "standard"
    seed_labels: SeedLabels
    review_status: ReviewStatus
    challenge_tags: list[str] = Field(default_factory=list)
    reviewer_judgments: list[ReviewerJudgment] = Field(default_factory=list)
    adjudicated_judgment: ReviewerJudgment | None = None
    label_decisions: list[AppliedLabelDecision] = Field(default_factory=list)
    review_event_ids: list[str] = Field(default_factory=list)
    evaluation_split: Literal["development", "held_out", "challenge"] | None = None

    @model_validator(mode="after")
    def validate_state(self) -> "ReviewRecord":
        reviewer_ids = [judgment.reviewer_id for judgment in self.reviewer_judgments]
        if len(reviewer_ids) != len(set(reviewer_ids)):
            raise ValueError("reviewer_judgments must have unique reviewer IDs")
        if len(self.review_event_ids) != len(set(self.review_event_ids)):
            raise ValueError("review_event_ids must be unique")
        all_judgments = [*self.reviewer_judgments]
        if self.adjudicated_judgment is not None:
            all_judgments.append(self.adjudicated_judgment)
        for judgment in all_judgments:
            if self.language not in judgment.reviewer_languages:
                raise ValueError(
                    "reviewer_languages must include the query language"
                )
        if any(
            decision.event_id not in self.review_event_ids
            for decision in self.label_decisions
        ):
            raise ValueError("label decisions must reference an event on this record")
        if self.review_status == "pending" and (
            self.reviewer_judgments
            or self.adjudicated_judgment is not None
            or self.label_decisions
        ):
            raise ValueError("pending records cannot contain review judgments")
        if self.review_status == "in_review" and not self.review_event_ids:
            raise ValueError("in_review records require an event")
        if self.review_status == "reviewed" and not self.reviewer_judgments:
            raise ValueError("reviewed records require at least one judgment")
        if self.review_status == "disputed" and not self.review_event_ids:
            raise ValueError("disputed records require a review event")
        if self.review_status == "adjudicated" and (
            len(self.reviewer_judgments) < 2 or self.adjudicated_judgment is None
        ):
            raise ValueError(
                "adjudicated records require two judgments and an adjudication"
            )
        if self.review_status == "adjudicated" and (
            self.adjudicated_judgment is not None
            and self.adjudicated_judgment.reviewer_id in reviewer_ids
        ):
            raise ValueError("adjudicator must be independent of reviewers")
        if self.review_status != "adjudicated" and self.adjudicated_judgment is not None:
            raise ValueError("only adjudicated records may contain an adjudicated judgment")
        return self


class ReviewDataError(ValueError):
    pass


def load_records(path: Path) -> list[ReviewRecord]:
    records: list[ReviewRecord] = []
    seen: set[str] = set()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise ReviewDataError(f"Unable to read review records: {path}") from error
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            record = ReviewRecord.model_validate_json(line)
        except ValidationError as error:
            raise ReviewDataError(
                f"Invalid review record on line {line_number}: {error}"
            ) from error
        if record.id in seen:
            raise ReviewDataError(f"Duplicate review record ID: {record.id}")
        seen.add(record.id)
        records.append(record)
    if not records:
        raise ReviewDataError("Review dataset contains no records")
    return records


def load_events(path: Path) -> list[ReviewEvent]:
    events: list[ReviewEvent] = []
    seen: set[str] = set()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise ReviewDataError(f"Unable to read review event log: {path}") from error
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            event = ReviewEvent.model_validate_json(line)
        except ValidationError as error:
            raise ReviewDataError(
                f"Invalid review event on line {line_number}: {error}"
            ) from error
        if event.event_id in seen:
            raise ReviewDataError(f"Duplicate review event ID: {event.event_id}")
        seen.add(event.event_id)
        events.append(event)
    return events
