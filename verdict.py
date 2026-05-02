"""
verdict.py
──────────
Assembles signals into a final verdict.
No arbitrary percentages — priority-based logic
with explicit, human-readable reasoning.
"""

from dataclasses import dataclass, field
from enum import Enum
from signals import (
    Signals, VendorStatus, ConsensusLevel,
    RankAnomaly, RelevanceStatus, AgeStatus, MalwareStatus,
)


class Verdict(str, Enum):
    TRUSTED     = "TRUSTED"      # Official/verified source, high consensus
    UNVERIFIED  = "UNVERIFIED"   # No red flags but can't confirm legitimacy
    SUSPICIOUS  = "SUSPICIOUS"   # One or more moderate red flags
    DECEPTIVE   = "DECEPTIVE"    # Strong indicators of malicious intent


@dataclass
class VerdictResult:
    verdict:  Verdict
    reasons:  list[str]  = field(default_factory=list)
    advice:   str        = ""


def evaluate(sig: Signals, result) -> VerdictResult:
    reasons = []

    # ── DECEPTIVE — highest priority ─────────────────────────────────────
    deceptive_triggers = []

    if sig.malware == MalwareStatus.LISTED:
        deceptive_triggers.append("Known malware host (URLhaus)")

    if sig.vendor == VendorStatus.VENDOR_IMPOSTER:
        deceptive_triggers.append(
            f"Domain impersonates the vendor but is not officially owned by them"
        )

    if (
        sig.consensus == ConsensusLevel.LOW
        and sig.rank == RankAnomaly.UNKNOWN_PROMOTED
    ):
        engines = list(result.engine_ranks.keys())
        deceptive_triggers.append(
            f"Anomalously promoted: ranked #{result.best_rank} on "
            f"{engines[0] if engines else 'one engine'} but absent on other engines"
        )

    if sig.relevance == RelevanceStatus.PATH_SUSPICIOUS and (
        sig.consensus == ConsensusLevel.LOW
        or sig.vendor == VendorStatus.UNRELATED
    ):
        deceptive_triggers.append(
            "URL path contains piracy/bypass signals on an unverified domain"
        )

    if deceptive_triggers:
        return VerdictResult(
            verdict=Verdict.DECEPTIVE,
            reasons=deceptive_triggers,
            advice="Avoid this result. Do not download anything from this domain.",
        )

    # ── TRUSTED ───────────────────────────────────────────────────────────
    if sig.vendor in (VendorStatus.VENDOR_MATCH, VendorStatus.TRUSTED_PARTNER):
        if sig.consensus in (ConsensusLevel.HIGH, ConsensusLevel.MEDIUM):
            label = (
                "Official vendor domain"
                if sig.vendor == VendorStatus.VENDOR_MATCH
                else "Trusted partner domain"
            )
            return VerdictResult(
                verdict=Verdict.TRUSTED,
                reasons=[
                    label,
                    f"Consistent across {result.engine_count} search engine(s)",
                ],
                advice="This is a verified source.",
            )
        else:
            # Vendor domain but low consensus — note it, still likely fine
            return VerdictResult(
                verdict=Verdict.TRUSTED,
                reasons=[
                    "Official vendor domain",
                    f"Only found on {result.engine_count} engine(s) — lower visibility",
                ],
                advice="Likely legitimate but verify the URL carefully.",
            )

    # ── SUSPICIOUS — moderate red flags ───────────────────────────────────
    suspicious_triggers = []

    if sig.age == AgeStatus.NEW:
        suspicious_triggers.append(f"Domain is only {sig.age_days} days old")

    if sig.age == AgeStatus.HIDDEN:
        suspicious_triggers.append("Domain age hidden (WHOIS privacy or failure)")

    if sig.rank == RankAnomaly.UNKNOWN_PROMOTED:
        suspicious_triggers.append(
            f"Unrelated domain ranked #{result.best_rank} — unusually high"
        )

    if sig.relevance == RelevanceStatus.STUFFED:
        suspicious_triggers.append("Title appears keyword-stuffed (SEO manipulation signal)")

    if sig.relevance == RelevanceStatus.PATH_SUSPICIOUS:
        suspicious_triggers.append("URL path contains suspicious download signals")

    if sig.consensus == ConsensusLevel.LOW and sig.age == AgeStatus.YOUNG:
        suspicious_triggers.append(
            "Low cross-engine consensus combined with a young domain"
        )

    if suspicious_triggers:
        return VerdictResult(
            verdict=Verdict.SUSPICIOUS,
            reasons=suspicious_triggers,
            advice="Proceed with caution. Cross-reference with the official vendor site.",
        )

    # ── UNVERIFIED — no flags, but can't confirm ──────────────────────────
    unverified_reasons = ["No relationship to queried vendor found"]
    if sig.consensus == ConsensusLevel.LOW:
        unverified_reasons.append("Only found on one search engine")

    return VerdictResult(
        verdict=Verdict.UNVERIFIED,
        reasons=unverified_reasons,
        advice="Treat with caution — could be a legitimate community resource or an unknown risk.",
    )