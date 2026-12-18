"""Normalized job records at the boundary of all discovery sources."""

from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl


class JobRecord(BaseModel):
    title: str = Field(min_length=1, max_length=250)
    company: str = Field(min_length=1, max_length=250)
    location: str | None = Field(default=None, max_length=250)
    employment_type: str | None = None
    seniority: str | None = None
    description: str = Field(min_length=1, max_length=100_000)
    canonical_url: HttpUrl
    source_name: str = Field(min_length=1, max_length=80)
    source_url: HttpUrl
    publication_date: datetime | None = None
