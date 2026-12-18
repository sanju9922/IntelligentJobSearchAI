"""Stable content fingerprints used with URL uniqueness to deduplicate portals."""

import hashlib
import re
import unicodedata

from src.recruitai.discovery.models import JobRecord
from src.recruitai.discovery.normalizer import canonicalize_url


def fingerprint(job: JobRecord) -> str:
    parts = [job.company, job.title, job.location or "", job.description]
    normalized = " ".join(" ".join(unicodedata.normalize("NFKC", part).casefold().split()) for part in parts)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def normalize_job(job: JobRecord) -> JobRecord:
    return job.model_copy(update={"canonical_url": canonicalize_url(str(job.canonical_url))})
