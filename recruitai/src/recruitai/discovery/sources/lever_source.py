"""Lever published-postings adapter; only public postings are returned."""

from datetime import UTC, datetime
from urllib.parse import quote

from src.recruitai.discovery.models import JobRecord
from src.recruitai.discovery.sources.base import DiscoveryQuery, DiscoveryResult, JsonFetcher, SourceError, clean_description, fetch_json, is_relevant


class LeverSource:
    name = "lever"

    def __init__(self, fetcher: JsonFetcher = fetch_json) -> None:
        self.fetcher = fetcher

    def discover(self, query: DiscoveryQuery) -> DiscoveryResult:
        jobs, errors = [], []
        for site in query.lever_sites:
            try:
                payload = self.fetcher(f"https://api.lever.co/v0/postings/{quote(site, safe='')}?mode=json")
                for item in payload[:query.max_results_per_board]:
                    categories = item.get("categories") or {}
                    description = clean_description(item.get("descriptionPlain") or item.get("description"))
                    url = item.get("hostedUrl") or item.get("applyUrl")
                    if not item.get("text") or not description or not url:
                        continue
                    created = item.get("createdAt")
                    published = datetime.fromtimestamp(created / 1000, UTC) if isinstance(created, (int, float)) else None
                    job = JobRecord(
                        title=item["text"], company=query.company_names.get(site, site.replace("-", " ").title()),
                        location=categories.get("location"), employment_type=categories.get("commitment"),
                        description=description, canonical_url=url, source_url=url,
                        source_name=self.name, publication_date=published,
                    )
                    if is_relevant(job, query):
                        jobs.append(job)
            except Exception as exc:
                errors.append(SourceError(self.name, site, f"{type(exc).__name__}: {exc}"))
        return DiscoveryResult(tuple(jobs), tuple(errors))
