from datetime import UTC, datetime

import pytest

from src.recruitai.applications.repository import ApplicationRepository
from src.recruitai.applications.service import ApplicationService
from src.recruitai.discovery.models import JobRecord
from src.recruitai.discovery.repository import JobRepository
from src.recruitai.shared.enums import ApplicationStatus
from src.recruitai.shared.exceptions import ValidationFailure


def test_application_transitions_are_explicit_and_persist(database):
    database.execute("INSERT INTO users(id,email,role,created_at) VALUES('u','u@example.org','candidate','now')")
    database.execute("INSERT INTO candidate_profiles(id,user_id,display_name,profile_json,updated_at) VALUES('c','u','Candidate','{}','now')")
    job = JobRecord(title="Engineer", company="Example", description="Build products", canonical_url="https://example.org/jobs/1", source_url="https://example.org/jobs/1", source_name="test")
    job_id = JobRepository(database).upsert(job)
    service = ApplicationService(ApplicationRepository(database))
    application_id = service.save_discovered("c", job_id)
    service.transition(application_id, ApplicationStatus.APPLIED)
    assert ApplicationStatus(database.scalar("SELECT status FROM applications WHERE id=?", (application_id,))) == ApplicationStatus.APPLIED
    assert database.scalar("SELECT applied_at FROM applications WHERE id=?", (application_id,)) is not None
    with pytest.raises(ValidationFailure):
        service.transition(application_id, ApplicationStatus.DISCOVERED)


def test_saving_same_job_does_not_reset_existing_tracking(database):
    database.execute("INSERT INTO users(id,email,role,created_at) VALUES('u','u@example.org','candidate','now')")
    database.execute("INSERT INTO candidate_profiles(id,user_id,display_name,profile_json,updated_at) VALUES('c','u','Candidate','{}','now')")
    job = JobRecord(title="Engineer", company="Example", description="Build products", canonical_url="https://example.org/jobs/1", source_url="https://example.org/jobs/1", source_name="test")
    job_id = JobRepository(database).upsert(job)
    service = ApplicationService(ApplicationRepository(database))
    first = service.save_discovered("c", job_id)
    service.transition(first, ApplicationStatus.SHORTLISTED)
    second = service.save_discovered("c", job_id)
    assert second == first
    assert database.scalar("SELECT status FROM applications WHERE id=?", (first,)) == "SHORTLISTED"
