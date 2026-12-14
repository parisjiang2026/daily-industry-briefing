"""Markdown -> structured section payload converter.

Generic version of the production ``md_to_charts.py``. It extracts numbered
news blocks from a markdown brief and turns them into card payloads. Unlike the
original, ranking keywords come from the profile (industry-neutral) instead of
being hard-coded, and the converter never silently fills gaps.
"""
from __future__ import annotations

import re
from typing import Any

from .text import cut_at_sentence, squash_ws, strip_markdown, title_main


def parse_news_blocks(
    markdown: str,
    *,
    section_heading: str,
    max_chars: int = 130,
    max_items: int = 5,
    min_items: int = 3,
    min_body_chars: int = 60,
    title_limit: int = 24,
    ranking_keywords: dict[str, int] | None = None,
) -> tuple[list[dict], list[str]]:
    """Return ``(cards, problems)`` for one numbered markdown section.

    ``section_heading`` is a literal heading such as ``"1. 国际要闻"``; the
    parser finds ``## <heading>`` and reads the ``### n. Title`` blocks below.
    If parsing fails or yields too few items, ``problems`` is non-empty and the
    caller MUST keep the previous data rather than overwrite it.
    """
    problems: list[str] = []
    escaped = re.escape(section_heading)
    # Anchor to the heading line itself; never prepend to ``markdown`` or the
    # match offset will be shifted relative to later slices.
    match = re.search(rf"^##\s*{escaped}\s*$", markdown, re.MULTILINE)
    if not match:
        return [], [f"section heading not found: {section_heading!r}"]

    start = match.end()
    nxt = re.search(r"^##\s+", markdown[start:], re.MULTILINE)
    body = markdown[start : start + nxt.start()] if nxt else markdown[start:]

    blocks = re.split(r"\n###\s+\d+\.\s*", "\n" + body)
    cards: list[dict] = []
    for block in blocks[1:]:
        head, _, rest = block.partition("\n")
        title = title_main(strip_markdown(head.strip()))
        facts: list[str] = []
        for line in rest.split("\n"):
            s = line.strip()
            if not s or s.startswith(("|", ">", "---", "===", "#")):
                continue
            if s.startswith("#"):
                break
            facts.append(strip_markdown(s))
        body_text = cut_at_sentence(squash_ws(" ".join(facts)), max_chars)
        if not title or not body_text:
            continue
        if len(title) > title_limit:
            title = cut_at_sentence(title, title_limit)
        cards.append({"title": title, "body": body_text})

    if ranking_keywords:
        def score(card: dict) -> int:
            text = card["title"] + " " + card["body"]
            return sum(w for kw, w in ranking_keywords.items() if kw in text)
        cards.sort(key=score, reverse=True)

    cards = cards[:max_items]
    if len(cards) < min_items:
        problems.append(f"only {len(cards)} cards parsed (need >= {min_items})")
    short = [i for i, c in enumerate(cards) if len(c["body"]) < min_body_chars]
    if short:
        problems.append(f"cards {short} have body shorter than {min_body_chars} chars")
    return cards, problems


def parse_all(markdown: str, profile: dict) -> dict[str, list[dict]]:
    """Parse every card-kind section whose profile supplies ``source_heading``."""
    out: dict[str, list[dict]] = {}
    defaults = profile.get("parse", {})
    for sec in profile["sections"]:
        if sec.get("kind") != "cards" or not sec.get("source_heading"):
            continue
        settings = {
            key: sec.get(key, defaults.get(key, default))
            for key, default in {
                "max_chars": 130, "max_items": 5, "min_items": 3,
                "min_body_chars": 60, "title_limit": 24,
            }.items()
        }
        cards, problems = parse_news_blocks(
            markdown, section_heading=sec["source_heading"],
            ranking_keywords=profile.get("ranking_keywords"), **settings,
        )
        if problems:
            # Never emit half-parsed data — the caller keeps the previous JSON.
            print(f"!! parse skipped for {sec['id']}: " + "; ".join(problems))
            continue
        out[sec["id"]] = cards
    return out
