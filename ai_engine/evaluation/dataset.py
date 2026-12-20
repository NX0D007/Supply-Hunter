import json
import re
import unicodedata
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError, field_validator, model_validator

from app.services.knowledge_base import KnowledgeBaseService


SEED_CATEGORIES = (
    "Textiles",
    "Electronics",
    "Food and agriculture",
    "Packaging",
    "Chemicals",
    "Industrial equipment",
)


def _normalize_label(value: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", value)).strip()


class EvaluationExample(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    product_description: str = Field(min_length=1, max_length=500)
    language: Literal["en", "fr"]
    expected_category: str | None
    expected_product_id: str | None
    expected_relevant_terms: list[str]
    known_irrelevant_terms: list[str] = Field(default_factory=list)
    authorship_method: Literal["manually_authored"]
    domain_reviewed: StrictBool
    reviewer: str | None = None

    @field_validator("product_description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object:
        if isinstance(value, str):
            return _normalize_label(value)
        return value

    @field_validator("expected_relevant_terms", "known_irrelevant_terms", mode="before")
    @classmethod
    def normalize_terms(cls, value: object) -> object:
        if isinstance(value, list):
            normalized = []
            for term in value:
                if not isinstance(term, str) or not _normalize_label(term):
                    raise ValueError("evaluation terms must be non-empty strings")
                normalized.append(_normalize_label(term))
            return normalized
        return value

    @field_validator("expected_category", mode="before")
    @classmethod
    def normalize_category(cls, value: object) -> object:
        if isinstance(value, str):
            return _normalize_label(value)
        return value

    @model_validator(mode="after")
    def validate_labels(self) -> "EvaluationExample":
        if self.expected_category is not None and self.expected_category not in SEED_CATEGORIES:
            raise ValueError("expected_category must be one of the seed categories or null")
        if self.domain_reviewed and not self.reviewer:
            raise ValueError("reviewer is required when domain_reviewed is true")
        if not self.domain_reviewed and self.reviewer:
            raise ValueError("reviewer must be null for unreviewed examples")

        relevant = {_normalize_label(term).casefold() for term in self.expected_relevant_terms}
        irrelevant = {_normalize_label(term).casefold() for term in self.known_irrelevant_terms}
        if relevant & irrelevant:
            raise ValueError("a term cannot be both relevant and known irrelevant")
        return self


class EvaluationDatasetError(ValueError):
    pass


def load_examples(
    path: Path,
    knowledge_base: KnowledgeBaseService,
) -> list[EvaluationExample]:
    examples: list[EvaluationExample] = []
    seen_ids: set[str] = set()

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise EvaluationDatasetError(f"Unable to read evaluation dataset: {path}") from error

    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            example = EvaluationExample.model_validate_json(line)
        except ValidationError as error:
            raise EvaluationDatasetError(
                f"Invalid evaluation example on line {line_number}: {error}"
            ) from error

        if example.id in seen_ids:
            raise EvaluationDatasetError(f"Duplicate evaluation example ID: {example.id}")
        seen_ids.add(example.id)

        if example.expected_product_id is not None:
            product = next(
                (
                    candidate
                    for candidate in knowledge_base.products
                    if candidate.product_id == example.expected_product_id
                ),
                None,
            )
            if product is None:
                raise EvaluationDatasetError(
                    f"Unknown expected product ID in example {example.id}: "
                    f"{example.expected_product_id}"
                )
            if example.expected_category != product.category:
                raise EvaluationDatasetError(
                    f"Expected category does not match product ID in example {example.id}"
                )

        examples.append(example)

    if not examples:
        raise EvaluationDatasetError("Evaluation dataset contains no examples")
    return examples
