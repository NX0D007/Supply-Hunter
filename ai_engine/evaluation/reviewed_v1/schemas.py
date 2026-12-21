from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError, model_validator

from evaluation.dataset import EvaluationExample


ReviewLanguage = Literal["en", "fr", "ar"]


class SeedLabels(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_category: str | None
    expected_product_id: str | None
    expected_relevant_terms: list[str]
    known_irrelevant_terms: list[str]
    authorship_method: Literal["manually_authored"]
    domain_reviewed: StrictBool
    reviewer: str | None


class TermJudgment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    term: str = Field(min_length=1)
    language: ReviewLanguage
    relevance: Literal["relevant", "irrelevant", "uncertain"]
    rationale: str = Field(min_length=1)


class ReviewerJudgment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reviewer_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    reviewer_languages: list[ReviewLanguage] = Field(min_length=1)
    domain_expertise: str = Field(min_length=1)
    expected_product_id: str | None
    expected_category: str | None
    should_abstain: StrictBool
    term_judgments: list[TermJudgment]
    rationale: str = Field(min_length=10)
    evidence_references: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_abstention(self) -> "ReviewerJudgment":
        if self.should_abstain == (self.expected_product_id is not None):
            raise ValueError(
                "should_abstain must be true exactly when expected_product_id is null"
            )
        return self


class ReviewRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    product_description: str = Field(min_length=1, max_length=500)
    language: ReviewLanguage
    locale: str | None = None
    seed_labels: SeedLabels
    review_status: Literal["pending", "in_review", "reviewed", "adjudicated"]
    challenge_tags: list[str] = Field(default_factory=list)
    reviewer_judgments: list[ReviewerJudgment] = Field(default_factory=list)
    adjudicated_judgment: ReviewerJudgment | None = None
    evaluation_split: Literal["development", "held_out", "challenge"] | None = None

    @model_validator(mode="after")
    def validate_review_state(self) -> "ReviewRecord":
        reviewer_ids = [judgment.reviewer_id for judgment in self.reviewer_judgments]
        if len(reviewer_ids) != len(set(reviewer_ids)):
            raise ValueError("reviewer_judgments must have unique reviewer IDs")

        judgments = [*self.reviewer_judgments]
        if self.adjudicated_judgment is not None:
            judgments.append(self.adjudicated_judgment)
        for judgment in judgments:
            required_languages = {
                self.language,
                *(term.language for term in judgment.term_judgments),
            }
            if not required_languages.issubset(judgment.reviewer_languages):
                raise ValueError(
                    "reviewer_languages must cover the query and judged term languages"
                )

        if self.review_status == "pending" and (
            self.reviewer_judgments or self.adjudicated_judgment is not None
        ):
            raise ValueError("pending records cannot contain reviewer judgments")
        if self.review_status == "in_review" and not self.reviewer_judgments:
            raise ValueError("in_review records require at least one reviewer judgment")
        if self.review_status == "reviewed" and not self.reviewer_judgments:
            raise ValueError("reviewed records require at least one reviewer judgment")
        if self.review_status == "adjudicated" and (
            len(self.reviewer_judgments) < 2 or self.adjudicated_judgment is None
        ):
            raise ValueError(
                "adjudicated records require two reviewer judgments and an adjudication"
            )
        if self.review_status != "adjudicated" and self.adjudicated_judgment is not None:
            raise ValueError("only adjudicated records may contain an adjudicated judgment")
        return self


class ReviewQueueError(ValueError):
    pass


def review_record_from_seed(example: EvaluationExample) -> ReviewRecord:
    return ReviewRecord(
        id=example.id,
        product_description=example.product_description,
        language=example.language,
        seed_labels=SeedLabels(
            expected_category=example.expected_category,
            expected_product_id=example.expected_product_id,
            expected_relevant_terms=example.expected_relevant_terms,
            known_irrelevant_terms=example.known_irrelevant_terms,
            authorship_method=example.authorship_method,
            domain_reviewed=example.domain_reviewed,
            reviewer=example.reviewer,
        ),
        review_status="pending",
        challenge_tags=[],
        reviewer_judgments=[],
        adjudicated_judgment=None,
        evaluation_split=None,
    )


def load_review_queue(path: Path) -> list[ReviewRecord]:
    records: list[ReviewRecord] = []
    seen_ids: set[str] = set()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise ReviewQueueError(f"Unable to read review queue: {path}") from error

    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            record = ReviewRecord.model_validate_json(line)
        except ValidationError as error:
            raise ReviewQueueError(
                f"Invalid review record on line {line_number}: {error}"
            ) from error
        if record.id in seen_ids:
            raise ReviewQueueError(f"Duplicate review record ID: {record.id}")
        seen_ids.add(record.id)
        records.append(record)

    if not records:
        raise ReviewQueueError("Review queue contains no records")
    return records
