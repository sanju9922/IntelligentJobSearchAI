from datetime import UTC, datetime

import pytest

from src.recruitai.candidate.models import CandidateProfile
from src.recruitai.discovery.models import JobRecord
from src.recruitai.matching.embeddings import EmbeddingBudgetExceeded, EmbeddingService, GeminiEmbeddingProvider


def sample_profile(name="Candidate"):
    return CandidateProfile(id="c", user_id="u", display_name=name, skills=[], updated_at=datetime.now(UTC))


def sample_job(url, title):
    return JobRecord(title=title, company="Example", description="Build software", canonical_url=url,
                     source_url=url, source_name="test")


class FakeProvider:
    def __init__(self):
        self.calls = []

    def embed_texts(self, texts, model):
        self.calls.append((list(texts), model))
        return [[1.0, float(index)] for index, _ in enumerate(texts)]


def test_embedding_batches_jobs_and_reuses_content_hash_cache(database):
    provider = FakeProvider()
    service = EmbeddingService(database, provider, "fake-model", daily_request_budget=2)
    profile = sample_profile()
    jobs = [sample_job("https://example.org/1", "Backend Engineer"), sample_job("https://example.org/2", "Data Engineer")]
    first = service.similarities(profile, jobs)
    second = service.similarities(profile, jobs)
    assert len(first) == 2 and first == second
    assert len(provider.calls) == 1
    assert len(provider.calls[0][0]) == 3
    assert database.scalar("SELECT COUNT(*) FROM job_embeddings") == 3
    assert database.scalar("SELECT COUNT(*) FROM model_usage") == 1


def test_embedding_budget_blocks_new_uncached_content(database):
    service = EmbeddingService(database, FakeProvider(), "fake-model", daily_request_budget=1)
    service.similarity(sample_profile(), sample_job("https://example.org/1", "Engineer"))
    with pytest.raises(EmbeddingBudgetExceeded):
        service.similarity(sample_profile("Different Profile"), sample_job("https://example.org/2", "Another Engineer"))


def test_google_sdk_adapter_configures_current_documented_embedding_client():
    provider = GeminiEmbeddingProvider("test-key", minimum_interval_seconds=0)
    config = provider.types.EmbedContentConfig(task_type="SEMANTIC_SIMILARITY")
    assert callable(provider.client.models.embed_content)
    assert config.task_type == "SEMANTIC_SIMILARITY"
    provider.close()
