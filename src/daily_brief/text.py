"""Pure-text helpers shared by the parser, verifier and renderer.

No Pillow / no I/O here so these functions are trivially unit-testable and
platform independent.
"""
from __future__ import annotations

import re
from typing import Iterable

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[.\-/][A-Za-z0-9]+)*|[^\s]")
_TRAILING_PUNCT = "。，、；：！？.,;:!?)】]「」"
_SENTENCE_END = "。！？"
_CLAUSE_END = "；，"


def tokenize(text: str) -> list[str]:
    """Split into CJK chars / latin-numeric runs, keeping punctuation attachable."""
    return _TOKEN_RE.findall(text)


def wrap_by_width(text: str, measure, max_width: float) -> list[str]:
    """Greedy wrap using a callable ``measure(line) -> pixel width``.

    A trailing punctuation mark is allowed to stay on an over-full line so a
    line never ends with an orphan punctuation mark. This mirrors the behaviour
    of the production renderer but depends only on an injected measurement
    function, hence it works with any font backend.
    """
    tokens = tokenize(text)
    lines: list[str] = []
    current = ""
    for tok in tokens:
        trial = current + tok
        fits = measure(trial) <= max_width
        if fits or (current and tok in _TRAILING_PUNCT):
            current = trial
        else:
            if current:
                lines.append(current)
            current = tok
    if current:
        lines.append(current)
    return lines or [""]


def wrap_by_chars(text: str, limit: int) -> list[str]:
    """Character-based wrap for environments without a font (docs / tests)."""
    return wrap_by_width(text, lambda s: float(len(s)), float(limit))


def cut_at_sentence(text: str, limit: int, *, hard: bool = False) -> str:
    """Truncate near ``limit`` preferring a sentence / clause boundary.

    ``hard=True`` never exceeds ``limit`` (used for hard note budgets);
    otherwise up to 1.6x is allowed so a sentence is not cut in half.
    """
    if len(text) <= limit:
        return text
    floor = int(limit * 0.6)
    ceiling = limit if hard else min(int(limit * 1.6), len(text))
    for i in range(floor, ceiling):
        if text[i] in _SENTENCE_END:
            return text[: i + 1] + "…"
    for i in range(floor, ceiling):
        if text[i] in _CLAUSE_END:
            return text[: i + 1] + "…"
    return text[:limit] + "…"


def strip_markdown(text: str) -> str:
    """Remove the small subset of markdown the brief source uses."""
    return re.sub(r"\*\*|__|`", "", text).strip()


def squash_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def title_main(title: str) -> str:
    """Keep the stem before the first colon; caller applies length limit."""
    return re.split(r"[：:]", title, maxsplit=1)[0].strip()


def direction_of(value) -> str:
    """Return 'up' / 'down' / 'flat' from a leading sign or arrow.

    Accepts str or number. ``+``/``↑`` => up, ``-``/``↓`` => down, else flat.
    Numbers are compared to zero so generated demo data works too.
    """
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value > 0:
            return "up"
        if value < 0:
            return "down"
        return "flat"
    s = str(value).strip()
    if s.startswith(("+", "↑")):
        return "up"
    if s.startswith(("-", "↓", "−")):  # minus sign variants
        return "down"
    return "flat"


def dedupe_keep_order(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out
