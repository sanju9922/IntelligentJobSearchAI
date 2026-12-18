"""Greenhouse public job-board adapter; requires an employer board token."""

from datetime import UTC, datetime
from urllib.parse import quote

from src.recruitai.discovery.models import JobRecord
from src.recruitai.discovery.sources.base import DiscoveryQuery, DiscoveryResult, JsonFetcher, SourceError, clean_description, fetch_json, is_relevant


class GreenhouseSource:
    name = "greenhouse"

    def __init__(self, fetcher: JsonFetcher = fetch_json) -> None:
        self.fetcher = fetcher

    def discover(self, query: DiscoveryQuery) -> DiscoveryResult:
        jobs, errors = [], []
        for board in query.greenhouse_boards:
            try:
                payload = self.fetcher(f"https://boards-api.greenhouse.io/v1/boards/{quote(board, safe='')}/jobs?content=true")
                for item in payload.get("jobs", [])[:query.max_results_per_board]:
                    location = item.get("location") or {}
                    description = clean_description(item.get("content"))
                    if not item.get("title") or not description or not item.get("absolute_url"):
                        continue
                    job = JobRecord(
                        title=item["title"], company=query.company_names.get(board, board.replace("-", " ").title()),
                        location=location.get("name"), description=description,
                        canonical_url=item["absolute_url"], source_url=item["absolute_url"],
                        source_name=self.name,
                        publication_date=_parse_date(item.get("updated_at")),
                    )
                    if is_relevant(job, query):
                        jobs.append(job)
            except Exception as exc:
                errors.append(SourceError(self.name, board, f"{type(exc).__name__}: {exc}"))
        return DiscoveryResult(tuple(jobs), tuple(errors))


def _parse_date(value: str | None):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return None
