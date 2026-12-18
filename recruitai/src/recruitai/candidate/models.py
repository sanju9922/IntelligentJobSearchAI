"""Validated candidate domain records."""

from datetime import datetime
from enum import StrEnum
from pydantic import BaseModel, ConfigDict, Field


class EvidenceLevel(StrEnum):
    DEMONSTRATED = "DEMONSTRATED"
    MENTIONED = "MENTIONED"
    INFERRED = "INFERRED"
    NOT_FOUND = "NOT_FOUND"


class ResumeEvidence(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    claim: str = Field(min_length=1, max_length=500)
    category: str = Field(min_length=1, max_length=80)
    source_text: str = Field(min_length=1, max_length=4000)
    page_number: int | None = Field(default=None, ge=1)
    confidence: float = Field(ge=0, le=1)


class CandidateSkill(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    normalized_name: str = Field(min_length=1, max_length=100)
    evidence_level: EvidenceLevel
    evidence: list[ResumeEvidence] = Field(default_factory=list)


class CandidateProfile(BaseModel):
    id: str
    user_id: str
    display_name: str = Field(min_length=1, max_length=150)
    skills: list[CandidateSkill] = Field(default_factory=list)
    education: list[dict[str, str]] = Field(default_factory=list)
    experience: list[dict[str, str]] = Field(default_factory=list)
    projects: list[dict[str, str]] = Field(default_factory=list)
    updated_at: datetime
