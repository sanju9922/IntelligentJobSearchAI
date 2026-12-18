"""Typed, explainable outputs for the matching engine."""

from enum import StrEnum
from pydantic import BaseModel, Field, model_validator


class RequirementKind(StrEnum):
    REQUIRED = "REQUIRED"
    PREFERRED = "PREFERRED"
    UNSPECIFIED = "UNSPECIFIED"


class EvidenceOutcome(StrEnum):
    DEMONSTRATED = "DEMONSTRATED"
    PARTIAL = "PARTIAL"
    NOT_FOUND = "NOT_FOUND"
    VERIFY = "VERIFY"


class JobRequirement(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    normalized_name: str = Field(min_length=1, max_length=100)
    kind: RequirementKind
    source_text: str = Field(min_length=1, max_length=2000)


class MatchEvidence(BaseModel):
    requirement: str
    outcome: EvidenceOutcome
    candidate_evidence: str | None = None
    page_number: int | None = None
    confidence: float = Field(ge=0, le=1)
    explanation: str


class ScoringWeights(BaseModel):
    required_skills: float = Field(default=0.30, ge=0, le=1)
    experience: float = Field(default=0.20, ge=0, le=1)
    responsibility: float = Field(default=0.20, ge=0, le=1)
    project_relevance: float = Field(default=0.15, ge=0, le=1)
    preferred_skills: float = Field(default=0.10, ge=0, le=1)
    preferences: float = Field(default=0.05, ge=0, le=1)

    @model_validator(mode="after")
    def weights_sum_to_one(self):
        if abs(sum(self.model_dump().values()) - 1.0) > 1e-6:
            raise ValueError("Scoring weights must sum to 1")
        return self


class MatchPreferences(BaseModel):
    location: str | None = None
    remote_only: bool = False
    excluded_companies: set[str] = Field(default_factory=set)
    allowed_employment_types: set[str] = Field(default_factory=set)
    maximum_seniority: str | None = None
    candidate_experience_years: float | None = Field(default=None, ge=0, le=80)


class MatchAssessment(BaseModel):
    eligible: bool
    overall_score: float = Field(ge=0, le=100)
    components: dict[str, float]
    exclusion_reasons: list[str] = Field(default_factory=list)
    evidence: list[MatchEvidence] = Field(default_factory=list)
    explanation: list[str] = Field(default_factory=list)
