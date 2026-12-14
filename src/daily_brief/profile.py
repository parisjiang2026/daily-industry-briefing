"""Profile and brief-data loading with validation.

A *profile* describes how a briefing looks (sections, colours, templates).
A *brief data* file holds the actual (synthetic, in this repo) content.
Both are plain JSON so non-developers can edit them.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .verify import Report, check_no_placeholder


REQUIRED_PROFILE_KEYS = ("canvas", "palette", "type", "meta", "sections")
VALID_KINDS = {"cover", "cards", "table"}
REQUIRED_SECTION_KEYS = ("id", "title", "kind", "file", "accent")


def load_json(path: str | Path) -> dict:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"JSON file not found: {p}")
    with p.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object at top level: {p}")
    return data


def validate_profile(profile: dict) -> Report:
    report = Report()
    for key in REQUIRED_PROFILE_KEYS:
        if key not in profile:
            report.error(f"profile missing top-level key: {key}")

    sections = profile.get("sections", [])
    if not isinstance(sections, list) or not sections:
        report.error("profile.sections must be a non-empty list")
        return report

    ids: set[str] = set()
    files: set[str] = set()
    covers = 0
    for i, sec in enumerate(sections):
        for key in REQUIRED_SECTION_KEYS:
            if key not in sec:
                report.error(f"sections[{i}] missing {key}")
        kind = sec.get("kind")
        if kind not in VALID_KINDS:
            report.error(f"sections[{i}].kind must be one of {sorted(VALID_KINDS)}, got {kind!r}")
        if kind == "cover":
            covers += 1
        sid = sec.get("id")
        fname = sec.get("file")
        if sid in ids:
            report.error(f"duplicate section id: {sid!r}")
        ids.add(sid)
        if fname in files:
            report.error(f"duplicate section file: {fname!r}")
        files.add(fname)
        if fname and not str(fname).lower().endswith(".png"):
            report.warn(f"sections[{i}].file has no .png extension: {fname!r}")
        for ratio_key in ("ratios",):
            if ratio_key in sec and isinstance(sec[ratio_key], list):
                if abs(sum(sec[ratio_key]) - 1.0) > 0.01:
                    report.error(f"sections[{i}].{ratio_key} must sum to 1.0")
    if covers != 1:
        report.error(f"exactly one cover section required, found {covers}")

    meta = profile.get("meta", {})
    for key in ("kicker_template", "source_line", "cover_title_lines"):
        if key not in meta:
            report.error(f"profile.meta missing {key}")
    if not isinstance(meta.get("cover_title_lines"), list):
        report.error("profile.meta.cover_title_lines must be a list")

    for palette_key in ("bg_top", "bg_bot", "ink", "up", "down", "flat"):
        if palette_key not in profile.get("palette", {}):
            report.error(f"profile.palette missing {palette_key}")

    raw = json.dumps(profile, ensure_ascii=False)
    check_no_placeholder(raw, report=report)
    return report


def validate_brief_data(data: dict) -> Report:
    report = Report()
    if "sections" not in data:
        report.error("brief data missing 'sections'")
        return report
    if not isinstance(data["sections"], dict):
        report.error("brief data 'sections' must be an object")
    raw = json.dumps(data, ensure_ascii=False)
    check_no_placeholder(raw, report=report)
    return report


def load_profile(path: str | Path) -> dict:
    profile = load_json(path)
    report = validate_profile(profile)
    if not report.ok:
        raise ValueError("Invalid profile:\n" + "\n".join(report.errors))
    return profile
