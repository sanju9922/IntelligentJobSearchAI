"""Candidate profile extraction workflow. It does not call an external AI."""

from datetime import UTC, datetime
from pathlib import Path
import re
from src.recruitai.candidate.models import CandidateProfile, CandidateSkill, EvidenceLevel, ResumeEvidence
from src.recruitai.candidate.resume_parser import extract_pdf, section_lines, skill_evidence
from src.recruitai.candidate.resume_repository import ResumeRepository
from src.recruitai.candidate.repository import CandidateRepository
from src.recruitai.infrastructure.storage.file_storage import LocalFileStorage
from src.recruitai.shared.exceptions import ValidationFailure


class CandidateService:
    def __init__(self, candidates: CandidateRepository, resumes: ResumeRepository, storage: LocalFileStorage) -> None:
        self.candidates = candidates
        self.resumes = resumes
        self.storage = storage

    def ingest_resume(self, *, user_id: str, display_name: str, filename: str, content: bytes) -> tuple[CandidateProfile, str, bool]:
        if len(content) > self.storage.max_bytes:
            raise ValidationFailure(f"PDF must be smaller than {self.storage.max_bytes // (1024 * 1024)} MB")
        document = extract_pdf(content)
        content_hash, path = self.storage.save_pdf(filename, content)
        sections = section_lines(document)
        skills = []
        for name, original, page_number, level in skill_evidence(document):
            source = next((line for page in document.pages if page.page_number == page_number for line in page.text.splitlines() if original.lower() in line.lower()), original)
            evidence = ResumeEvidence(
                claim=name,
                category="skill",
                source_text=source.strip(),
                page_number=page_number,
                confidence=0.95 if level == "DEMONSTRATED" else 0.8,
            )
            skills.append(CandidateSkill(name=name, normalized_name=name, evidence_level=EvidenceLevel(level), evidence=[evidence]))
        profile_id = f"candidate:{user_id}"
        name = display_name.strip()
        if not name:
            name = re.sub(r"[_-]+", " ", Path(filename).stem).strip() or "Candidate"
            name = re.sub(r"\b(resume|cv)\b$", "", name, flags=re.IGNORECASE).strip() or "Candidate"
            name = name.title()
        profile = CandidateProfile(
            id=profile_id,
            user_id=user_id,
            display_name=name[:150],
            skills=skills,
            education=[{"text": line} for _, line in sections["education"]],
            experience=[{"text": line} for _, line in sections["experience"]],
            projects=[{"text": line} for _, line in sections["projects"]],
            updated_at=datetime.now(UTC),
        )
        self.candidates.save_profile(profile)
        resume_id, created = self.resumes.save(profile, content_hash, path)
        return profile, resume_id, created

    def get_profile(self, profile_id: str) -> CandidateProfile | None:
        return self.resumes.get_profile(profile_id)

    def save_profile(self, profile: CandidateProfile) -> None:
        self.resumes.save_profile(profile)
