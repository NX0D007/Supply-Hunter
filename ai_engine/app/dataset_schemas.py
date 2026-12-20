import re
import unicodedata
from typing import Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator, model_validator


SUPPORTED_LANGUAGES = ("fr", "en", "ar")
SOURCE_FIELDS = {
    "canonical_name",
    *(f"terminology.{language}" for language in SUPPORTED_LANGUAGES),
    *(f"synonyms.{language}" for language in SUPPORTED_LANGUAGES),
    *(f"industry_terms.{language}" for language in SUPPORTED_LANGUAGES),
}


def _normalize_term(term: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", term)).strip()


class SourceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    url: AnyHttpUrl
    supports: list[str] = Field(min_length=1)

    @field_validator("supports")
    @classmethod
    def validate_supported_fields(cls, value: list[str]) -> list[str]:
        invalid_fields = set(value) - SOURCE_FIELDS
        if invalid_fields:
            raise ValueError(f"unknown source fields: {', '.join(sorted(invalid_fields))}")
        return value


class ProductKnowledge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    canonical_name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    terminology: dict[str, list[str]]
    synonyms: dict[str, list[str]]
    industry_terms: dict[str, list[str]] = Field(default_factory=dict)
    source_references: list[SourceReference] = Field(min_length=1)
    verification_status: Literal["source_checked", "needs_native_review"]
    review_notes: str = Field(min_length=10)

    @field_validator("canonical_name", mode="before")
    @classmethod
    def normalize_canonical_name(cls, value: object) -> object:
        if isinstance(value, str):
            return _normalize_term(value)
        return value

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value: object) -> object:
        if isinstance(value, str):
            return _normalize_term(value)
        return value

    @field_validator("terminology", "synonyms", "industry_terms", mode="before")
    @classmethod
    def normalize_language_terms(cls, value: object) -> object:
        if not isinstance(value, dict):
            return value

        normalized: dict[str, list[str]] = {}
        for language, terms in value.items():
            if language not in SUPPORTED_LANGUAGES:
                raise ValueError(f"unsupported dataset language: {language}")
            if not isinstance(terms, list):
                raise ValueError(f"terms for {language} must be a list")
            normalized_terms: list[object] = []
            for term in terms:
                if isinstance(term, str):
                    term = _normalize_term(term)
                    if not term:
                        raise ValueError(f"terms for {language} cannot contain empty values")
                normalized_terms.append(term)
            normalized[language] = normalized_terms
        return normalized

    @model_validator(mode="after")
    def validate_language_coverage(self) -> "ProductKnowledge":
        required = set(SUPPORTED_LANGUAGES)
        if set(self.terminology) != required:
            raise ValueError("terminology must contain fr, en, and ar")
        if set(self.synonyms) != required:
            raise ValueError("synonyms must contain fr, en, and ar")
        if self.industry_terms and not set(self.industry_terms).issubset(required):
            raise ValueError("industry_terms contains an unsupported language")
        if self.canonical_name.casefold() not in {
            term.casefold() for term in self.terminology["en"]
        }:
            raise ValueError("canonical_name must appear in English terminology")
        return self


class CategoryDataset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    category: str = Field(min_length=1)
    products: list[ProductKnowledge] = Field(min_length=1)

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value: object) -> object:
        if isinstance(value, str):
            return _normalize_term(value)
        return value
