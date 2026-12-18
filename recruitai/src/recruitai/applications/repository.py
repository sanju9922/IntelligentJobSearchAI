"""Persistence for candidate application tracking."""

from src.recruitai.applications.models import Application
from src.recruitai.infrastructure.database.connection import Database


class ApplicationRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def save(self, application: Application) -> None:
        self.database.execute(
            "INSERT OR IGNORE INTO applications(id,candidate_id,job_id,status,notes,updated_at) VALUES(?,?,?,?,?,?)",
            (application.id, application.candidate_id, application.job_id, application.status.value, application.notes, application.updated_at.isoformat()),
        )

    def find_for_job(self, candidate_id: str, job_id: str):
        return self.database.execute("SELECT id FROM applications WHERE candidate_id=? AND job_id=?", (candidate_id, job_id)).fetchone()

    def get(self, application_id: str):
        return self.database.execute("SELECT * FROM applications WHERE id=?", (application_id,)).fetchone()

    def list_for_candidate(self, candidate_id: str) -> list[dict]:
        rows = self.database.execute(
            "SELECT a.id,a.status,a.notes,a.updated_at,j.title,j.company,j.canonical_url "
            "FROM applications a JOIN jobs j ON j.id=a.job_id WHERE a.candidate_id=? ORDER BY a.updated_at DESC",
            (candidate_id,),
        ).fetchall()
        return [dict(row) for row in rows]
