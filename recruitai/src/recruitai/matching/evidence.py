"""Trace job requirements to explicit candidate resume evidence."""

from src.recruitai.candidate.models import CandidateProfile, EvidenceLevel
from src.recruitai.matching.models import EvidenceOutcome, JobRequirement, MatchEvidence


def assess_requirement(profile: CandidateProfile, requirement: JobRequirement) -> MatchEvidence:
    skill = next((item for item in profile.skills if item.normalized_name == requirement.normalized_name), None)
    if skill is None or skill.evidence_level == EvidenceLevel.NOT_FOUND:
        return MatchEvidence(requirement=requirement.name, outcome=EvidenceOutcome.NOT_FOUND, confidence=0.7,
                             explanation="No supporting statement was found in the resume; this does not mean the candidate lacks the skill.")
    source = skill.evidence[0] if skill.evidence else None
    if skill.evidence_level == EvidenceLevel.DEMONSTRATED and source:
        outcome, confidence = EvidenceOutcome.DEMONSTRATED, source.confidence
    elif skill.evidence_level == EvidenceLevel.MENTIONED and source:
        outcome, confidence = EvidenceOutcome.PARTIAL, min(source.confidence, 0.7)
    else:
        outcome, confidence = EvidenceOutcome.VERIFY, 0.4
    return MatchEvidence(requirement=requirement.name, outcome=outcome,
                         candidate_evidence=source.source_text if source else None,
                         page_number=source.page_number if source else None, confidence=confidence,
                         explanation="Matched to resume evidence." if outcome == EvidenceOutcome.DEMONSTRATED else "The skill is mentioned or needs human verification.")
