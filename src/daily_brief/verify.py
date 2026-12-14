"""Executable fact-verification rules.

The production briefing prompt encodes a set of editorial rules in prose
(every number must carry date + source + calibre; direction claims must be
recomputed; missing data must never be filled). This module turns the
industry-neutral subset of those rules into deterministic checks so the
agent's output can be validated by code rather than by memory.

The rules are deliberately generic: they operate on ``Claim`` records with
structured fields, not on any industry vocabulary.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from .text import direction_of, squash_ws

SEVERITY_ERROR = "error"
SEVERITY_WARN = "warn"


@dataclass
class Claim:
    """A single factual assertion that contains a number.

    Required fields mirror the "three elements" rule:
      subject   - what the number is about
      value     - the number (str or number)
      as_of     - date the data refers to (NOT the publication date)
      source    - who published it
      calibre   - market/region/spec/price-type qualifier
    """

    subject: str
    value: Any
    as_of: str | None = None
    source: str | None = None
    calibre: str | None = None
    url: str | None = None
    published: str | None = None

    def missing(self) -> list[str]:
        return [
            name for name in ("as_of", "source", "calibre")
            if not self._present(getattr(self, name))
        ]

    @staticmethod
    def _present(v: Any) -> bool:
        return v is not None and squash_ws(str(v)) not in ("", "未取得", "N/A", "null")


@dataclass
class DirectionPair:
    """Two comparable values used to justify an up/down/flat statement."""

    subject: str
    before: Any
    after: Any
    claimed: str  # 'up' | 'down' | 'flat'
    same_source: bool = True
    same_calibre: bool = True

    def actual(self) -> str:
        try:
            a, b = float(self.before), float(self.after)
        except (TypeError, ValueError):
            return "unknown"
        if b > a:
            return "up"
        if b < a:
            return "down"
        return "flat"


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def error_count(self) -> int:
        return len(self.errors)

    @property
    def warning_count(self) -> int:
        return len(self.warnings)

    def error(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def as_dict(self) -> dict:
        return {
            "ok": self.ok,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "errors": list(self.errors),
            "warnings": list(self.warnings),
        }

    def merge(self, other: "Report") -> None:
        self.errors.extend(other.errors)
        self.warnings.extend(other.warnings)


def check_claim(claim: Claim, report: Report | None = None) -> Report:
    """A number without date/source/calibre is not publishable."""
    report = report or Report()
    missing = claim.missing()
    if missing:
        report.error(
            f"[{claim.subject}] missing required fields: {', '.join(missing)} "
            f"(value={claim.value!r})"
        )
    if claim.published and claim.as_of:
        try:
            from datetime import date
            pub = date.fromisoformat(str(claim.published))
            asof = date.fromisoformat(str(claim.as_of))
            if (pub - asof).days < 0:
                report.error(
                    f"[{claim.subject}] as_of {claim.as_of} is after publication {claim.published}"
                )
            elif (pub - asof).days > 90:
                report.warn(
                    f"[{claim.subject}] data is {(pub - asof).days} days older than publication"
                )
        except ValueError:
            report.warn(f"[{claim.subject}] unparseable date(s): as_of={claim.as_of}, published={claim.published}")
    return report


def check_direction(pair: DirectionPair, report: Report | None = None) -> Report:
    """Recompute the sign before accepting a 涨/跌/反弹/回落 statement."""
    report = report or Report()
    if not pair.same_source:
        report.error(f"[{pair.subject}] direction across different sources is not comparable")
    if not pair.same_calibre:
        report.error(f"[{pair.subject}] direction across different calibres is not comparable")
    actual = pair.actual()
    if actual == "unknown":
        report.error(f"[{pair.subject}] non-numeric endpoints {pair.before!r} / {pair.after!r}")
    elif actual != pair.claimed:
        report.error(
            f"[{pair.subject}] claimed '{pair.claimed}' but {pair.before} -> {pair.after} is '{actual}'"
        )
    return report


_GAP_ALLOWED = ("未取得", "未公布", "本次未取得", "现有公开资料不足以确认", "n/a", "unknown")


def check_gap_fill(text: str, *, report: Report | None = None) -> Report:
    """Missing data must be declared, never replaced with 0 / previous / other.

    This is a heuristic lint: it flags suspicious phrasings that commonly
    indicate a fabricated filler. It cannot prove correctness on its own.
    """
    report = report or Report()
    s = squash_ws(text)
    lowered = s.lower()
    if any(token in lowered for token in ("按前值", "沿用前一日", "用前值填", "以零填补")):
        report.error(f"Gap appears to be filled with carried-forward/zero value: {s[:60]!r}")
    if s in ("0", "0.0", "0.00%") and not any(a in s for a in _GAP_ALLOWED):
        report.warn(f"Zero value without explicit calibre — verify it is real: {s[:60]!r}")
    return report


def check_no_placeholder(text: str, *, report: Report | None = None) -> Report:
    """Reject unresolved template placeholders before publishing.

    Only matches explicit mustache ``{{ name }}`` pairs (or a lone ``{{``),
    not the ``}}`` that naturally closes nested JSON objects — otherwise every
    valid profile JSON would be flagged.
    """
    import re

    report = report or Report()
    if re.search(r"\{\{[^}]*\}\}|\{\{", text):
        report.error("Unresolved mustache placeholder {{ ... }} in output")
    for token in ("TODO", "TBD", "XXX", "<placeholder>"):
        if token in text:
            report.error(f"Unresolved placeholder {token!r} in output")
    return report


def verify_payload(payload: dict) -> Report:
    """Verify a whole structured brief payload (claims + directions + text)."""
    report = Report()
    for raw in payload.get("claims", []):
        check_claim(Claim(**raw) if isinstance(raw, dict) else raw, report)
    for raw in payload.get("directions", []):
        check_direction(DirectionPair(**raw) if isinstance(raw, dict) else raw, report)
    for text in payload.get("narrative", []):
        check_gap_fill(str(text), report=report)
        check_no_placeholder(str(text), report=report)
    return report
