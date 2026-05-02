"""
fetcher.py
──────────
Async multi-engine search fetcher.
Queries all engines simultaneously and returns
normalised, deduplicated results with per-engine
rank tracking.
"""

import asyncio
import aiohttp
from dataclasses import dataclass, field


SEARXNG_URL = "http://127.0.0.1:8080/search"

# Engines to query — each run as a separate async request
# SearXNG engine names: https://docs.searxng.org/user/configured_engines.html
ENGINES = ["google", "bing", "brave", "duckduckgo", "yahoo", "yandex"]

# Minimum engines that must respond for consensus scoring to be meaningful
MIN_ENGINES_FOR_HIGH_CONSENSUS = 4

# Timeout per request in seconds
REQUEST_TIMEOUT = 12


@dataclass
class SearchResult:
    url:     str
    title:   str
    domain:  str
    # engine_name → rank_position (1-based)
    engine_ranks: dict[str, int] = field(default_factory=dict)

    @property
    def engine_count(self) -> int:
        return len(self.engine_ranks)

    @property
    def engines(self) -> list[str]:
        return list(self.engine_ranks.keys())

    @property
    def best_rank(self) -> int:
        """Lowest rank number = highest position."""
        return min(self.engine_ranks.values()) if self.engine_ranks else 99

    @property
    def avg_rank(self) -> float:
        if not self.engine_ranks:
            return 99.0
        return sum(self.engine_ranks.values()) / len(self.engine_ranks)


def _extract_domain(url: str) -> str:
    try:
        host = url.split("//")[-1].split("/")[0].split("?")[0]
        if host.startswith("www."):
            host = host[4:]
        return host.lower()
    except Exception:
        return url


async def _fetch_engine(
    session: aiohttp.ClientSession,
    engine: str,
    query: str,
) -> list[dict]:
    """Fetch results from a single engine via SearXNG."""
    params = {
        "q":          query,
        "format":     "json",
        "engines":    engine,
        "language":   "en",
        "safesearch": "0",
    }
    try:
        async with session.get(
            SEARXNG_URL,
            params=params,
            timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
        ) as resp:
            data = await resp.json(content_type=None)
            return [
                {"engine": engine, "rank": i + 1, **r}
                for i, r in enumerate(data.get("results", []))
            ]
    except Exception as e:
        print(f"  [fetcher] {engine} failed: {type(e).__name__}: {e}")
        return []


def _merge_results(raw: list[dict]) -> list[SearchResult]:
    """
    Merge per-engine results into deduplicated SearchResult objects.
    Deduplication key is the bare domain — multiple URLs from the
    same domain are collapsed, keeping the highest-ranked one.
    """
    by_domain: dict[str, SearchResult] = {}

    for item in raw:
        url    = item.get("url", "")
        title  = item.get("title", "")
        engine = item.get("engine", "")
        rank   = item.get("rank", 99)
        domain = _extract_domain(url)

        if domain not in by_domain:
            by_domain[domain] = SearchResult(
                url=url, title=title, domain=domain
            )

        sr = by_domain[domain]
        # Keep best (lowest) rank per engine
        if engine not in sr.engine_ranks or rank < sr.engine_ranks[engine]:
            sr.engine_ranks[engine] = rank
            # Update URL/title to the highest-ranked version
            if rank < sr.engine_ranks.get(engine, 99):
                sr.url   = url
                sr.title = title

    # Sort by: engine count desc, then avg rank asc
    return sorted(
        by_domain.values(),
        key=lambda r: (-r.engine_count, r.avg_rank),
    )


async def fetch_all(query: str) -> tuple[list[SearchResult], int]:
    """
    Query all engines in parallel.
    Returns (merged deduplicated ranked results, engines that responded).
    Consensus scoring uses responded count so a failed engine doesn't
    unfairly penalise every result.
    """
    async with aiohttp.ClientSession() as session:
        tasks = [_fetch_engine(session, eng, query) for eng in ENGINES]
        results_per_engine = await asyncio.gather(*tasks)

    # Count engines that actually returned at least one result
    responded = sum(1 for r in results_per_engine if r)

    # Flatten
    raw = [item for engine_results in results_per_engine for item in engine_results]
    return _merge_results(raw), max(responded, 1)  # avoid div-by-zero