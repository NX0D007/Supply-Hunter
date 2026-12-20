from pydantic import BaseModel, Field


class OptimizeRequest(BaseModel):
    product_description: str = Field(min_length=1, max_length=1000)
    languages: list[str] = Field(default_factory=lambda: ["fr", "en"])
    max_suggestions: int = Field(default=10, ge=1, le=50)

