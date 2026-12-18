"""Provider-isolated discovery orchestration and persistence."""

from src.recruitai.discovery.repository import JobRepository
from src.recruitai.discovery.normalizer import canonicalize_url
from src.recruitai.discovery.sources.base import DiscoveryQuery, DiscoveryResult, JobSource, SourceError


class DiscoveryService:
    def __init__(self, sources: list[JobSource], jobs: JobRepository) -> None:
        self.sources = sources
        self.jobs = jobs

    def discover(self, query: DiscoveryQuery) -> DiscoveryResult:
        saved, errors = [], []
        for source in self.sources:
            try:
                result = source.discover(query)
                errors.extend(result.errors)
                for job in result.jobs:
                    normalized = job.model_copy(update={"canonical_url": canonicalize_url(str(job.canonical_url))})
                    self.jobs.upsert(normalized)
                    saved.append(normalized)
            except Exception as exc:
                errors.append(SourceError(source.name, "*", f"{type(exc).__name__}: {exc}"))
        return DiscoveryResult(tuple(saved), tuple(errors))
