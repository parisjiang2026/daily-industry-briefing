"""Command-line entry point: ``python -m daily_brief``."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from . import __version__
from .fonts import resolve_font
from .parse import parse_all
from .profile import load_json, load_profile, validate_brief_data, validate_profile
from .render import Renderer, check_budget
from .verify import verify_payload


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="daily-brief",
        description="Profile-driven daily briefing image generator (generic engine).",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check-profile", help="validate a profile JSON")
    check.add_argument("profile", type=Path)

    render = sub.add_parser("render", help="render a brief to PNG files")
    render.add_argument("--profile", type=Path, required=True)
    render.add_argument("--data", type=Path, required=True)
    render.add_argument("--out", type=Path, required=True)
    render.add_argument("--date", dest="brief_date", help="issue date YYYY-MM-DD (default: today)")
    render.add_argument("--font", help="CJK font path override")
    render.add_argument("--manifest", type=Path, help="write render manifest JSON here")

    parse = sub.add_parser("parse", help="parse markdown into card payload, print JSON")
    parse.add_argument("--markdown", type=Path, required=True)
    parse.add_argument("--profile", type=Path, required=True)

    verify = sub.add_parser("verify", help="run fact-verification rules on a payload")
    verify.add_argument("payload", type=Path, help="JSON with claims/directions/narrative")

    selftest = sub.add_parser("selftest", help="render the bundled synthetic example")
    selftest.add_argument("--out", type=Path, help="output dir (default: temporary)")
    selftest.add_argument("--font", help="CJK font path override")
    return p


def cmd_check_profile(args) -> int:
    report = validate_profile(load_json(args.profile))
    for e in report.errors:
        print("ERROR", e)
    for w in report.warnings:
        print("WARN ", w)
    if report.ok:
        print("profile OK")
    return 0 if report.ok else 1


def cmd_render(args) -> int:
    profile = load_profile(args.profile)
    data = load_json(args.data)
    dreport = validate_brief_data(data)
    if not dreport.ok:
        print("Invalid brief data:", file=sys.stderr)
        for e in dreport.errors:
            print("  ERROR", e, file=sys.stderr)
        return 1

    issue = date.fromisoformat(args.brief_date) if args.brief_date else date.today()
    renderer = Renderer(profile, resolve_font(override=args.font), brief_date=issue)
    manifest = renderer.render_all(data, args.out)

    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(
            json.dumps({"manifest": manifest}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    warnings = check_budget(manifest)
    if warnings:
        print("\nHeight budget warnings:", file=sys.stderr)
        for w in warnings:
            print("  ", w, file=sys.stderr)
    print(f"DONE: {len(manifest)} pages -> {args.out}")
    return 0


def cmd_parse(args) -> int:
    profile = load_profile(args.profile)
    markdown = args.markdown.read_text(encoding="utf-8")
    parsed = parse_all(markdown, profile)
    print(json.dumps(parsed, ensure_ascii=False, indent=2))
    return 0


def cmd_verify(args) -> int:
    payload = load_json(args.payload)
    report = verify_payload(payload)
    print(json.dumps(report.as_dict(), ensure_ascii=False, indent=2))
    return 0 if report.ok else 1


def cmd_selftest(args) -> int:
    root = Path(__file__).resolve().parents[2]
    profile_path = root / "profiles" / "example" / "profile.json"
    data_path = root / "profiles" / "example" / "brief_data.json"
    out = args.out or (Path.cwd() / "_selftest_output")
    print(f"selftest profile: {profile_path}")
    print(f"selftest output : {out}")
    return cmd_render(
        argparse.Namespace(
            profile=profile_path, data=data_path, out=out,
            brief_date="2026-01-05", font=args.font, manifest=None,
        )
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return {
        "check-profile": cmd_check_profile,
        "render": cmd_render,
        "parse": cmd_parse,
        "verify": cmd_verify,
        "selftest": cmd_selftest,
    }[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
