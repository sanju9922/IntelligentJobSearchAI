"""Search-engine discovery followed by robots-aware public career-page extraction."""

from __future__ import annotations

import asyncio
import ipaddress
import json
import re
import socket
from html.parser import HTMLParser
from typing import Any, Callable
from urllib.error import URLError
from urllib.parse import urlparse, urlunparse
from urllib.robotparser import RobotFileParser
from urllib.request import Request, urlopen

from src.recruitai.discovery.models import JobRecord
from src.recruitai.discovery.sources.base import DiscoveryQuery, DiscoveryResult, SourceError, is_relevant


class _JsonLdParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._script = False
        self._json_ld = False
        self._parts: list[str] = []
        self.documents: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() == "script":
            self._script = True
            self._json_ld = any(key.lower() == "type" and "ld+json" in value.lower() for key, value in attrs)
            self._parts = []

    def handle_data(self, data: str) -> None:
        if self._script and self._json_ld:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script" and self._script:
            if self._json_ld:
                self.documents.append("".join(self._parts))
            self._script = self._json_ld = False


def _public_http_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username or parsed.password:
            return False
        addresses = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        return bool(addresses) and all(ipaddress.ip_address(item[4][0]).is_global for item in addresses)
    except (ValueError, OSError):
        return False


def robots_allows(url: str) -> bool:
    """Fail closed when robots.txt cannot be fetched or parsed."""
    parsed = urlparse(url)
    robots_url = urlunparse((parsed.scheme, parsed.netloc, "/robots.txt", "", "", ""))
    try:
        request = Request(robots_url, headers={"User-Agent": "RecruitAI/0.1 (+local job discovery)"})
        with urlopen(request, timeout=5) as response:
            parser = RobotFileParser(robots_url)
            parser.parse(response.read(512_000).decode("utf-8", errors="replace").splitlines())
            return parser.can_fetch("RecruitAI", url)
    except (URLError, TimeoutError, OSError):
        return False


def _jobpostings(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, list):
        out = []
        for item in value:
            out.extend(_jobpostings(item))
        return out
    if not isinstance(value, dict):
        return []
    kind = value.get("@type", [])
    if isinstance(kind, str):
        kind = [kind]
    postings = [value] if any("JobPosting" == str(item).rsplit("/", 1)[-1] for item in kind) else []
    graph = value.get("@graph")
    if graph:
        postings.extend(_jobpostings(graph))
    return postings


def _location(value: Any) -> str | None:
    if isinstance(value, list):
        places = [_location(item) for item in value]
        return "; ".join(item for item in places if item) or None
    if not isinstance(value, dict):
        return None
    address = value.get("address", value)
    if isinstance(address, list):
        address = address[0] if address else {}
    if not isinstance(address, dict):
        return None
    parts = [address.get(key) for key in ("addressLocality", "addressRegion", "addressCountry")]
    return ", ".join(str(part) for part in parts if part) or None


def extract_jobpostings(html: str, url: str, source_name: str = "career_page") -> list[JobRecord]:
    parser = _JsonLdParser()
    parser.feed(html)
    records = []
    for raw in parser.documents:
        try:
            postings = _jobpostings(json.loads(raw))
        except (json.JSONDecodeError, RecursionError):
            continue
        for item in postings:
            company = item.get("hiringOrganization") or {}
            if isinstance(company, list):
                company = company[0] if company else {}
            title, description = item.get("title"), item.get("description")
            if not title or not description:
                continue
            posted = item.get("datePosted")
            try:
                from datetime import datetime
                posted = datetime.fromisoformat(str(posted).replace("Z", "+00:00")) if posted else None
            except ValueError:
                posted = None
            try:
                records.append(JobRecord(
                    title=str(title)[:250], company=str(company.get("name", "Unknown employer"))[:250],
                    location=_location(item.get("jobLocation")), employment_type=str(item.get("employmentType")) if item.get("employmentType") else None,
                    description=re.sub(r"<[^>]+>", " ", str(description))[:100000], canonical_url=str(item.get("url") or url),
                    source_url=url, source_name=source_name, publication_date=posted,
                ))
            except ValueError:
                continue
    return records


class CareerSearchSource:
    name = "web_search"

    def __init__(self, search: Callable[[str, int], list[dict[str, Any]]] | None = None,
                 crawl: Callable[[str], str] | None = None,
                 robots: Callable[[str], bool] = robots_allows) -> None:
        self.search = search or self._search
        self.crawl = crawl
        self.robots = robots

    @staticmethod
    def _search(query: str, limit: int) -> list[dict[str, Any]]:
        from ddgs import DDGS
        return list(DDGS().text(query, max_results=limit))

    @staticmethod
    def _crawl(url: str) -> str:
        from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig

        async def run() -> str:
            config = BrowserConfig(headless=True, user_agent="RecruitAI/0.1 (+local job discovery)")
            async with AsyncWebCrawler(config=config, verbose=False) as crawler:
                result = await crawler.arun(url=url, config=CrawlerRunConfig(page_timeout=15_000, wait_until="domcontentloaded"))
                return result.html or "" if result.success else ""

        return asyncio.run(run())

    def discover(self, query: DiscoveryQuery) -> DiscoveryResult:
        if not query.web_search_enabled or not query.role_terms:
            return DiscoveryResult((), ())
        errors: list[SourceError] = []
        urls: dict[str, str] = {}
        for term in query.role_terms[:6]:
            search_text = f'"{term}" jobs {query.location or ""} career openings'
            try:
                for result in self.search(search_text, min(max(query.max_web_results, 1), 20)):
                    url = result.get("href") or result.get("url")
                    if url and _public_http_url(str(url)):
                        urls.setdefault(str(url).split("#", 1)[0], str(result.get("title") or term))
            except Exception as exc:
                errors.append(SourceError(self.name, term[:100], type(exc).__name__))
        records = []
        crawler = self.crawl or self._crawl
        for url in list(urls)[: min(query.max_web_results * max(1, len(query.role_terms[:6])), 12)]:
            try:
                if not self.robots(url):
                    errors.append(SourceError(self.name, urlparse(url).netloc[:100], "DisallowedByRobotsTxt"))
                    continue
                html = crawler(url)
                records.extend(job for job in extract_jobpostings(html, url) if is_relevant(job, query))
            except Exception as exc:
                errors.append(SourceError(self.name, urlparse(url).netloc[:100], type(exc).__name__))
        return DiscoveryResult(tuple(records), tuple(errors))
