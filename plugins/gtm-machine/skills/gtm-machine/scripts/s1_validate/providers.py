"""Signal providers. Every provider returns list[SignalItem] — the atomic
evidence unit. A score without SignalItems behind it is invalid output.

Degradation policy (architecture §12): a failing provider logs and returns [],
it never kills the run. Trends is a secondary signal by design.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, asdict

import httpx

from .config import settings

log = logging.getLogger("s1.providers")


@dataclass
class SignalItem:
    source: str      # exa | serpapi_trends | serpapi_organic | firecrawl
    query: str       # exact query/url used — required for the trace check
    url: str
    title: str
    snippet: str     # the quotable evidence
    meta: dict | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _client() -> httpx.Client:
    return httpx.Client(timeout=settings.request_timeout_s)


def exa_search(query: str, num_results: int = 5, category: str | None = None) -> list[SignalItem]:
    """Exa neural search with contents. ~$0.005/search."""
    if not settings.exa_api_key:
        log.warning("EXA_API_KEY missing — skipping exa for %r", query)
        return []
    payload: dict = {
        "query": query,
        "numResults": num_results,
        "contents": {"text": {"maxCharacters": 600}},
        "startPublishedDate": "2024-07-01",  # bias to recent evidence
    }
    if category:
        payload["category"] = category  # e.g. "news", "company"
    try:
        with _client() as c:
            r = c.post(
                "https://api.exa.ai/search",
                json=payload,
                headers={"x-api-key": settings.exa_api_key},
            )
            r.raise_for_status()
        return [
            SignalItem(
                source="exa", query=query,
                url=it.get("url", ""), title=it.get("title") or "",
                snippet=(it.get("text") or "")[:600],
                meta={"published": it.get("publishedDate")},
            )
            for it in r.json().get("results", [])
        ]
    except Exception as e:  # noqa: BLE001 — degrade, never crash the run
        log.error("exa failed for %r: %s", query, e)
        return []


def serpapi_trends(keyword: str, geo: str = "") -> list[SignalItem]:
    """Google Trends via SerpAPI. Returns one SignalItem summarising the
    interest-over-time series; raw series preserved in meta."""
    if not settings.serpapi_api_key:
        log.warning("SERPAPI_API_KEY missing — skipping trends for %r", keyword)
        return []
    try:
        with _client() as c:
            r = c.get("https://serpapi.com/search.json", params={
                "engine": "google_trends", "q": keyword, "geo": geo,
                "date": "today 5-y", "api_key": settings.serpapi_api_key,
            })
            r.raise_for_status()
        series = (r.json().get("interest_over_time") or {}).get("timeline_data", [])
        if not series:
            return []
        vals = [int(p["values"][0]["extracted_value"]) for p in series if p.get("values")]
        recent, earlier = vals[-12:], vals[:12] or [0]
        slope = (sum(recent) / len(recent)) - (sum(earlier) / len(earlier))
        return [SignalItem(
            source="serpapi_trends", query=f"trends:{keyword} geo={geo or 'world'}",
            url=f"https://trends.google.com/trends/explore?q={keyword}",
            title=f"Google Trends 5y — {keyword}",
            snippet=f"avg last-12 periods={sum(recent)/len(recent):.0f}, "
                    f"avg first-12={sum(earlier)/len(earlier):.0f}, slope={slope:+.0f}",
            meta={"series_tail": vals[-24:]},
        )]
    except Exception as e:  # noqa: BLE001
        log.error("trends failed for %r: %s", keyword, e)
        return []


def serpapi_organic(query: str, num: int = 5) -> list[SignalItem]:
    """Plain organic web search — the generalist fallback signal."""
    if not settings.serpapi_api_key:
        log.warning("SERPAPI_API_KEY missing — skipping organic for %r", query)
        return []
    try:
        with _client() as c:
            r = c.get("https://serpapi.com/search.json", params={
                "engine": "google", "q": query, "num": num,
                "api_key": settings.serpapi_api_key,
            })
            r.raise_for_status()
        return [
            SignalItem(
                source="serpapi_organic", query=query,
                url=it.get("link", ""), title=it.get("title", ""),
                snippet=it.get("snippet", ""),
            )
            for it in r.json().get("organic_results", [])[:num]
        ]
    except Exception as e:  # noqa: BLE001
        log.error("organic failed for %r: %s", query, e)
        return []


def firecrawl_scrape(url: str) -> list[SignalItem]:
    """Deep-dive scrape of a specific page (competitor pricing, docs, etc.)."""
    if not settings.firecrawl_api_key:
        log.warning("FIRECRAWL_API_KEY missing — skipping scrape of %s", url)
        return []
    try:
        with _client() as c:
            r = c.post(
                "https://api.firecrawl.dev/v1/scrape",
                json={"url": url, "formats": ["markdown"]},
                headers={"Authorization": f"Bearer {settings.firecrawl_api_key}"},
            )
            r.raise_for_status()
        data = r.json().get("data", {})
        md = (data.get("markdown") or "")[:2000]
        return [SignalItem(
            source="firecrawl", query=f"scrape:{url}", url=url,
            title=data.get("metadata", {}).get("title", url), snippet=md,
        )]
    except Exception as e:  # noqa: BLE001
        log.error("firecrawl failed for %s: %s", url, e)
        return []
