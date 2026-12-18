"""Candidate application records."""

from datetime import datetime
from pydantic import BaseModel, Field
from src.recruitai.shared.enums import ApplicationStatus


class Application(BaseModel):
    id: str
    candidate_id: str
    job_id: str
    status: ApplicationStatus = ApplicationStatus.DISCOVERED
    notes: str = Field(default="", max_length=5000)
    updated_at: datetime
