import json
from pathlib import Path

import pytest

from daily_brief.parse import parse_all, parse_news_blocks
from daily_brief.profile import load_json, load_profile, validate_brief_data, validate_profile

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles" / "example" / "profile.json"
DATA = ROOT / "profiles" / "example" / "brief_data.json"
SOURCE = ROOT / "profiles" / "example" / "source.md"


def test_example_profile_valid():
    report = validate_profile(load_json(PROFILE))
    assert report.ok, report.errors


def test_example_data_valid():
    report = validate_brief_data(load_json(DATA))
    assert report.ok, report.errors


def test_load_profile_rejects_bad(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"sections": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid profile"):
        load_profile(bad)


def test_duplicate_section_ids_rejected():
    p = load_json(PROFILE)
    p["sections"].append(dict(p["sections"][1]))
    report = validate_profile(p)
    assert any("duplicate section id" in e for e in report.errors)


def test_parse_news_blocks():
    md = SOURCE.read_text(encoding="utf-8")
    blocks, problems = parse_news_blocks(md, section_heading="1. 全球要闻", min_items=3)
    assert not problems, problems
    assert len(blocks) == 4  # source has 4 <section> cards
    assert all(b["title"] and b["body"] for b in blocks)
    assert all(len(b["title"]) <= 24 for b in blocks)


def test_parse_all_uses_profile_headings():
    md = SOURCE.read_text(encoding="utf-8")
    profile = load_json(PROFILE)
    parsed = parse_all(md, profile)
    assert set(parsed) == {"world", "domestic"}
    assert len(parsed["world"]) == 4


def test_parse_missing_heading_reports_problem():
    blocks, problems = parse_news_blocks("# nothing", section_heading="9. 不存在")
    assert blocks == []
    assert problems
