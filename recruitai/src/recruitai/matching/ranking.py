"""Explainable weighted score built from deterministic evidence."""

from __future__ import annotations

import re

from src.recruitai.candidate.models import CandidateProfile
from src.recruitai.discovery.models import JobRecord
from src.recruitai.matching.evidence import assess_requirement
from src.recruitai.matching.hard_filters import filter_reasons
from src.recruitai.matching.models import (
    EvidenceOutcome, MatchAssessment, MatchEvidence, MatchPreferences,
    RequirementKind, ScoringWeights,
)
from src.recruitai.matching.skill_extractor import extract_job_requirements


def _coverage(evidence: list[MatchEvidence]) -> float:
    if not evidence:
        return 0.5
    values = {EvidenceOutcome.DEMONSTRATED: 1.0, EvidenceOutcome.PARTIAL: 0.5,
              EvidenceOutcome.VERIFY: 0.25, EvidenceOutcome.NOT_FOUND: 0.0}
    return sum(values[item.outcome] for item in evidence) / len(evidence)


def _token_set(text: str) -> set[str]:
    stop = {"the", "and", "with", "for", "from", "into", "this", "that", "will", "have", "you", "our", "are", "your", "must", "ability", "work", "team"}
    return {token for token in re.findall(r"[a-z][a-z0-9+#.]{2,}", text.casefold()) if token not in stop}


def rank_job(
    profile: CandidateProfile,
    job: JobRecord,
    preferences: MatchPreferences | None = None,
    weights: ScoringWeights | None = None,
    semantic_similarity: float | None = None,
) -> MatchAssessment:
    preferences = preferences or MatchPreferences()
    weights = weights or ScoringWeights()
    requirements = extract_job_requirements(job.description)
    required = [item for item in requirements if item.kind == RequirementKind.REQUIRED]
    preferred = [item for item in requirements if item.kind == RequirementKind.PREFERRED]
    evidence = [assess_requirement(profile, item) for item in requirements]
    by_name = {item.requirement: item for item in evidence}
    required_score = _coverage([by_name[item.name] for item in required])
    preferred_score = _coverage([by_name[item.name] for item in preferred])

    candidate_experience = " ".join(item.get("text", "") for item in profile.experience)
    job_tokens = _token_set(job.description)
    candidate_tokens = _token_set(candidate_experience)
    overlap = len(job_tokens & candidate_tokens) / len(job_tokens | candidate_tokens) if job_tokens and candidate_tokens else 0.5
    responsibility_score = min(1.0, overlap * 2.0)
    if semantic_similarity is not None:
        if not 0 <= semantic_similarity <= 1:
            raise ValueError("semantic_similarity must be between 0 and 1")
        responsibility_score = 0.5 * responsibility_score + 0.5 * semantic_similarity

    project_text = " ".join(item.get("text", "") for item in profile.projects).casefold()
    project_reqs = required or preferred
    project_score = (
        sum(item.normalized_name in project_text for item in project_reqs) / len(project_reqs)
        if project_reqs else 0.5
    )
    experience_score = 0.5  # Neutral when structured experience-duration data is unavailable.
    location_score = 1.0
    if preferences.location:
        location = (job.location or "").casefold()
        location_score = 1.0 if preferences.location.casefold() in location or "remote" in location else 0.0
    elif preferences.remote_only:
        location_score = 1.0 if "remote" in (job.location or "").casefold() else 0.0

    components = {
        "required_skills": required_score,
        "experience": experience_score,
        "responsibility": responsibility_score,
        "project_relevance": project_score,
        "preferred_skills": preferred_score,
        "preferences": location_score,
    }
    weighted = sum(components[name] * getattr(weights, name) for name in components)
    reasons = filter_reasons(job, preferences)
    explanation = [f"{name.replace('_', ' ').title()}: {score:.0%}" for name, score in components.items()]
    if not required and not preferred:
        explanation.append("No explicitly required or preferred skills could be identified; skill components use a neutral score.")
    explanation.append("Experience duration is unknown and contributes a neutral score.")
    if semantic_similarity is not None:
        explanation.append(f"Semantic relevance (Gemini embeddings): {semantic_similarity:.0%}.")
    explanation.extend(reasons)
    return MatchAssessment(
        eligible=not reasons,
        overall_score=round(weighted * 100, 2),
        components=components,
        exclusion_reasons=reasons,
        evidence=evidence,
        explanation=explanation,
    )
