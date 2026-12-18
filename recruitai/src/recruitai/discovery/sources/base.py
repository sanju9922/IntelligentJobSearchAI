"""Contracts and shared safe parsing for discovery providers."""

from __future__ import annotations

import json
import random
import re
import time
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any, Callable, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from src.recruitai.discovery.models import JobRecord


@dataclass(frozen=True, slots=True)
class DiscoveryQuery:
    greenhouse_boards: tuple[str, ...] = ()
    lever_sites: tuple[str, ...] = ()
    ashby_boards: tuple[str, ...] = ()
    company_names: dict[str, str] = field(default_factory=dict)
    location: str | None = None
    role_terms: tuple[str, ...] = ()
    max_results_per_board: int = 100
    search_sites: tuple[str, ...] = ("indeed", "linkedin", "google")
    max_results_per_search: int = 30
    web_search_enabled: bool = False
    max_web_results: int = 8


@dataclass(frozen=True, slots=True)
class SourceError:
    source_name: str
    board: str
    message: str


@dataclass(frozen=True, slots=True)
class DiscoveryResult:
    jobs: tuple[JobRecord, ...]
    errors: tuple[SourceError, ...]


class JobSource(Protocol):
    name: str

    def discover(self, query: DiscoveryQuery) -> DiscoveryResult: ...


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() in {"br", "p", "li", "div", "h1", "h2", "h3", "h4", "tr"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        value = " ".join(data.split())
        if value:
            self.parts.append(value)


def clean_description(value: str | None) -> str:
    parser = _TextExtractor()
    parser.feed(value or "")
    text = " ".join(parser.parts)
    return re.sub(r"\n\s*\n+", "\n", text).strip()


def fetch_json(url: str, *, attempts: int = 3, timeout: float = 15.0) -> Any:
    """Fetch a public JSON endpoint with a bounded retry for transient errors."""
    for attempt in range(attempts):
        try:
            request = Request(url, headers={"Accept": "application/json", "User-Agent": "RecruitAI-local/0.1"})
            with urlopen(request, timeout=timeout) as response:
                return json.loads(response.read())
        except HTTPError as exc:
            if exc.code != 429 and exc.code < 500:
                raise
            if attempt + 1 == attempts:
                raise
        except (URLError, TimeoutError, json.JSONDecodeError):
            if attempt + 1 == attempts:
                raise
        time.sleep(min(4.0, 0.25 * (2**attempt)) + random.uniform(0, 0.15))
    raise RuntimeError("unreachable retry state")


JsonFetcher = Callable[[str], Any]


def is_relevant(job: JobRecord, query: DiscoveryQuery) -> bool:
    text = f"{job.title} {job.description}".casefold()
    role_ok = not query.role_terms or any(term.casefold() in text for term in query.role_terms)
    location_ok = not query.location or not job.location or query.location.casefold() in job.location.casefold()
    return role_ok and location_ok
