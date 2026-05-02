"""
arkoi.py
────────
Entry point. Orchestrates the full pipeline:
  parse → fetch → filter → analyse → verdict → render

Usage:
  python arkoi.py "Siemens TIA Portal V17 download"
  python arkoi.py          ← interactive prompt
"""

import asyncio
import sys
import time

from query_parser import parse_query
from fetcher      import fetch_all, ENGINES
from signals      import analyse, RelevanceStatus
from verdict      import evaluate
from renderer     import render_header, render_result, render_summary


async def run(query: str) -> None:
    parsed = parse_query(query)

    render_header(query, parsed)

    # ── Fetch all engines in parallel ────────────────────────────────────
    print("  Fetching results from all engines...", end=" ", flush=True)
    t0 = time.perf_counter()
    results, responded_engines = await fetch_all(query)
    fetch_time = time.perf_counter() - t0
    print(f"done in {fetch_time:.1f}s ({len(results)} unique domains, {responded_engines}/{len(ENGINES)} engines responded)")

    if not results:
        print("  No results returned. Is SearXNG running on port 8080?")
        return

    # ── Filter irrelevant results ─────────────────────────────────────────
    relevant = [
        r for r in results
        if any(t in (r.title + r.url).lower() for t in parsed.meaningful_tokens)
    ]
    filtered_count = len(results) - len(relevant)

    if not relevant:
        print("  All results filtered as irrelevant. Try a narrower query.")
        return

    print(f"  {len(relevant)} relevant results ({filtered_count} filtered)\n")

    # ── Analyse all results concurrently ──────────────────────────────────
    print("  Running signal checks...", end=" ", flush=True)
    t1 = time.perf_counter()

    analysis_tasks = [
        analyse(r, parsed, relevant, responded_engines)
        for r in relevant[:12]
    ]
    all_signals = await asyncio.gather(*analysis_tasks)
    analyse_time = time.perf_counter() - t1
    print(f"done in {analyse_time:.1f}s\n")

    # ── Verdict + render ──────────────────────────────────────────────────
    # Skip IRRELEVANT results from rendering
    rendered_results  = []
    rendered_signals  = []
    rendered_verdicts = []

    for result, sig in zip(relevant[:12], all_signals):
        if sig.relevance == RelevanceStatus.IRRELEVANT:
            filtered_count += 1
            continue

        vr = evaluate(sig, result)
        rendered_results.append(result)
        rendered_signals.append(sig)
        rendered_verdicts.append(vr)

        render_result(result, sig, vr, index=len(rendered_results))

    # ── Summary ───────────────────────────────────────────────────────────
    render_summary(
        rendered_results,
        rendered_signals,
        rendered_verdicts,
        filtered_count,
    )

    total = time.perf_counter() - t0
    print(f"  Total runtime: {total:.1f}s\n")


def main() -> None:
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
    else:
        query = input("Enter software/service to audit: ").strip()

    if not query:
        print("No query provided.")
        sys.exit(1)

    asyncio.run(run(query))


if __name__ == "__main__":
    main()