from typing import Any

from pydantic import BaseModel, Field


class RankedItem(BaseModel):
    item: dict[str, Any]
    score: float
    explanation: list[str]
    preference_matches: list[str] = Field(default_factory=list)
    allergen_status: str | None = None
    source: str = "synthetic_dataset"


class ComparisonCandidate(BaseModel):
    dish: dict[str, Any]
    restaurant: dict[str, Any]
    confidence: float
    equivalence: str
    explanation: list[str]
    value_score: float
    value_formula: str
    comparison: dict[str, Any]


class ComparisonResponse(BaseModel):
    query_dish: dict[str, Any]
    candidates: list[ComparisonCandidate]
    unavailable_metrics: list[str] = Field(default_factory=list)
    source: str = "synthetic_dataset"


class RecommendationRequest(BaseModel):
    veg_type: str | None = Field(default=None, pattern="^(veg|egg|nonveg)$")
    cuisines: list[str] = Field(default_factory=list)
    city: str | None = None
    min_budget: float | None = Field(default=None, ge=0)
    max_budget: float | None = Field(default=None, ge=0)
    max_spice: int | None = Field(default=None, ge=0, le=5)
    jain_friendly: bool = False
    allergens: list[str] = Field(default_factory=list)
    dietary_restrictions: list[str] = Field(default_factory=list)
    avoided_ingredients: list[str] = Field(default_factory=list)
    limit: int = Field(default=10, ge=1, le=50)


class RecommendationResponse(BaseModel):
    recommendations: list[RankedItem]
    excluded_count: int
    warnings: list[str]
    source: str = "synthetic_dataset"
