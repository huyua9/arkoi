"""
renderer.py
───────────
Clean, readable terminal output.
Evidence-based verdicts, summary table at the end.
"""

from verdict import Verdict, VerdictResult
from signals import Signals, VendorStatus, ConsensusLevel, RankAnomaly
from fetcher import SearchResult

# ANSI colours
C = {
    "green":   "\033[92m",
    "yellow":  "\033[93m",
    "red":     "\033[91m",
    "cyan":    "\033[96m",
    "grey":    "\033[90m",
    "reset":   "\033[0m",
    "bold":    "\033[1m",
    "dim":     "\033[2m",
}

VERDICT_STYLE = {
    Verdict.TRUSTED:    (C["green"],  "✓ TRUSTED    "),
    Verdict.UNVERIFIED: (C["yellow"], "? UNVERIFIED "),
    Verdict.SUSPICIOUS: (C["yellow"], "⚠ SUSPICIOUS "),
    Verdict.DECEPTIVE:  (C["red"],    "✗ DECEPTIVE  "),
}


def _engine_summary(result: SearchResult) -> str:
    parts = [f"{eng} #{rank}" for eng, rank in sorted(result.engine_ranks.items())]
    return "  ·  ".join(parts) + f"  ({result.engine_count}/{3} engines)"


def render_result(
    result: SearchResult,
    sig:    Signals,
    vr:     VerdictResult,
    index:  int,
) -> None:
    color, label = VERDICT_STYLE[vr.verdict]
    width = 78

    print(f"\n{color}{C['bold']}[{label}] {result.domain}{C['reset']}")
    print(f"  {C['dim']}Title  : {result.title[:80]}{C['reset']}")
    print(f"  {C['dim']}URL    : {result.url[:90]}{C['reset']}")
    print(f"  Engines: {_engine_summary(result)}")

    # Age label
    if sig.age_days >= 0:
        age_str = f"{sig.age_days}d ({sig.age.value})"
    else:
        age_str = sig.age.value

    print(f"  Vendor : {sig.vendor.value:<20}  Age: {age_str}")

    # Reasons
    if vr.reasons:
        for i, reason in enumerate(vr.reasons):
            prefix = "  ├─" if i < len(vr.reasons) - 1 else "  └─"
            print(f"{color}{prefix} {reason}{C['reset']}")

    # Advice
    print(f"  {C['dim']}↳ {vr.advice}{C['reset']}")
    print(C["grey"] + "─" * width + C["reset"])


def render_header(query: str, parsed_query) -> None:
    width = 78
    print(f"\n{C['bold']}{'═' * width}{C['reset']}")
    print(f"{C['bold']}  ARKOI — SEO Poisoning Detector{C['reset']}")
    print(f"{'═' * width}")
    print(f"  Query  : {query}")
    if parsed_query.vendor:
        print(f"  Vendor : {parsed_query.vendor.title()}")
    if parsed_query.version:
        print(f"  Version: {parsed_query.version}")
    print(f"{'─' * width}\n")


def render_summary(
    results:  list[SearchResult],
    signals:  list[Signals],
    verdicts: list[VerdictResult],
    filtered: int,
) -> None:
    width = 78
    print(f"\n{C['bold']}{'═' * width}")
    print(f"  SUMMARY{C['reset']}")
    print(f"{'─' * width}")

    counts = {v: 0 for v in Verdict}
    for vr in verdicts:
        counts[vr.verdict] += 1

    print(
        f"  Results  : {len(results)} audited, {filtered} filtered as irrelevant"
    )
    print(
        f"  Verdicts : "
        f"{C['green']}{counts[Verdict.TRUSTED]} trusted{C['reset']}  "
        f"{C['yellow']}{counts[Verdict.UNVERIFIED]} unverified{C['reset']}  "
        f"{C['yellow']}{counts[Verdict.SUSPICIOUS]} suspicious{C['reset']}  "
        f"{C['red']}{counts[Verdict.DECEPTIVE]} deceptive{C['reset']}"
    )

    # Safest result — prefer highest consensus, then best rank, among TRUSTED only
    trusted = [
        (r, s, v) for r, s, v in zip(results, signals, verdicts)
        if v.verdict == Verdict.TRUSTED
    ]
    if trusted:
        # Sort: engine_count desc → avg_rank asc → vendor match first
        def trust_score(triple):
            r, s, v = triple
            vendor_bonus = 0 if s.vendor == VendorStatus.VENDOR_MATCH else 1
            return (vendor_bonus, -r.engine_count, r.avg_rank)

        best = min(trusted, key=trust_score)
        print(f"\n  {C['green']}{C['bold']}✓ Safest result: {best[0].domain}{C['reset']}")
        print(f"    {best[0].url}")

    # Deceptive results to avoid
    deceptive = [
        (r, v) for r, v in zip(results, verdicts)
        if v.verdict == Verdict.DECEPTIVE
    ]
    if deceptive:
        print(f"\n  {C['red']}{C['bold']}✗ Avoid these domains:{C['reset']}")
        for r, v in deceptive:
            print(f"    {r.domain}  —  {v.reasons[0] if v.reasons else ''}")

    print(f"\n{C['bold']}{'═' * width}{C['reset']}\n")