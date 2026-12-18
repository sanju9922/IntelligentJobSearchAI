"""Resume metadata and source evidence persistence."""

from uuid import uuid4

from src.recruitai.candidate.models import CandidateProfile
from src.recruitai.infrastructure.database.connection import Database


class ResumeRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def save(self, profile: CandidateProfile, content_hash: str, stored_path: str) -> tuple[str, bool]:
        existing = self.database.execute(
            "SELECT id FROM resumes WHERE candidate_id=? AND content_sha256=?", (profile.id, content_hash)
        ).fetchone()
        if existing:
            return str(existing[0]), False
        resume_id = str(uuid4())
        with self.database.transaction() as connection:
            connection.execute(
                "INSERT INTO resumes(id,candidate_id,content_sha256,stored_path,parsed_profile_json,parse_status,created_at) "
                "VALUES(?,?,?,?,?,'PARSED',strftime('%Y-%m-%dT%H:%M:%fZ','now'))",
                (resume_id, profile.id, content_hash, stored_path, profile.model_dump_json()),
            )
            for skill in profile.skills:
                for evidence in skill.evidence:
                    connection.execute(
                        "INSERT INTO resume_evidence(id,resume_id,claim,category,source_text,page_number,confidence) VALUES(?,?,?,?,?,?,?)",
                        (str(uuid4()), resume_id, skill.name, skill.evidence_level.value, evidence.source_text, evidence.page_number, evidence.confidence),
                    )
        return resume_id, True

    def save_profile(self, profile: CandidateProfile) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                "INSERT INTO candidate_profiles(id,user_id,display_name,profile_json,updated_at) VALUES(?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET display_name=excluded.display_name,profile_json=excluded.profile_json,updated_at=excluded.updated_at",
                (profile.id, profile.user_id, profile.display_name, profile.model_dump_json(), profile.updated_at.isoformat()),
            )
            connection.execute("DELETE FROM candidate_skills WHERE candidate_id=?", (profile.id,))
            connection.executemany(
                "INSERT INTO candidate_skills(candidate_id,normalized_name,display_name,evidence_level) VALUES(?,?,?,?)",
                [(profile.id, skill.normalized_name, skill.name, skill.evidence_level.value) for skill in profile.skills],
            )

    def get_profile(self, profile_id: str) -> CandidateProfile | None:
        row = self.database.execute("SELECT profile_json FROM candidate_profiles WHERE id=?", (profile_id,)).fetchone()
        return CandidateProfile.model_validate_json(row[0]) if row else None
