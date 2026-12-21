import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .schemas import ReviewLanguage, SeedLabels


class ReviewSeedRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    product_description: str = Field(min_length=1, max_length=500)
    language: ReviewLanguage
    locale: str | None = None
    seed_labels: SeedLabels
    challenge_tags: list[str] = Field(default_factory=list)
    evaluation_split: Literal["development", "held_out", "challenge"] | None = None


class ReviewSeedDataError(ValueError):
    pass


def load_seed_data(path: Path) -> list[ReviewSeedRecord]:
    records: list[ReviewSeedRecord] = []
    seen: set[str] = set()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise ReviewSeedDataError(f"Unable to read review seed data: {path}") from error
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            record = ReviewSeedRecord.model_validate_json(line)
        except ValidationError as error:
            raise ReviewSeedDataError(
                f"Invalid review seed on line {line_number}: {error}"
            ) from error
        if record.id in seen:
            raise ReviewSeedDataError(f"Duplicate review seed ID: {record.id}")
        if record.seed_labels.domain_reviewed:
            raise ReviewSeedDataError(
                f"Seed data must not claim domain review: {record.id}"
            )
        seen.add(record.id)
        records.append(record)
    if not records:
        raise ReviewSeedDataError("Review seed data contains no records")
    return records
