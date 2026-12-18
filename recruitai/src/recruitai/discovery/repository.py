"""Idempotent storage for normalized jobs."""

import hashlib
from datetime import UTC, datetime
from uuid import uuid4

from src.recruitai.discovery.models import JobRecord
from src.recruitai.infrastructure.database.connection import Database


class JobRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def upsert(self, job: JobRecord) -> str:
        now = datetime.now(UTC).isoformat()
        fingerprint = " ".join(" ".join((job.company, job.title, job.location or "", job.description)).lower().split())
        content_hash = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
        existing_url = self.database.execute("SELECT id FROM jobs WHERE canonical_url=?", (str(job.canonical_url),)).fetchone()
        existing_content = None if existing_url else self.database.execute("SELECT id FROM jobs WHERE content_sha256=?", (content_hash,)).fetchone()
        existing = existing_url or existing_content
        job_id = existing[0] if existing else str(uuid4())
        with self.database.transaction() as connection:
            if not existing_content:
                connection.execute(
                    "INSERT INTO jobs(id,canonical_url,content_sha256,title,company,location,employment_type,seniority,description,publication_date,last_verified_at,status,created_at,updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,'ACTIVE',?,?) ON CONFLICT(canonical_url) DO UPDATE SET content_sha256=excluded.content_sha256,title=excluded.title,company=excluded.company,location=excluded.location,employment_type=excluded.employment_type,seniority=excluded.seniority,description=excluded.description,last_verified_at=excluded.last_verified_at,updated_at=excluded.updated_at,status='ACTIVE'",
                    (job_id, str(job.canonical_url), content_hash, job.title, job.company, job.location, job.employment_type, job.seniority, job.description, job.publication_date.isoformat() if job.publication_date else None, now, now, now),
                )
            else:
                connection.execute("UPDATE jobs SET last_verified_at=?,updated_at=? WHERE id=?", (now, now, job_id))
            connection.execute(
                "INSERT OR IGNORE INTO job_sources(id,job_id,source_name,source_url,discovered_at) VALUES(?,?,?,?,?)",
                (str(uuid4()), job_id, job.source_name, str(job.source_url), now),
            )
        return job_id
