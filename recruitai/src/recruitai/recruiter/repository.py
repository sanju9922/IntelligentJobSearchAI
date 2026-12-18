"""Recruiter-side persistence boundary."""

from src.recruitai.infrastructure.database.connection import Database


class RecruiterRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def candidate_count(self, recruiter_job_id: str) -> int:
        return int(self.database.scalar("SELECT COUNT(*) FROM recruiter_candidates WHERE recruiter_job_id=?", (recruiter_job_id,)) or 0)
