"""Candidate profile persistence."""

import json
from src.recruitai.candidate.models import CandidateProfile
from src.recruitai.infrastructure.database.connection import Database


class CandidateRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def save_profile(self, profile: CandidateProfile) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                "INSERT INTO candidate_profiles(id,user_id,display_name,profile_json,updated_at) VALUES(?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET display_name=excluded.display_name, profile_json=excluded.profile_json, updated_at=excluded.updated_at",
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
