"""Recruiter-side job definition models."""

from pydantic import BaseModel, Field


class RecruiterJob(BaseModel):
    id: str
    recruiter_id: str
    title: str = Field(min_length=1, max_length=250)
    description: str = Field(min_length=1, max_length=100_000)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
