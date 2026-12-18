"""Broad public job-board search using JobSpy; no proxy or access-control bypass."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Callable

from src.recruitai.discovery.models import JobRecord
from src.recruitai.discovery.sources.base import DiscoveryQuery, DiscoveryResult, SourceError, is_relevant


SUPPORTED_SITES = {"linkedin", "indeed", "zip_recruiter", "glassdoor", "google", "seek", "naukri", "hellowork", "bayt", "bdjobs"}


def _value(row: dict[str, Any], *names: str, default: Any = None) -> Any:
    for name in names:
        value = row.get(name)
        if value is not None and str(value).strip() and str(value).lower() not in {"nan", "nat", "none"}:
            return value
    return default


class JobSpySource:
    name = "jobspy"

    def __init__(self, scrape: Callable[..., Any] | None = None) -> None:
        self._scrape = scrape

    def _get_scraper(self):
        if self._scrape is None:
            try:
                from jobspy import scrape_jobs
            except ImportError as exc:
                raise RuntimeError("Install python-jobspy to enable cross-board discovery") from exc
            self._scrape = scrape_jobs
        return self._scrape

    def discover(self, query: DiscoveryQuery) -> DiscoveryResult:
        if not query.role_terms:
            return DiscoveryResult((), (SourceError(self.name, "*", "Provide at least one role search term"),))
        sites = [site for site in query.search_sites if site in SUPPORTED_SITES]
        if not sites:
            return DiscoveryResult((), (SourceError(self.name, "*", "No supported job boards selected"),))
        jobs, errors = [], []
        for term in query.role_terms[:8]:
            runs = []
            non_google_sites = [site for site in sites if site != "google"]
            if non_google_sites:
                runs.append((non_google_sites, {"search_term": term, "location": query.location}))
            if "google" in sites:
                google_query = f"{term} jobs {query.location or ''}".strip()
                runs.append((["google"], {"google_search_term": google_query}))
            for selected_sites, search_args in runs:
                try:
                    frame = self._get_scraper()(
                        site_name=selected_sites,
                        **search_args,
                        results_wanted=min(max(query.max_results_per_search, 1), 100),
                        verbose=0,
                        fetch_description=False,
                    )
                    records = frame.to_dict("records") if hasattr(frame, "to_dict") else list(frame) if frame is not None else []
                    for row in records:
                        url = _value(row, "job_url", "job_url_direct")
                        title = _value(row, "title")
                        if not url or not title:
                            continue
                        try:
                            posted = _value(row, "date_posted")
                            if hasattr(posted, "to_pydatetime"):
                                posted = posted.to_pydatetime()
                            if isinstance(posted, date) and not isinstance(posted, datetime):
                                posted = datetime.combine(posted, datetime.min.time())
                            if isinstance(posted, str):
                                posted = datetime.fromisoformat(posted.replace("Z", "+00:00"))
                            record = JobRecord(
                                title=str(title)[:250], company=str(_value(row, "company", default="Unknown employer"))[:250],
                                location=str(_value(row, "location"))[:250] if _value(row, "location") else None,
                                employment_type=str(_value(row, "job_type")) if _value(row, "job_type") else None,
                                description=str(_value(row, "description", default="Job board did not provide a description."))[:100000],
                                canonical_url=str(url), source_url=str(_value(row, "job_url", default=url)),
                                source_name=f"jobspy:{_value(row, 'site', default='board')}", publication_date=posted,
                            )
                            if is_relevant(record, query):
                                jobs.append(record)
                        except (ValueError, TypeError):
                            continue
                except Exception as exc:
                    errors.append(SourceError(self.name, f"{','.join(selected_sites)}:{term}"[:100], type(exc).__name__))
        return DiscoveryResult(tuple(jobs), tuple(errors))
