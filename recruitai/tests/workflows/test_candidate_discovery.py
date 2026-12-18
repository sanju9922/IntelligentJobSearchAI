from datetime import UTC, datetime

from src.recruitai.agents.workflow import CandidateDiscoveryWorkflow
from src.recruitai.candidate.models import CandidateProfile, CandidateSkill, EvidenceLevel, ResumeEvidence
from src.recruitai.candidate.repository import CandidateRepository
from src.recruitai.discovery.models import JobRecord
from src.recruitai.discovery.repository import JobRepository
from src.recruitai.discovery.service import DiscoveryService
from src.recruitai.discovery.sources.base import DiscoveryQuery, DiscoveryResult, SourceError
from src.recruitai.matching.repository import MatchRepository


class FakeSource:
    name = "fixture"

    def __init__(self, include_error: bool = False):
        self.include_error = include_error

    def discover(self, query: DiscoveryQuery) -> DiscoveryResult:
        job = JobRecord(
            title="Python Developer", company="Example Co", location="Remote",
            description="Build Python services and REST APIs.",
            canonical_url="https://example.test/jobs/1", source_url="https://example.test/jobs/1",
            source_name=self.name,
        )
        errors = (SourceError(self.name, "fixture", "Unavailable"),) if self.include_error else ()
        return DiscoveryResult((job,), errors)


def _profile() -> CandidateProfile:
    evidence = ResumeEvidence(
        claim="Python", category="skill", source_text="Built Python services", page_number=1, confidence=0.9,
    )
    return CandidateProfile(
        id="candidate:workflow", user_id="local", display_name="Test Candidate",
        skills=[CandidateSkill(name="Python", normalized_name="python", evidence_level=EvidenceLevel.DEMONSTRATED, evidence=[evidence])],
        updated_at=datetime.now(UTC),
    )


def test_workflow_discovers_persists_match_and_returns_same_completed_summary(database):
    profile = _profile()
    with database.transaction() as connection:
        connection.execute("INSERT INTO users(id,email,role,created_at) VALUES('local','local@example.test','candidate','now')")
    candidates = CandidateRepository(database)
    candidates.save_profile(profile)
    jobs = JobRepository(database)
    workflow = CandidateDiscoveryWorkflow(
        database, candidates, DiscoveryService([FakeSource()], jobs), jobs, MatchRepository(database),
    )

    summary = workflow.run(profile.id, DiscoveryQuery(role_terms=("Python",)), "workflow-success")
    repeated = workflow.run(profile.id, DiscoveryQuery(role_terms=("Python",)), "workflow-success")

    assert summary["status"] == "COMPLETED"
    assert summary["job_ids"] == repeated["job_ids"]
    assert len(summary["matched_job_ids"]) == 1
    assert database.scalar("SELECT COUNT(*) FROM job_matches WHERE candidate_id=?", (profile.id,)) == 1
    assert database.scalar("SELECT COUNT(*) FROM workflow_checkpoints WHERE execution_id=?", ("workflow-success",)) == 4
    stored = database.execute("SELECT state_json FROM workflow_executions WHERE id='workflow-success'").fetchone()[0]
    assert '"execution_id": "workflow-success"' in stored


def test_partial_source_failure_is_recorded_without_losing_successful_job(database):
    profile = _profile()
    with database.transaction() as connection:
        connection.execute("INSERT INTO users(id,email,role,created_at) VALUES('local','local@example.test','candidate','now')")
    candidates = CandidateRepository(database)
    candidates.save_profile(profile)
    jobs = JobRepository(database)
    source = FakeSource(include_error=True)
    workflow = CandidateDiscoveryWorkflow(
        database, candidates, DiscoveryService([source], jobs), jobs, MatchRepository(database),
    )

    summary = workflow.run(profile.id, DiscoveryQuery(), "workflow-partial")

    assert summary["status"] == "PARTIAL"
    assert len(summary["job_ids"]) == 1
    assert len(summary["matched_job_ids"]) == 1
    assert summary["errors"][0]["error"] == "Unavailable"
    persisted = database.execute("SELECT state_json FROM workflow_executions WHERE id='workflow-partial'").fetchone()[0]
    assert '"candidate_id": "candidate:workflow"' in persisted
    assert '"query": {' in persisted

    source.include_error = False
    recovered = workflow.run(profile.id, DiscoveryQuery(), "workflow-partial")
    assert recovered["status"] == "COMPLETED"
    assert recovered["job_ids"] == summary["job_ids"]
    assert database.scalar("SELECT COUNT(*) FROM jobs") == 1
    assert database.scalar("SELECT COUNT(*) FROM job_matches") == 1
