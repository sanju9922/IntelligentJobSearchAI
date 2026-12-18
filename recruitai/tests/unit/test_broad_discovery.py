import json

from src.recruitai.discovery.sources.base import DiscoveryQuery
from src.recruitai.discovery.sources.jobspy_source import JobSpySource
from src.recruitai.discovery.sources.search_source import CareerSearchSource, extract_jobpostings


def test_jobspy_results_are_normalized_and_google_uses_its_own_query_parameter():
    calls = []

    def scrape(**kwargs):
        calls.append(kwargs)
        return [{
            "title": "Python Developer", "company": "Example", "location": "Remote",
            "description": "Build Python services", "job_url": "https://jobs.example.test/1",
            "site": kwargs["site_name"][0], "date_posted": "2026-12-01",
        }]

    result = JobSpySource(scrape).discover(DiscoveryQuery(
        role_terms=("Python Developer",), location="Remote", search_sites=("indeed", "google"),
    ))

    assert len(result.jobs) == 2
    assert not result.errors
    assert calls[0]["search_term"] == "Python Developer"
    assert calls[1]["google_search_term"] == "Python Developer jobs Remote"
    assert "proxies" not in calls[0] and "proxies" not in calls[1]
    assert result.jobs[0].company == "Example"


def test_search_crawls_only_robots_allowed_public_result_and_extracts_jobposting(monkeypatch):
    from src.recruitai.discovery.sources import search_source

    page = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": "Python Developer",
        "description": "Build Python services and REST APIs.",
        "datePosted": "2026-12-01",
        "hiringOrganization": {"name": "Example Company"},
        "jobLocation": {"address": {"addressLocality": "Remote"}},
        "url": "https://careers.example.test/jobs/1",
    }
    html = f'<script type="application/ld+json">{json.dumps(page)}</script>'
    monkeypatch.setattr(search_source, "_public_http_url", lambda _url: True)
    crawled = []
    source = CareerSearchSource(
        search=lambda query, limit: [{"href": "https://careers.example.test/jobs/1", "title": query}],
        crawl=lambda url: crawled.append(url) or html,
        robots=lambda _url: True,
    )

    result = source.discover(DiscoveryQuery(role_terms=("Python Developer",), web_search_enabled=True))

    assert len(result.jobs) == 1
    assert result.jobs[0].company == "Example Company"
    assert result.jobs[0].source_name == "career_page"
    assert crawled == ["https://careers.example.test/jobs/1"]
    assert extract_jobpostings("<html></html>", "https://careers.example.test") == []
