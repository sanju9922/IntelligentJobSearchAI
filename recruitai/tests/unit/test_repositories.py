from datetime import UTC, datetime

from src.recruitai.discovery.models import JobRecord
from src.recruitai.discovery.repository import JobRepository


def test_job_upsert_is_idempotent_for_canonical_url(database):
    repo = JobRepository(database)
    job = JobRecord(title="Engineer", company="Example", description="Python role", canonical_url="https://example.com/jobs/1", source_name="manual", source_url="https://example.com/jobs/1", publication_date=datetime.now(UTC))
    first = repo.upsert(job)
    second = repo.upsert(job)
    assert first == second
    assert database.scalar("SELECT COUNT(*) FROM jobs") == 1
    assert database.scalar("SELECT COUNT(*) FROM job_sources") == 1
