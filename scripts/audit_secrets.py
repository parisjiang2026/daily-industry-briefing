#!/usr/bin/env python3
"""Audit the repository for leaked secrets / private data, including Git history.

Usage:
    python scripts/audit_secrets.py [--repo PATH]

Checks:
  1. Working-tree text files against a set of sensitive patterns.
  2. Every blob in EVERY git commit (not just HEAD) against the same patterns.
     Handles repositories with zero commits gracefully (nothing to scan).

Exit code 0 = clean, 1 = findings. This is a lint, not a guarantee: review
findings manually and adjust PATTERNS for your own organisation's needs.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

# Patterns chosen to reflect the source system's real risks without embedding
# the actual secret values. Extend for your own context.
PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("absolute_home_path", re.compile(r"/Users/[A-Za-z0-9._-]+")),
    ("windows_user_path", re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+")),
    ("workbuddy_private_dir", re.compile(r"workbuddy/每日化工信息|Desktop/workbuddy")),
    ("wechat_credential", re.compile(r"(appid|appsecret|app_secret|wechat_config)", re.I)),
    ("api_key_literal", re.compile(r"(api[_-]?key|secret|token)\s*[:=]\s*['\"][^'\"]{8,}")),
    ("media_id", re.compile(r"media_id\s*[:=]\s*['\"][-_0-9A-Za-z]{20,}")),
    ("private_space_id", re.compile(r"spaceId|parentId", re.I)),
    ("internal_ip", re.compile(r"\b192\.168\.\d+\.\d+\b|\b10\.\d+\.\d+\.\d+\b")),
    ("known_brand", re.compile(r"启衡源|光楷集|千文工艺品|IB ChemTech|OpenAgentOps")),
    ("known_person", re.compile(r"姜代杰|姜瑶|Jeremy|Paris")),
    ("real_commodity_token", re.compile(r"\bMMA\b|\bPMMA\b|亚克力|甲基丙烯酸甲酯")),
]

# Files where pattern keywords legitimately appear as *definitions* or docs
# about the audit itself, not as leaked data.
SELF_REFERENCE_ALLOW = {
    "scripts/audit_secrets.py",
    "README.md",
    "INSTALL.md",
}

TEXT_SUFFIXES = {".py", ".md", ".json", ".toml", ".txt", ".example", ".yaml", ".yml"}
SKIP_DIRS = {
    ".git", "__pycache__", ".pytest_cache", "_selftest_output", "output",
    ".venv", "venv", "build", "dist", "*.egg-info",
}


def scan_text(text: str, rel: str) -> list[str]:
    hits: list[str] = []
    for name, rx in PATTERNS:
        if rx.search(text):
            if rel in SELF_REFERENCE_ALLOW and name in {
                "workbuddy_private_dir", "wechat_credential", "known_brand",
                "known_person", "real_commodity_token", "private_space_id",
                "absolute_home_path",
            }:
                continue
            hits.append(f"{name}: {rel}")
    return hits


def scan_worktree(repo: Path) -> list[str]:
    findings: list[str] = []
    for path in sorted(repo.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(repo).as_posix()
        if any(part in SKIP_DIRS for part in path.relative_to(repo).parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name not in {"LICENSE", ".gitignore"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        findings.extend(scan_text(text, rel))
    return findings


def git_history(repo: Path) -> tuple[list[str], int]:
    """Scan all blobs in all commits. Returns (findings, commit_count)."""
    try:
        rev = subprocess.run(
            ["git", "-C", str(repo), "rev-list", "--all"],
            capture_output=True, text=True, check=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return (["git unavailable or not a repository"], 0)

    commits = [c for c in rev.stdout.splitlines() if c.strip()]
    if not commits:
        return ([], 0)

    findings: list[str] = []
    seen: set[str] = set()
    for commit in commits:
        ls = subprocess.run(
            ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", commit],
            capture_output=True, text=True, check=True,
        ).stdout.splitlines()
        for rel in ls:
            if path_suffix(rel) not in TEXT_SUFFIXES and rel not in {"LICENSE", ".gitignore"}:
                continue
            key = f"{commit}:{rel}"
            if key in seen:
                continue
            seen.add(key)
            blob = subprocess.run(
                ["git", "-C", str(repo), "show", f"{commit}:{rel}"],
                capture_output=True, text=True,
            )
            if blob.returncode != 0:
                continue
            # Pass the clean repo-relative path so self-reference allow-listing
            # works; add a commit label only to the reported finding string.
            for finding in scan_text(blob.stdout, rel):
                findings.append(finding.replace(rel, f"{commit[:8]}:{rel}"))
    return findings, len(commits)


def path_suffix(name: str) -> str:
    base = name.rsplit("/", 1)[-1]
    if "." not in base:
        return ""
    return "." + base.rsplit(".", 1)[-1].lower()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = ap.parse_args()
    repo = args.repo.resolve()
    print(f"Auditing: {repo}\n")

    wt = scan_worktree(repo)
    print("== Working tree ==")
    print("  clean" if not wt else "\n".join(f"  HIT {h}" for h in wt))

    hist, commits = git_history(repo)
    print(f"\n== Git history ({commits} commit(s)) ==")
    if commits == 0:
        print("  no commits yet — nothing in history to scan")
    else:
        print("  clean" if not hist else "\n".join(f"  HIT {h}" for h in hist))

    total = len(wt) + len(hist)
    print(f"\nRESULT: {'CLEAN' if total == 0 else f'{total} finding(s)'}")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
