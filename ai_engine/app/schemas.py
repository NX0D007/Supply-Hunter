import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class OptimizeSuggestion(BaseModel):
    term: str
    language: str
    source: Literal["curated_synonym"] = "curated_synonym"


class OptimizeRequest(BaseModel):
    product_name: str = Field(min_length=1, max_length=1000)
    language: str | None = Field(default=None, min_length=2, max_length=35)

    @field_validator("product_name", mode="before")
    @classmethod
    def normalize_product_name(cls, value: object) -> object:
        if isinstance(value, str):
            return re.sub(r"\s+", " ", value).strip()
        return value

    @field_validator("language", mode="before")
    @classmethod
    def normalize_language(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip().lower()
            if not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*", value):
                raise ValueError("language must be a language code such as 'en' or 'fr-CA'")
        return value


class OptimizeResponse(BaseModel):
    normalized_product: str
    extracted_terms: list[str]
    language: str | None
    method: Literal["deterministic_baseline"]
    detected_category: str | None = None
    suggestions: list[OptimizeSuggestion] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

