"""Generic briefing image renderer.

All colours, labels, sizes and page composition come from a profile dict.
This module knows nothing about any specific industry. The layout primitives
(card pages and table pages) are extracted from a battle-tested production
renderer: sentence-aware wrapping, measured table cells, zebra striping,
watermark numbering and height-budget self-checks.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .fonts import FontSpec, assert_cjk
from .text import cut_at_sentence, direction_of, title_main, wrap_by_width

WEEKDAY_CN = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
WEEKDAY_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _rgb(value: Any) -> tuple[int, int, int]:
    if isinstance(value, (list, tuple)) and len(value) == 3:
        return tuple(int(v) for v in value)  # type: ignore[return-value]
    if isinstance(value, str):
        s = value.lstrip("#")
        if len(s) == 6:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    raise ValueError(f"Invalid RGB colour: {value!r}; use [r,g,b] or '#RRGGBB'")


def _rgba(color: tuple[int, int, int], alpha: int) -> tuple[int, int, int, int]:
    return (*color, alpha)


class Renderer:
    """Render a briefing from a validated profile.

    Profile keys (see profiles/example/profile.json for a full example)::

        canvas:   {width, margin, badge, badge_gap}
        palette:  {bg_top, bg_bot, cover_bg_top, cover_bg_bot, ink, muted,
                   up, down, flat, dim, line, cover_ink, cover_sub}
        type:     {kicker, title, subtitle, card_title, card_body, cell, note, footer, watermark}
        dates:    {label: "zh"|"en"}
        meta:     {kicker_template, cover_title_lines, cover_subtitle_template,
                   source_line, footer_note}
    """

    def __init__(self, profile: dict, font: FontSpec, *, brief_date: date | None = None):
        assert_cjk(font)
        self.p = profile
        self.font = font
        self.brief_date = brief_date or date.today()

        canvas = profile["canvas"]
        self.W = int(canvas.get("width", 1080))
        self.MARGIN = int(canvas.get("margin", 72))
        self.BADGE = int(canvas.get("badge", 64))
        self.BADGE_GAP = int(canvas.get("badge_gap", 24))
        self.CONTENT_W = self.W - self.MARGIN * 2
        self.TEXT_W = self.CONTENT_W - self.BADGE - self.BADGE_GAP

        pal = profile["palette"]
        self.P = {k: _rgb(v) for k, v in pal.items()}

        typ = profile["type"]
        self.T = {k: int(v) for k, v in typ.items()}

        # Derived geometry (kept proportional so custom widths still work).
        self.HEADER_TOP_PAD = 68
        self.HEADER_BOT_PAD = 46
        self.FOOT_TOP_PAD = 40
        self.FOOT_BOT_PAD = 44
        self.CARD_LH_T = self.T["card_title"] + 16
        self.CARD_LH_B = self.T["card_body"] + 16
        self.ROW_H = self.T["cell"] + 40
        self.HEAD_ROW_H = self.T["cell"] + 30
        self.GROUP_TITLE_H = 66
        self.NOTE_LH = 44
        self.BODY_LH = self.T["cell"] + 4

        lang = profile.get("dates", {}).get("label", "zh")
        weekdays = WEEKDAY_CN if lang == "zh" else WEEKDAY_EN
        self.date_label = (
            f"{self.brief_date.strftime('%Y.%m.%d')} · "
            f"{weekdays[self.brief_date.weekday()]}"
        )
        self.iso_date = self.brief_date.isoformat()

    # ---------- font / measure ----------
    def reg(self, size: int) -> ImageFont.FreeTypeFont:
        return self.font.regular(size)

    def bold(self, size: int) -> ImageFont.FreeTypeFont:
        return self.font.bold(size)

    def measure(self, text: str, font: ImageFont.FreeTypeFont) -> float:
        return font.getlength(text)

    def wrap(self, text: str, font: ImageFont.FreeTypeFont, width: float) -> list[str]:
        return wrap_by_width(text, lambda s: self.measure(s, font), width)

    # ---------- shared primitives ----------
    def _gradient(self, size: tuple[int, int], top, bottom) -> Image.Image:
        w, h = size
        img = Image.new("RGB", (w, h))
        px = img.load()
        for y in range(h):
            t = y / max(1, h - 1)
            row = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            for x in range(w):
                px[x, y] = row
        return img

    def _glow(self, draw: ImageDraw.ImageDraw, accent, height: int) -> None:
        for y in range(height):
            t = y / max(1, height - 1)
            alpha = int((1 - t) ** 2 * 90)
            draw.rectangle([0, y, self.W, y + 1], fill=_rgba(accent, alpha))

    def _color_of(self, cell: str):
        d = direction_of(cell)
        return {  # type: ignore[return-value]
            "up": self.P["up"],
            "down": self.P["down"],
            "flat": self.P["flat"],
        }[d]

    def _kicker(self) -> str:
        tpl = self.p["meta"].get("kicker_template", "{date}")
        return tpl.format(date=self.date_label, iso_date=self.iso_date)

    def _head_height(self, title: str, page_no: int) -> int:
        dm = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        wm_w = self.measure(f"{page_no:02d}", self.bold(self.T["watermark"]))
        avail = self.W - self.MARGIN - wm_w - 60 - self.MARGIN
        n = max(1, len(self.wrap(title, self.bold(self.T["title"]), avail)))
        return (
            self.HEADER_TOP_PAD
            + 40
            + n * (self.T["title"] + 8)
            + 12
            + self.T["subtitle"]
            + 20
            + self.HEADER_BOT_PAD
        )

    def _draw_header(self, draw, title: str, subtitle: str, accent, page_no: int) -> int:
        y = self.HEADER_TOP_PAD
        draw.text((self.MARGIN, y), self._kicker(), font=self.reg(self.T["kicker"]), fill=accent)
        y += 40
        wm_w = self.measure(f"{page_no:02d}", self.bold(self.T["watermark"]))
        avail = self.W - self.MARGIN - wm_w - 60 - self.MARGIN
        for line in self.wrap(title, self.bold(self.T["title"]), avail):
            draw.text((self.MARGIN, y), line, font=self.bold(self.T["title"]), fill=self.P["ink"])
            y += self.T["title"] + 8
        y += 12
        draw.text((self.MARGIN, y), subtitle, font=self.reg(self.T["subtitle"]), fill=self.P["muted"])
        y += self.T["subtitle"] + 20
        draw.rectangle([self.MARGIN, y, self.MARGIN + 120, y + 6], fill=accent)

        wm = f"{page_no:02d}"
        f_wm = self.bold(self.T["watermark"])
        ww = self.measure(wm, f_wm)
        draw.text(
            (self.W - self.MARGIN - ww, self.HEADER_TOP_PAD + 30),
            wm, font=f_wm, fill=_rgba(accent, 15),
        )
        return y + self.HEADER_BOT_PAD

    def _draw_footer(self, draw, y: int, page_no: int, total: int, accent) -> int:
        y += self.FOOT_TOP_PAD
        draw.line([(self.MARGIN, y), (self.W - self.MARGIN, y)],
                  fill=_rgba(self.P["ink"], 20), width=1)
        y += 26
        f = self.reg(self.T["footer"])
        draw.text((self.MARGIN, y), self.p["meta"]["source_line"], font=f, fill=self.P["dim"])
        page_txt = f"{page_no:02d} / {total:02d}"
        pw = self.measure(page_txt, f)
        draw.text((self.W - self.MARGIN - pw, y), page_txt, font=f, fill=accent)
        return y

    def _save(self, img: Image.Image, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        img.convert("RGB").save(path, "PNG")
        print(f"saved {path.name} {img.width}x{img.height}")

    # ---------- page: cover ----------
    def draw_cover(self, out_path: Path) -> None:
        meta = self.p["meta"]
        H = int(self.p["canvas"].get("cover_height", 1920))
        img = self._gradient(
            (self.W, H), self.P["cover_bg_top"], self.P["cover_bg_bot"]
        )
        draw = ImageDraw.Draw(img, "RGBA")

        accent = self.P.get("cover_accent", self.P["up"])
        halo = Image.new("RGBA", (self.W, 900), (0, 0, 0, 0))
        ImageDraw.Draw(halo).ellipse(
            [self.W // 2 - 460, -300 - 460, self.W // 2 + 460, -300 + 460],
            fill=_rgba(accent, 18),
        )
        # The mask argument is essential: pasting an RGBA layer onto an RGB
        # canvas without it treats transparent pixels as opaque black.
        blurred = halo.filter(ImageFilter.GaussianBlur(150))
        img.paste(blurred, (0, 0), blurred)

        draw.text((self.MARGIN, 120), self._kicker(), font=self.reg(30), fill=accent)
        draw.rectangle([self.MARGIN, 168, self.MARGIN + 120, 174], fill=accent)

        lines = list(meta["cover_title_lines"])
        base_y, gap, sizes = 470, 205, [200, 152, 180]
        for i, line in enumerate(lines[:3]):
            f = self.bold(sizes[i] if i < len(sizes) else sizes[-1])
            nw = self.measure(line, f)
            draw.text(((self.W - nw) // 2, base_y + i * gap), line, font=f,
                      fill=self.P["cover_ink"] if i < len(lines) - 1 else accent)

        y = base_y + len(lines) * gap + 20
        sub = meta.get("cover_subtitle_template", "{count} sections").format(
            count=len(self.p["sections"]), date=self.date_label, iso_date=self.iso_date
        )
        nw = self.measure(sub, self.reg(42))
        draw.text(((self.W - nw) // 2, y), sub, font=self.reg(42), fill=self.P["cover_sub"])

        y += 90
        nw = self.measure(self.date_label, self.bold(58))
        draw.text(((self.W - nw) // 2, y), self.date_label, font=self.bold(58),
                  fill=self.P["cover_ink"])

        # Section colour strip + legend cards (no branding, no logo).
        sections = [s for s in self.p["sections"] if s.get("show_on_cover", True)]
        if sections:
            seg_w = self.W // max(1, len(sections))
            y += 170
            for i, s in enumerate(sections):
                c = _rgb(s["accent"])
                draw.rectangle([i * seg_w, y, (i + 1) * seg_w, y + 8], fill=c)
            y += 130
            card_w, card_h, spacing = 176, 164, 12
            total_w = len(sections) * card_w + (len(sections) - 1) * spacing
            x_start = (self.W - total_w) // 2
            for i, s in enumerate(sections):
                c = _rgb(s["accent"])
                x = x_start + i * (card_w + spacing)
                draw.rounded_rectangle([x, y, x + card_w, y + card_h], radius=14,
                                       fill=(255, 255, 255), outline=_rgba(c, 210), width=2)
                draw.rectangle([x, y, x + card_w, y + 10], fill=c)
                draw.text((x + 14, y + 26), f"{i + 1:02d}", font=self.bold(30), fill=c)
                ty = y + 84
                for ln in self.wrap(s["title"], self.bold(24), card_w - 24):
                    draw.text((x + 14, ty), ln, font=self.bold(24), fill=self.P["cover_ink"])
                    ty += 32

        if meta.get("footer_note"):
            draw.text((self.MARGIN, H - 80), meta["footer_note"],
                      font=self.reg(22), fill=self.P["cover_sub"])
        self._save(img, out_path)

    # ---------- page: cards ----------
    def draw_cards(
        self, out_path: Path, *, title: str, subtitle: str, accent,
        cards: list[dict], notes: list[str], page_no: int, total: int,
    ) -> None:
        limit = title_main(self.p["meta"].get("_title_limit", "")) or None
        prepared = []
        for i, c in enumerate(cards):
            t = title_main(str(c["title"]))
            if limit and len(t) > int(limit):
                t = cut_at_sentence(t, int(limit))
            tl = self.wrap(t, self.bold(self.T["card_title"]), self.TEXT_W)
            bl = self.wrap(str(c["body"]), self.reg(self.T["card_body"]), self.TEXT_W)
            h = 20 + len(tl) * self.CARD_LH_T + 8 + len(bl) * self.CARD_LH_B + 20
            prepared.append((i + 1, tl, bl, h))

        notes_lines = [self.wrap(n, self.reg(26), self.CONTENT_W) for n in notes]
        note_h = sum(len(ls) * self.NOTE_LH for ls in notes_lines) + (20 if notes else 0)
        H = (
            self._head_height(title, page_no)
            + sum(item[3] for item in prepared)
            + note_h
            + self.FOOT_TOP_PAD + 26 + 30 + self.FOOT_BOT_PAD
        )
        img = self._gradient((self.W, H), self.P["bg_top"], self.P["bg_bot"])
        draw = ImageDraw.Draw(img, "RGBA")
        self._glow(draw, accent, min(520, H))
        y = self._draw_header(draw, title, subtitle, accent, page_no)

        for idx, tl, bl, h in prepared:
            draw.line([(self.MARGIN + self.BADGE + self.BADGE_GAP, y), (self.W - self.MARGIN, y)],
                      fill=_rgba(self.P["ink"], 14), width=1)
            y += 20
            cy = y + self.BADGE // 2
            draw.ellipse([self.MARGIN, y, self.MARGIN + self.BADGE, y + self.BADGE], fill=accent)
            num = str(idx)
            f_num = self.bold(32 if idx < 10 else 28)
            nb = draw.textbbox((0, 0), num, font=f_num)
            draw.text(
                (self.MARGIN + self.BADGE // 2 - (nb[2] - nb[0]) / 2 - nb[0],
                 cy - (nb[3] - nb[1]) / 2 - nb[1]),
                num, font=f_num, fill=self.P["bg_top"],
            )
            tx = self.MARGIN + self.BADGE + self.BADGE_GAP
            ty = y
            for line in tl:
                draw.text((tx, ty), line, font=self.bold(self.T["card_title"]), fill=(255, 255, 255))
                ty += self.CARD_LH_T
            ty += 8
            for line in bl:
                draw.text((tx, ty), line, font=self.reg(self.T["card_body"]), fill=self.P["muted"])
                ty += self.CARD_LH_B
            y += h - 20

        if notes:
            y += 20
            for n, lines in zip(notes, notes_lines):
                for ln in lines:
                    draw.text((self.MARGIN, y), ln, font=self.reg(26), fill=self.P["dim"])
                    y += self.NOTE_LH
        self._draw_footer(draw, y, page_no, total, accent)
        self._save(img, out_path)

    # ---------- page: table ----------
    def draw_table(
        self, out_path: Path, *, title: str, subtitle: str, accent,
        groups: list[list], notes: list[str], page_no: int, total: int,
    ) -> None:
        """``groups`` entries are ``[group_title|None, headers, rows, ratios]``.

        Each row's cell text may be a plain string or ``{"v": str, "dir": str}``
        to force a direction colour; otherwise the leading sign is used.
        """
        f_cell = self.reg(self.T["cell"])
        layout: list[list[list[str]]] = []
        body_h = 0
        for gtitle, _headers, rows, ratios in groups:
            if gtitle:
                body_h += self.GROUP_TITLE_H
            body_h += self.HEAD_ROW_H
            for row in rows:
                cols = []
                max_lines = 1
                for i, cell in enumerate(row):
                    cw = int(self.CONTENT_W * ratios[i])
                    text = cell["v"] if isinstance(cell, dict) else str(cell)
                    lines = self.wrap(text, f_cell, cw - 16)
                    cols.append(lines)
                    max_lines = max(max_lines, len(lines))
                layout.append(cols)
                body_h += max(self.ROW_H, max_lines * self.BODY_LH + 24)
        notes_lines = [self.wrap(n, self.reg(26), self.CONTENT_W) for n in notes]
        body_h += sum(len(ls) * self.NOTE_LH for ls in notes_lines) + (20 if notes else 0)

        H = self._head_height(title, page_no) + body_h + self.FOOT_TOP_PAD + 26 + 30 + self.FOOT_BOT_PAD
        img = self._gradient((self.W, H), self.P["bg_top"], self.P["bg_bot"])
        draw = ImageDraw.Draw(img, "RGBA")
        self._glow(draw, accent, min(520, H))
        y = self._draw_header(draw, title, subtitle, accent, page_no)

        f_head = self.bold(self.T["cell"])
        li = 0
        for gtitle, headers, rows, ratios in groups:
            xs, acc = [], 0.0
            for r in ratios:
                xs.append(self.MARGIN + int(self.CONTENT_W * acc))
                acc += r
            xs.append(self.MARGIN + self.CONTENT_W)
            if gtitle:
                y += 22
                draw.text((self.MARGIN, y), gtitle, font=self.bold(34), fill=accent)
                y += self.GROUP_TITLE_H - 22
            for i, htxt in enumerate(headers):
                draw.text((xs[i] + 8, y + 14), htxt, font=f_head, fill=accent)
            y += self.HEAD_ROW_H
            draw.line([(self.MARGIN, y), (self.W - self.MARGIN, y)], fill=_rgba(accent, 140), width=2)
            y += 2

            for row in rows:
                cols = layout[li]
                li += 1
                rh = max(self.ROW_H, len(cols[0]) * self.BODY_LH + 24)
                if li % 2 == 0:
                    draw.rectangle([self.MARGIN, y, self.W - self.MARGIN, y + rh],
                                   fill=_rgba(self.P["ink"], 8))
                for i, lines in enumerate(cols):
                    x, ty = xs[i] + 8, y + 12
                    cell = row[i]
                    forced = cell.get("dir") if isinstance(cell, dict) else None
                    for j, line in enumerate(lines):
                        col = (255, 255, 255) if i == 0 else (
                            {"up": self.P["up"], "down": self.P["down"], "flat": self.P["flat"]}[forced]
                            if forced else self._color_of(line)
                        )
                        draw.text((x, ty), line, font=f_cell, fill=col)
                        ty += self.BODY_LH
                y += rh
                draw.line([(self.MARGIN, y), (self.W - self.MARGIN, y)],
                          fill=_rgba(self.P["ink"], 12), width=1)

        if notes:
            y += 20
            for lines in notes_lines:
                for ln in lines:
                    draw.text((self.MARGIN, y), ln, font=self.reg(26), fill=self.P["dim"])
                    y += self.NOTE_LH
        self._draw_footer(draw, y, page_no, total, accent)
        self._save(img, out_path)

    # ---------- orchestration ----------
    def render_all(self, data: dict, out_dir: Path) -> list[dict]:
        """Render every section in profile order. Returns a manifest.

        Each manifest row: ``{file, section_id, kind, width, height, budget, ok}``.
        Rendering never mutates the input data.
        """
        out_dir.mkdir(parents=True, exist_ok=True)
        manifest: list[dict] = []
        sections = self.p["sections"]
        total = sum(1 for s in sections if s.get("kind") != "cover")
        body_sections = [s for s in sections if s.get("kind") != "cover"]
        sec_data = data.get("sections", {})

        page_no = 0
        for section in sections:
            kind = section.get("kind", "cards")
            filename = section["file"]
            accent = _rgb(section["accent"])
            out_path = out_dir / filename
            budget = int(section.get("height_budget", 2500))

            if kind == "cover":
                before = out_path.stat().st_mtime_ns if out_path.exists() else None
                self.draw_cover(out_path)
            else:
                page_no += 1
                payload = sec_data.get(section["id"], {})
                subtitle = section.get("subtitle_template", "").format(
                    content_date=data.get("content_date", ""),
                    iso_date=self.iso_date,
                )
                if kind == "cards":
                    self.draw_cards(
                        out_path,
                        title=section["title"], subtitle=subtitle, accent=accent,
                        cards=payload.get("cards", []),
                        notes=payload.get("notes", []),
                        page_no=page_no, total=total,
                    )
                elif kind == "table":
                    self.draw_table(
                        out_path,
                        title=section["title"], subtitle=subtitle, accent=accent,
                        groups=payload.get("groups", []),
                        notes=payload.get("notes", []),
                        page_no=page_no, total=total,
                    )
                else:
                    raise ValueError(f"Unknown section kind: {kind!r}")

            with Image.open(out_path) as im:
                w, h = im.size
            manifest.append({
                "file": filename,
                "section_id": section["id"],
                "kind": kind,
                "width": w,
                "height": h,
                "budget": budget,
                "ok": h <= budget,
            })
        return manifest


def check_budget(manifest: list[dict]) -> list[str]:
    """Return human-readable warnings for pages exceeding their budget."""
    return [
        f"{row['file']}: {row['height']}px > budget {row['budget']}px"
        for row in manifest
        if not row["ok"]
    ]
