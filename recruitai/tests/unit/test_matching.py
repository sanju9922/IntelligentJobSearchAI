from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from src.recruitai.candidate.models import CandidateProfile, CandidateSkill, EvidenceLevel, ResumeEvidence
from src.recruitai.discovery.models import JobRecord
from src.recruitai.matching.models import EvidenceOutcome, MatchPreferences, ScoringWeights
from src.recruitai.matching.ranking import rank_job
from src.recruitai.matching.repository import MatchRepository
from src.recruitai.matching.skill_extractor import extract_job_requirements, normalize_skill


def profile(skills, experience=None, projects=None):
    return CandidateProfile(id="c", user_id="u", display_name="Example", skills=skills,
                            experience=experience or [], projects=projects or [], updated_at=datetime.now(UTC))


def job(title="Engineer", location="Remote", description="Required skills:\n- Python\nPreferred skills:\n- K8s"):
    return JobRecord(title=title, company="Example", location=location, description=description,
                     canonical_url="https://example.org/jobs/1", source_url="https://example.org/jobs/1", source_name="test")


def test_skill_aliases_and_section_context():
    requirements = extract_job_requirements("Required skills:\n- Postgres\nPreferred skills:\n- K8s")
    assert {item.normalized_name: item.kind.value for item in requirements} == {
        "postgresql": "REQUIRED", "kubernetes": "PREFERRED"
    }
    assert normalize_skill("Postgres") == "postgresql"
    assert normalize_skill("K8s") == "kubernetes"


def test_scoring_cites_evidence_and_separates_not_found():
    candidate = profile([CandidateSkill(
        name="Python", normalized_name="python", evidence_level=EvidenceLevel.DEMONSTRATED,
        evidence=[ResumeEvidence(claim="Python", category="skill", source_text="Built a Python reporting API", page_number=2, confidence=0.95)],
    )])
    result = rank_job(candidate, job())
    outcomes = {item.requirement: item.outcome for item in result.evidence}
    assert outcomes["python"] == EvidenceOutcome.DEMONSTRATED
    assert outcomes["kubernetes"] == EvidenceOutcome.NOT_FOUND
    assert "does not mean the candidate lacks" in next(item.explanation for item in result.evidence if item.requirement == "kubernetes")
    assert 0 <= result.overall_score <= 100
    assert result.components["required_skills"] == 1


def test_seniority_mentions_in_description_do_not_trigger_hard_filter():
    candidate = profile([])
    posting = job(title="Engineer", description="Collaborate with senior engineers on products.")
    result = rank_job(candidate, posting, MatchPreferences(maximum_seniority="junior"))
    assert result.eligible


def test_explicit_title_seniority_and_company_exclusion_are_hard_filters():
    candidate = profile([])
    result = rank_job(candidate, job(title="Senior Engineer"), MatchPreferences(maximum_seniority="junior", excluded_companies={"Example"}))
    assert not result.eligible
    assert len(result.exclusion_reasons) == 2


def test_weights_must_sum_to_one():
    with pytest.raises(ValidationError):
        ScoringWeights(required_skills=0.9)


def test_match_snapshot_and_evidence_are_persisted(database):
    database.execute("INSERT INTO users(id,email,role,created_at) VALUES('u','u@example.org','candidate','now')")
    database.execute("INSERT INTO candidate_profiles(id,user_id,display_name,profile_json,updated_at) VALUES('c','u','Example','{}','now')")
    database.execute("INSERT INTO jobs(id,canonical_url,content_sha256,title,company,description,status,created_at,updated_at) VALUES('j','https://example.org/jobs/1','hash','Engineer','Example','Required skills: Python','ACTIVE','now','now')")
    candidate = profile([CandidateSkill(
        name="Python", normalized_name="python", evidence_level=EvidenceLevel.DEMONSTRATED,
        evidence=[ResumeEvidence(claim="Python", category="skill", source_text="Built Python tools", page_number=1, confidence=0.9)],
    )])
    assessment = rank_job(candidate, job(description="Required skills:\nPython"))
    match_id = MatchRepository(database).save("c", "j", assessment)
    assert database.scalar("SELECT score FROM job_matches WHERE id=?", (match_id,)) == assessment.overall_score
    assert database.scalar("SELECT outcome FROM match_evidence WHERE match_id=?", (match_id,)) == "MATCH"
