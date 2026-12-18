from src.recruitai.discovery.deduplicator import normalize_job
from src.recruitai.discovery.models import JobRecord
from src.recruitai.discovery.normalizer import canonicalize_url
from src.recruitai.discovery.repository import JobRepository
from src.recruitai.discovery.service import DiscoveryService
from src.recruitai.discovery.sources.ashby_source import AshbySource
from src.recruitai.discovery.sources.base import DiscoveryQuery, DiscoveryResult, SourceError
from src.recruitai.discovery.sources.greenhouse_source import GreenhouseSource
from src.recruitai.discovery.sources.lever_source import LeverSource


def test_url_canonicalization_removes_tracking_and_fragment():
    assert canonicalize_url("HTTPS://Jobs.Example.com/role/?utm_source=x&id=42#apply") == "https://jobs.example.com/role?id=42"


def test_greenhouse_source_normalizes_and_filters_jobs():
    source = GreenhouseSource(fetcher=lambda _: {"jobs": [{
        "title": "Python Engineer", "absolute_url": "https://boards.greenhouse.io/acme/jobs/1",
        "location": {"name": "Remote"}, "content": "<p>Build Python services</p>",
    }]})
    result = source.discover(DiscoveryQuery(greenhouse_boards=("acme",), role_terms=("python",)))
    assert len(result.jobs) == 1
    assert result.jobs[0].description == "Build Python services"


def test_lever_and_ashby_parse_public_job_shapes():
    lever = LeverSource(fetcher=lambda _: [{"text": "Engineer", "hostedUrl": "https://jobs.lever.co/acme/1", "description": "<b>Python</b>", "categories": {"location": "Remote"}}])
    ashby = AshbySource(fetcher=lambda _: {"jobs": [{"title": "Engineer", "jobUrl": "https://jobs.ashbyhq.com/acme/1", "descriptionPlain": "Build APIs", "location": "Remote"}]})
    assert lever.discover(DiscoveryQuery(lever_sites=("acme",))).jobs[0].description == "Python"
    assert ashby.discover(DiscoveryQuery(ashby_boards=("acme",))).jobs[0].company == "Acme"


def test_source_failure_does_not_block_other_sources(database):
    class Broken:
        name = "broken"
        def discover(self, query):
            raise TimeoutError("offline")
    class Healthy:
        name = "healthy"
        def discover(self, query):
            job = JobRecord(title="Engineer", company="A", description="Python", canonical_url="https://a.example/jobs/1", source_url="https://a.example/jobs/1", source_name="healthy")
            return DiscoveryResult((job,), ())
    result = DiscoveryService([Broken(), Healthy()], JobRepository(database)).discover(DiscoveryQuery())
    assert len(result.jobs) == 1 and len(result.errors) == 1
    assert database.scalar("SELECT COUNT(*) FROM jobs") == 1


def test_same_job_from_two_portals_deduplicates_on_content(database):
    repository = JobRepository(database)
    first = JobRecord(title="Engineer", company="Example", location="Remote", description="Build products", canonical_url="https://portal-a.example/jobs/1", source_url="https://portal-a.example/jobs/1", source_name="a")
    second = first.model_copy(update={"canonical_url": "https://portal-b.example/jobs/2", "source_url": "https://portal-b.example/jobs/2", "source_name": "b"})
    first_id = repository.upsert(normalize_job(first))
    second_id = repository.upsert(normalize_job(second))
    assert first_id == second_id
    assert database.scalar("SELECT COUNT(*) FROM jobs") == 1
    assert database.scalar("SELECT COUNT(*) FROM job_sources") == 2
