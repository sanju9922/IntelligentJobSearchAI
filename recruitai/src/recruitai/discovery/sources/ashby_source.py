"""Ashby public job-board adapter; requires a public board name."""

from datetime import UTC, datetime
from urllib.parse import quote

from src.recruitai.discovery.models import JobRecord
from src.recruitai.discovery.sources.base import DiscoveryQuery, DiscoveryResult, JsonFetcher, SourceError, clean_description, fetch_json, is_relevant


class AshbySource:
    name = "ashby"

    def __init__(self, fetcher: JsonFetcher = fetch_json) -> None:
        self.fetcher = fetcher

    def discover(self, query: DiscoveryQuery) -> DiscoveryResult:
        jobs, errors = [], []
        for board in query.ashby_boards:
            try:
                payload = self.fetcher(f"https://api.ashbyhq.com/posting-api/job-board/{quote(board, safe='')}?includeCompensation=true")
                for item in payload.get("jobs", [])[:query.max_results_per_board]:
                    description = clean_description(item.get("descriptionPlain") or item.get("descriptionHtml"))
                    url = item.get("jobUrl")
                    if not item.get("title") or not description or not url:
                        continue
                    published = None
                    if item.get("publishedAt"):
                        try:
                            published = datetime.fromisoformat(item["publishedAt"].replace("Z", "+00:00")).astimezone(UTC)
                        except ValueError:
                            pass
                    job = JobRecord(
                        title=item["title"], company=query.company_names.get(board, board.replace("-", " ").title()),
                        location=item.get("location"), employment_type=item.get("employmentType"),
                        description=description, canonical_url=url, source_url=url,
                        source_name=self.name, publication_date=published,
                    )
                    if is_relevant(job, query):
                        jobs.append(job)
            except Exception as exc:
                errors.append(SourceError(self.name, board, f"{type(exc).__name__}: {exc}"))
        return DiscoveryResult(tuple(jobs), tuple(errors))
