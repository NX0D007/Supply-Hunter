from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from evaluation.reviewed_v2.schemas import ReviewEvent


class PacketMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    packet_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    packet_mode: Literal["first_pass", "adjudication"] = "first_pass"
    reviewer_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    batch_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    batch_version: str = Field(min_length=1)
    batch_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    packet_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    catalog_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    rubric_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    rubric_version: str = Field(min_length=1)


class PacketExample(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    product_description: str
    language: Literal["en", "fr"]
    locale: str | None = None
    prior_judgments: list[dict[str, object]] = Field(default_factory=list)


class ProductCard(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str
    canonical_name: str
    category: str
    terminology: dict[Literal["en", "fr"], list[str]]
    industry_terms: dict[Literal["en", "fr"], list[str]]
    verification_status: Literal["source_checked", "needs_native_review"]
    review_notes: str
    source_references: list[dict[str, object]]


class ReviewerPacket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metadata: PacketMetadata
    rubric: dict[str, object]
    product_cards: list[ProductCard]
    examples: list[PacketExample]


class SubmissionMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    packet_id: str
    packet_mode: Literal["first_pass", "adjudication"] = "first_pass"
    reviewer_id: str
    batch_id: str
    batch_version: str
    batch_sha256: str
    packet_sha256: str
    catalog_sha256: str
    rubric_sha256: str
    rubric_version: str
    submitted_at: AwareDatetime


class ReviewerSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metadata: SubmissionMetadata
    events: list[ReviewEvent] = Field(min_length=1)
