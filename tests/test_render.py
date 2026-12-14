from datetime import date
from pathlib import Path

from PIL import Image

from daily_brief.fonts import resolve_font, assert_cjk
from daily_brief.profile import load_json
from daily_brief.render import Renderer, check_budget

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles" / "example" / "profile.json"
DATA = ROOT / "profiles" / "example" / "brief_data.json"


def make_renderer():
    return Renderer(load_json(PROFILE), resolve_font(), brief_date=date(2026, 1, 5))


def test_font_resolves_and_renders_cjk():
    spec = resolve_font()
    assert_cjk(spec)  # raises if tofu


def test_render_all_synthetic(tmp_path):
    r = make_renderer()
    manifest = r.render_all(load_json(DATA), tmp_path)
    assert len(manifest) == 4
    assert [m["kind"] for m in manifest] == ["cover", "cards", "cards", "table"]
    assert all(Path(tmp_path, m["file"]).is_file() for m in manifest)
    assert all(m["width"] == 1080 for m in manifest)
    assert all(m["ok"] for m in manifest), check_budget(manifest)


def test_rendered_images_have_real_content(tmp_path):
    r = make_renderer()
    r.render_all(load_json(DATA), tmp_path)
    cover = Image.open(tmp_path / "00-cover.png").convert("RGB")
    colors = cover.getcolors(maxcolors=1_000_000)
    assert colors is not None and len(colors) > 10  # not a blank canvas


def test_cover_light_background_not_polluted_by_halo(tmp_path):
    """Regression: pasting RGBA halo without a mask painted the top half black."""
    r = make_renderer()
    r.render_all(load_json(DATA), tmp_path)
    cover = Image.open(tmp_path / "00-cover.png").convert("RGB")
    # Sample the top strip away from text: profile declares a LIGHT cover.
    top = [cover.getpixel((x, 60)) for x in (10, 300, 700, 1070)]
    assert all(sum(px) / 3 > 180 for px in top), f"cover top too dark: {top}"


def test_no_branding_assets_in_output(tmp_path):
    r = make_renderer()
    r.render_all(load_json(DATA), tmp_path)
    names = {p.name.lower() for p in tmp_path.iterdir()}
    assert not any(("logo" in n or "qr" in n or "wechat" in n) for n in names)


def test_check_budget_flags_oversize():
    assert check_budget([{"file": "x", "height": 3000, "budget": 2500, "ok": False}])


def test_font_override_bad_path_raises(tmp_path):
    import pytest
    with pytest.raises(Exception):
        Renderer(load_json(PROFILE), resolve_font(override=str(tmp_path / "none.ttf")))
