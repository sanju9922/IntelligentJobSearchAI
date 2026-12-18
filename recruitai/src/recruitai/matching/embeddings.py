"""Optional cached Gemini embeddings with bounded calls and daily request budgeting."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import random
import threading
import time
from datetime import UTC, datetime
from typing import Protocol, Sequence
from uuid import uuid4

import numpy as np

from src.recruitai.candidate.models import CandidateProfile
from src.recruitai.discovery.models import JobRecord
from src.recruitai.infrastructure.database.connection import Database
from src.recruitai.shared.exceptions import RecruitAIError

logger = logging.getLogger(__name__)


class EmbeddingUnavailable(RecruitAIError):
    """Raised when embeddings cannot be requested or safely used."""


class EmbeddingBudgetExceeded(EmbeddingUnavailable):
    """Raised after the configured number of daily model requests is reached."""


class EmbeddingProvider(Protocol):
    def embed_texts(self, texts: Sequence[str], model: str) -> list[list[float]]: ...


class GeminiEmbeddingProvider:
    """Official google-genai adapter. It sends text only when explicitly invoked."""

    def __init__(self, api_key: str, minimum_interval_seconds: float = 1.0) -> None:
        if not api_key.strip():
            raise EmbeddingUnavailable("Gemini API key is not configured")
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise EmbeddingUnavailable("Install the pinned google-genai dependency to use Gemini embeddings") from exc
        self.types = types
        self.client = genai.Client(api_key=api_key, http_options=types.HttpOptions(api_version="v1beta"))
        self._lock = threading.Lock()
        self._minimum_interval = max(0.0, minimum_interval_seconds)
        self._last_request_at = 0.0

    def embed_texts(self, texts: Sequence[str], model: str) -> list[list[float]]:
        if not texts:
            return []
        for attempt in range(3):
            try:
                with self._lock:
                    remaining = self._minimum_interval - (time.monotonic() - self._last_request_at)
                    if remaining > 0:
                        time.sleep(remaining)
                    result = self.client.models.embed_content(
                        model=model,
                        contents=list(texts),
                        config=self.types.EmbedContentConfig(task_type="SEMANTIC_SIMILARITY"),
                    )
                    self._last_request_at = time.monotonic()
                vectors = [list(item.values or []) for item in (result.embeddings or [])]
                if len(vectors) != len(texts) or any(not vector for vector in vectors):
                    raise EmbeddingUnavailable("Gemini returned an incomplete embedding batch")
                return vectors
            except EmbeddingUnavailable:
                raise
            except Exception as exc:
                status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
                transient = status == 429 or (isinstance(status, int) and status >= 500)
                if not transient or attempt == 2:
                    logger.warning("Gemini embedding request failed (%s)", type(exc).__name__)
                    raise EmbeddingUnavailable(f"Gemini embedding request failed: {type(exc).__name__}") from exc
                time.sleep(min(8.0, 0.5 * (2**attempt)) + random.uniform(0, 0.25))
        raise EmbeddingUnavailable("Gemini embedding request failed")

    def close(self) -> None:
        self.client.close()


def _candidate_text(profile: CandidateProfile) -> str:
    skills = ", ".join(sorted({skill.normalized_name for skill in profile.skills}))
    experience = "\n".join(item.get("text", "") for item in profile.experience)
    projects = "\n".join(item.get("text", "") for item in profile.projects)
    return f"Skills: {skills}\nExperience: {experience}\nProjects: {projects}"[:20_000]


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class EmbeddingService:
    def __init__(self, database: Database, provider: EmbeddingProvider, model: str, daily_request_budget: int = 100) -> None:
        self.database = database
        self.provider = provider
        self.model = model
        self.daily_request_budget = max(0, daily_request_budget)

    def similarities(self, profile: CandidateProfile, jobs: Sequence[JobRecord]) -> list[float]:
        if not jobs:
            return []
        texts = [_candidate_text(profile)] + [
            f"Title: {job.title}\nCompany: {job.company}\nDescription: {job.description}"[:20_000]
            for job in jobs
        ]
        hashes = [_hash(text) for text in texts]
        hash_to_text = dict(zip(hashes, texts, strict=True))
        vector_by_hash: dict[str, list[float]] = {}
        for content_hash in dict.fromkeys(hashes):
            row = self.database.execute(
                "SELECT vector_json FROM job_embeddings WHERE content_sha256=? AND model_name=?",
                (content_hash, self.model),
            ).fetchone()
            if row:
                vector_by_hash[content_hash] = json.loads(row[0])
        missing = [content_hash for content_hash in hash_to_text if content_hash not in vector_by_hash]
        batch_size = 16
        for start in range(0, len(missing), batch_size):
            batch_hashes = missing[start:start + batch_size]
            batch = [hash_to_text[content_hash] for content_hash in batch_hashes]
            self._reserve_daily_request(len(batch), sum(len(text) for text in batch))
            computed = self.provider.embed_texts(batch, self.model)
            if len(computed) != len(batch_hashes):
                raise EmbeddingUnavailable("Embedding provider returned the wrong batch size")
            checked: list[list[float]] = []
            for vector in computed:
                if not vector or any(not math.isfinite(float(value)) for value in vector):
                    raise EmbeddingUnavailable("Embedding contains invalid values")
                checked.append([float(value) for value in vector])
            if len({len(vector) for vector in checked}) != 1:
                raise EmbeddingUnavailable("Embedding vectors have inconsistent dimensions")
            vector_by_hash.update(zip(batch_hashes, checked, strict=True))
            with self.database.transaction() as connection:
                for content_hash, vector in zip(batch_hashes, checked, strict=True):
                    connection.execute(
                        "INSERT OR IGNORE INTO job_embeddings(content_sha256,model_name,vector_json,created_at) VALUES(?,?,?,?)",
                        (content_hash, self.model, json.dumps(vector), datetime.now(UTC).isoformat()),
                    )
        candidate_vector = vector_by_hash[hashes[0]]
        scores = []
        for content_hash in hashes[1:]:
            left = np.asarray(candidate_vector, dtype=np.float64)
            right = np.asarray(vector_by_hash[content_hash], dtype=np.float64)
            denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
            if denominator == 0 or left.shape != right.shape:
                raise EmbeddingUnavailable("Embedding vectors cannot be compared")
            scores.append(round(min(1.0, max(0.0, float(np.dot(left, right) / denominator))), 4))
        return scores

    def similarity(self, profile: CandidateProfile, job: JobRecord) -> float:
        return self.similarities(profile, [job])[0]

    def _reserve_daily_request(self, input_items: int, input_characters: int) -> None:
        if self.daily_request_budget == 0:
            raise EmbeddingBudgetExceeded("Gemini daily request budget is disabled")
        now = datetime.now(UTC)
        with self.database.transaction() as connection:
            used = connection.execute(
                "SELECT COUNT(*) FROM model_usage WHERE provider='gemini' AND operation='embedding' AND substr(created_at,1,10)=?",
                (now.date().isoformat(),),
            ).fetchone()[0]
            if used >= self.daily_request_budget:
                raise EmbeddingBudgetExceeded("Configured daily Gemini request budget has been reached")
            connection.execute(
                "INSERT INTO model_usage(id,provider,model_name,operation,input_items,input_characters,created_at) VALUES(?,?,?,?,?,?,?)",
                (str(uuid4()), "gemini", self.model, "embedding", input_items, input_characters, now.isoformat()),
            )
