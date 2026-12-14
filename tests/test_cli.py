import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    return subprocess.run(
        [sys.executable, "-m", "daily_brief", *map(str, args)],
        cwd=ROOT, capture_output=True, text=True,
        env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin:/usr/local/bin"},
    )


def test_cli_check_profile_ok():
    result = run("check-profile", ROOT / "profiles/example/profile.json")
    assert result.returncode == 0, result.stderr
    assert "profile OK" in result.stdout


def test_cli_render_with_manifest(tmp_path):
    manifest = tmp_path / "m.json"
    result = run(
        "render",
        "--profile", ROOT / "profiles/example/profile.json",
        "--data", ROOT / "profiles/example/brief_data.json",
        "--out", tmp_path / "out",
        "--date", "2026-01-05",
        "--manifest", manifest,
    )
    assert result.returncode == 0, result.stderr
    m = json.loads(manifest.read_text(encoding="utf-8"))["manifest"]
    assert len(m) == 4
    assert all(row["ok"] for row in m)


def test_cli_parse_prints_json():
    result = run(
        "parse",
        "--markdown", ROOT / "profiles/example/source.md",
        "--profile", ROOT / "profiles/example/profile.json",
    )
    assert result.returncode == 0, result.stderr
    parsed = json.loads(result.stdout)
    assert "world" in parsed and "domestic" in parsed


def test_cli_verify_flags_intentional_errors():
    result = run("verify", ROOT / "profiles/example/verification_sample.json")
    assert result.returncode == 1  # by design: sample contains BAD-EXAMPLE entries
    report = json.loads(result.stdout)
    # 3 designed failures: missing three-elements claim, wrong-direction pair,
    # and an unresolved TODO placeholder.
    assert report["error_count"] >= 3
    assert not report["ok"]


def test_cli_selftest(tmp_path):
    result = run("selftest", "--out", tmp_path / "self")
    assert result.returncode == 0, result.stderr
    assert len(list((tmp_path / "self").glob("*.png"))) == 4
