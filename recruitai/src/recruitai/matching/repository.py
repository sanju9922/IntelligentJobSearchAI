"""Persist match scores and their evidence as replaceable, idempotent snapshots."""

import json
from datetime import UTC, datetime
from uuid import uuid4

from src.recruitai.infrastructure.database.connection import Database
from src.recruitai.matching.models import EvidenceOutcome, MatchAssessment


class MatchRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def save(self, candidate_id: str, job_id: str, assessment: MatchAssessment) -> str:
        existing = self.database.execute(
            "SELECT id FROM job_matches WHERE candidate_id=? AND job_id=?", (candidate_id, job_id)
        ).fetchone()
        match_id = str(existing[0]) if existing else str(uuid4())
        now = datetime.now(UTC).isoformat()
        breakdown = {"components": assessment.components, "eligible": assessment.eligible,
                     "exclusion_reasons": assessment.exclusion_reasons, "explanation": assessment.explanation}
        with self.database.transaction() as connection:
            connection.execute(
                "INSERT INTO job_matches(id,candidate_id,job_id,score,breakdown_json,created_at) VALUES(?,?,?,?,?,?) "
                "ON CONFLICT(candidate_id,job_id) DO UPDATE SET score=excluded.score,breakdown_json=excluded.breakdown_json,created_at=excluded.created_at",
                (match_id, candidate_id, job_id, assessment.overall_score, json.dumps(breakdown), now),
            )
            connection.execute("DELETE FROM match_evidence WHERE match_id=?", (match_id,))
            for item in assessment.evidence:
                outcome = "MATCH" if item.outcome == EvidenceOutcome.DEMONSTRATED else item.outcome.value
                connection.execute(
                    "INSERT INTO match_evidence(id,match_id,requirement,candidate_evidence,source_reference,outcome,confidence) VALUES(?,?,?,?,?,?,?)",
                    (str(uuid4()), match_id, item.requirement, item.candidate_evidence,
                     f"page:{item.page_number}" if item.page_number else None, outcome, item.confidence),
                )
        return match_id
