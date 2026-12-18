import pytest
from pydantic import ValidationError

from src.recruitai.candidate.models import ResumeEvidence
from src.recruitai.discovery.models import JobRecord


def test_resume_evidence_requires_a_source():
    with pytest.raises(ValidationError):
        ResumeEvidence(claim="Python", category="skill", source_text="", confidence=0.8)


def test_job_record_rejects_bad_url():
    with pytest.raises(ValidationError):
        JobRecord(title="Engineer", company="Example", description="Build things", canonical_url="not a url", source_name="manual", source_url="https://example.com")
