"""Application tracking rules. This records user decisions; it never submits applications."""

from datetime import UTC, datetime
from uuid import uuid4

from src.recruitai.applications.models import Application
from src.recruitai.applications.repository import ApplicationRepository
from src.recruitai.shared.enums import ApplicationStatus
from src.recruitai.shared.exceptions import ValidationFailure, NotFound

ALLOWED_TRANSITIONS = {
    ApplicationStatus.DISCOVERED: {ApplicationStatus.SHORTLISTED, ApplicationStatus.APPLIED, ApplicationStatus.IGNORED},
    ApplicationStatus.SHORTLISTED: {ApplicationStatus.APPLIED, ApplicationStatus.IGNORED, ApplicationStatus.WITHDRAWN},
    ApplicationStatus.APPLIED: {ApplicationStatus.ASSESSMENT, ApplicationStatus.INTERVIEW, ApplicationStatus.OFFER, ApplicationStatus.REJECTED, ApplicationStatus.WITHDRAWN},
    ApplicationStatus.ASSESSMENT: {ApplicationStatus.INTERVIEW, ApplicationStatus.OFFER, ApplicationStatus.REJECTED, ApplicationStatus.WITHDRAWN},
    ApplicationStatus.INTERVIEW: {ApplicationStatus.OFFER, ApplicationStatus.REJECTED, ApplicationStatus.WITHDRAWN},
    ApplicationStatus.OFFER: {ApplicationStatus.REJECTED, ApplicationStatus.WITHDRAWN},
    ApplicationStatus.REJECTED: set(),
    ApplicationStatus.WITHDRAWN: set(),
    ApplicationStatus.IGNORED: {ApplicationStatus.SHORTLISTED, ApplicationStatus.APPLIED},
}


class ApplicationService:
    def __init__(self, repository: ApplicationRepository) -> None:
        self.repository = repository

    def save_discovered(self, candidate_id: str, job_id: str) -> str:
        existing = self.repository.find_for_job(candidate_id, job_id)
        if existing:
            return str(existing[0])
        application = Application(id=str(uuid4()), candidate_id=candidate_id, job_id=job_id, updated_at=datetime.now(UTC))
        self.repository.save(application)
        return application.id

    def transition(self, application_id: str, target: ApplicationStatus, notes: str | None = None) -> None:
        row = self.repository.get(application_id)
        if not row:
            raise NotFound("Application record was not found")
        current = ApplicationStatus(row["status"])
        if target != current and target not in ALLOWED_TRANSITIONS[current]:
            raise ValidationFailure(f"Cannot move application from {current.value} to {target.value}")
        now = datetime.now(UTC)
        applied_at = row["applied_at"] or (now.isoformat() if target == ApplicationStatus.APPLIED else None)
        self.repository.database.execute(
            "UPDATE applications SET status=?,notes=?,applied_at=?,updated_at=? WHERE id=?",
            (target.value, notes if notes is not None else row["notes"], applied_at, now.isoformat(), application_id),
        )
