"""Lettering: speech balloons, thought clouds, shouts, captions and sound effects.

Coordinates in a balloon spec are fractions of the panel (0..1):

    balloons:
      - type: speech          # speech | thought | shout | whisper | caption | sfx
        speaker: rina
        text: "Kamu terlambat lagi!"
        at: [0.3, 0.15]       # centre of the balloon (optional; auto-placed if missing)
        tail: [0.45, 0.6]     # where the tail points, usually the speaker's mouth (optional)
        width: 0.45           # max balloon width as a fraction of the panel (optional)
        size: 30              # font size in px (optional)
        angle: -12            # sfx only: rotation in degrees
        color: "#ff3b30"      # sfx only: fill colour
"""
from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

from .util import font_path

SS = 3  # supersampling factor for smooth balloon edges
NO_SPACE_LANGS = ("ja", "zh", "th", "lo", "km", "my")
BUNDLED = (None, "", "comic", "comic-regular", "sfx")  # fonts shipped with comic69 (Latin only)
log = logging.getLogger("comic69")

# scripts the bundled fonts cannot draw, with system fonts known to have them (macOS, Windows, Linux)
SCRIPTS = [
    ("Korean", re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7af]"), [
        "/System/Library/Fonts/AppleSDGothicNeo.ttc", "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
        r"C:\Windows\Fonts\malgun.ttf", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc", "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Bold.ttc",
        "/Library/Fonts/Arial Unicode.ttf"]),
    ("Japanese/Chinese", re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f]"), [
        "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc", r"C:\Windows\Fonts\msgothic.ttc", r"C:\Windows\Fonts\msyh.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Bold.ttc", "/Library/Fonts/Arial Unicode.ttf"]),
    ("Thai", re.compile(r"[\u0e00-\u0e7f]"), [
        "/System/Library/Fonts/Supplemental/Thonburi.ttc", "/System/Library/Fonts/ThonburiUI.ttc",
        r"C:\Windows\Fonts\tahoma.ttf", "/usr/share/fonts/truetype/noto/NotoSansThai-Bold.ttf",
        "/usr/share/fonts/noto/NotoSansThai-Bold.ttf", "/Library/Fonts/Arial Unicode.ttf"]),
    ("Arabic", re.compile(r"[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]"), [
        "/System/Library/Fonts/GeezaPro.ttc", r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf", "/usr/share/fonts/noto/NotoSansArabic-Bold.ttf",
        "/Library/Fonts/Arial Unicode.ttf"]),
    ("Hebrew", re.compile(r"[\u0590-\u05ff\ufb1d-\ufb4f]"), [
        "/System/Library/Fonts/SFHebrew.ttf", "/System/Library/Fonts/ArialHB.ttc", r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansHebrew-Bold.ttf", "/usr/share/fonts/noto/NotoSansHebrew-Bold.ttf",
        "/Library/Fonts/Arial Unicode.ttf"]),
]
_warned: set[str] = set()


def warn_once(msg: str) -> None:
    if msg not in _warned:
        _warned.add(msg)
        log.warning(msg)


def resolve_font(name: str | None, root: Path | None) -> str | None:
    """A font path from comic.yaml is relative to the comic folder, not to where comic69 was started."""
    if name in BUNDLED or not root or Path(name).expanduser().is_absolute():
        return name
    p = Path(root) / name
    return str(p) if p.is_file() else name


def script_of(text: str):
    return next((sc for sc in SCRIPTS if sc[1].search(text or "")), None)


def pick_font(name: str | None, text: str, lang: str = "en", root: Path | None = None) -> str | None:
    """The font to draw `text` with. A font the user set wins; with only the bundled (Latin) fonts,
    text in another script gets a system font that has its letters, or a clear warning."""
    name = resolve_font(name, root)
    sc = script_of(text)
    if not sc:
        return name
    if sc[0] in ("Arabic", "Hebrew") and not features.check("raqm"):
        warn_once(f"text in {sc[0]} needs Pillow with raqm to join letters and run right to left; "
                  "it will look wrong without it (install libraqm, then reinstall Pillow)")
    if name not in BUNDLED:
        return name
    paths = sc[2]
    if sc[0] == "Japanese/Chinese" and lang.lower().startswith("zh"):
        paths = sorted(paths, key=lambda q: "ヒラギノ" in q or "msgothic" in q)
    found = next((q for q in paths if Path(q).is_file()), None)
    if found:
        return found
    warn_once(f"text in {sc[0]} needs a font: set fonts.{lang} in comic.yaml (a .ttf/.otf/.ttc that has those letters)")
    return name


@dataclass
class Style:
    font: str | None = None
    sfx_font: str | None = "sfx"
    size: int = 28
    uppercase: bool = False
    stroke: int = 3
    line_spacing: float = 1.15
    ink: tuple = (20, 20, 20)
    paper: tuple = (255, 255, 255)
    caption_paper: tuple = (255, 246, 200)
    lang: str = "en"
    root: Path | None = None  # comic folder: relative font paths are resolved against it


_font_cache: dict = {}


def get_font(name: str | None, size: int) -> ImageFont.FreeTypeFont:
    key = (name, size)
    if key not in _font_cache:
        try:
            _font_cache[key] = ImageFont.truetype(font_path(name), size)
        except OSError:
            warn_once(f"font '{name}' not found, using the built-in font")
            _font_cache[key] = ImageFont.truetype(font_path(None), size)
    return _font_cache[key]


def wrap(text: str, font: ImageFont.FreeTypeFont, max_w: float, lang: str = "en") -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        tokens = list(para) if lang.split("-")[0] in NO_SPACE_LANGS else re.split(r"(?<=\s)", para)
        cur = ""
        for tok in tokens:
            cand = cur + tok
            if font.getlength(cand.rstrip()) <= max_w or not cur.strip():
                cur = cand
            else:
                lines.append(cur.rstrip())
                cur = tok.lstrip()
            # a single word longer than the line: hard-break it
            while font.getlength(cur.rstrip()) > max_w and len(cur) > 1:
                cut = len(cur) - 1
                while cut > 1 and font.getlength(cur[:cut]) > max_w:
                    cut -= 1
                lines.append(cur[:cut])
                cur = cur[cut:]
        lines.append(cur.rstrip())
    return lines or [""]


def measure(lines: list[str], font: ImageFont.FreeTypeFont, spacing: float) -> tuple[int, int, int]:
    asc, desc = font.getmetrics()
    lh = int((asc + desc) * spacing)
    w = int(max((font.getlength(l) for l in lines), default=0))
    return w, lh * len(lines), lh


def draw_text_block(
    draw: ImageDraw.ImageDraw,
    lines: list[str],
    font: ImageFont.FreeTypeFont,
    cx: float,
    cy: float,
    fill,
    spacing: float,
    stroke: int = 0,
    stroke_fill=None,
) -> None:
    _, h, lh = measure(lines, font, spacing)
    y = cy - h / 2
    for ln in lines:
        w = font.getlength(ln)
        draw.text((cx - w / 2, y), ln, font=font, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
        y += lh


def fit_text(text: str, font_name: str | None, box_w: float, box_h: float, max_size: int, lang: str, spacing: float, min_size: int = 9):
    """Largest font size (<= max_size) whose wrapped text fits in the box."""
    size = max_size
    while size >= min_size:
        font = get_font(font_name, size)
        lines = wrap(text, font, box_w, lang)
        w, h, _ = measure(lines, font, spacing)
        if w <= box_w and h <= box_h:
            return font, lines
        size -= 1
    font = get_font(font_name, min_size)
    return font, wrap(text, font, box_w, lang)


# ---------- shapes (drawn on a supersampled RGBA layer) ----------


def _ellipse_points(cx, cy, rx, ry, n=72):
    return [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _tail_polygon(cx, cy, rx, ry, tx, ty):
    ang = math.atan2(ty - cy, tx - cx)
    half_base = min(rx, ry) * 0.22
    r_edge = math.hypot(rx * math.cos(ang), ry * math.sin(ang))
    spread = math.atan2(half_base, r_edge * 0.75)
    a1, a2 = ang - spread, ang + spread
    p1 = (cx + rx * 0.75 * math.cos(a1), cy + ry * 0.75 * math.sin(a1))
    p2 = (cx + rx * 0.75 * math.cos(a2), cy + ry * 0.75 * math.sin(a2))
    return [p1, (tx, ty), p2]


def _spiky(cx, cy, rx, ry, base=None):
    brx, bry = base or (rx, ry)
    amp = min(brx, bry) * 0.38
    n = max(14, int((brx + bry) / max(amp, 1) * 1.6))
    pts = []
    for i in range(n * 2):
        a = math.pi * i / n
        grow = amp if i % 2 == 0 else 0
        pts.append((cx + (rx + grow) * math.cos(a), cy + (ry + grow) * math.sin(a)))
    return pts


def _draw_shape(d: ImageDraw.ImageDraw, kind, cx, cy, rx, ry, tail, stroke, ink, paper):
    s = stroke
    if kind == "thought":
        bumps = 14
        r_b = min(rx, ry) * 0.42
        circles = [
            (cx + rx * 0.82 * math.cos(2 * math.pi * i / bumps), cy + ry * 0.82 * math.sin(2 * math.pi * i / bumps), r_b)
            for i in range(bumps)
        ]
        trail = []
        if tail:
            tx, ty = tail
            for k, f in enumerate((0.55, 0.75, 0.92)):
                ex, ey = cx + (tx - cx) * f, cy + (ty - cy) * f
                if math.hypot(ex - cx, ey - cy) > max(rx, ry) * 0.95:
                    trail.append((ex, ey, r_b * (0.45 - 0.12 * k)))
        for pass_ in ("ink", "paper"):
            col, grow = (ink, s) if pass_ == "ink" else (paper, 0)
            for x, y, r in circles + trail:
                d.ellipse([x - r - grow, y - r - grow, x + r + grow, y + r + grow], fill=col)
            d.ellipse([cx - rx * 0.85 - grow, cy - ry * 0.85 - grow, cx + rx * 0.85 + grow, cy + ry * 0.85 + grow], fill=col)
        return
    if kind == "caption":
        d.rectangle([cx - rx - s, cy - ry - s, cx + rx + s, cy + ry + s], fill=ink)
        d.rectangle([cx - rx, cy - ry, cx + rx, cy + ry], fill=paper)
        return
    if kind == "shout":
        shape = lambda x, y, a, b: _spiky(x, y, a, b, base=(rx, ry))
    else:
        shape = _ellipse_points
    tail_poly = _tail_polygon(cx, cy, rx, ry, *tail) if tail else None
    # ink pass (grown by the stroke), then paper pass: one clean outline around body + tail
    d.polygon(shape(cx, cy, rx + s, ry + s), fill=ink)
    if tail_poly:
        d.polygon(tail_poly, fill=ink)
        d.line(tail_poly + [tail_poly[0]], fill=ink, width=s * 2, joint="curve")
    d.polygon(shape(cx, cy, rx, ry), fill=paper)
    if tail_poly:
        d.polygon(tail_poly, fill=paper)
    if kind == "whisper":
        # dashed look: punch gaps into the outline
        n = 40
        for i in range(0, n, 2):
            a = 2 * math.pi * i / n
            x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
            r = s * 1.6
            d.ellipse([x - r, y - r, x + r, y + r], fill=paper)


def draw_balloon(page: Image.Image, rect: tuple[int, int, int, int], b: dict, style: Style, text: str, slot: int = 0) -> None:
    """Draw one balloon onto page. rect is the panel rectangle (x0, y0, x1, y1) in page pixels."""
    if not text or not str(text).strip():
        return
    text = str(text)
    kind = (b.get("type") or "speech").lower()
    if kind == "narration":
        kind = "caption"
    x0, y0, x1, y1 = rect
    pw, ph = x1 - x0, y1 - y0
    if style.uppercase and kind != "sfx":
        text = text.upper()

    if kind == "sfx":
        _draw_sfx(page, rect, b, style, text, slot)
        return

    size = int(b.get("size") or style.size)
    font = get_font(pick_font(b.get("font") or style.font, text, style.lang, style.root), size)
    max_w = pw * float(b.get("width") or (0.8 if kind == "caption" else 0.42))
    lines = wrap(text, font, max_w, style.lang)
    tw, th, _ = measure(lines, font, style.line_spacing)

    if kind == "caption":
        rx, ry = tw / 2 + size * 0.6, th / 2 + size * 0.45
    else:
        k = 1.45 if kind == "thought" else 1.25 if kind == "shout" else 1.3
        rx, ry = tw / 2 * k + size * 0.5, th / 2 * k + size * 0.45

    at = b.get("at")
    if at:
        cx, cy = x0 + float(at[0]) * pw, y0 + float(at[1]) * ph
    else:  # auto: stack down the panel, alternating sides; captions hug the top-left
        if kind == "caption":
            cx, cy = x0 + rx + pw * 0.03, y0 + ry + ph * 0.03 + slot * (ry * 2.4)
        else:
            left = slot % 2 == 0
            cx = x0 + (pw * 0.05 + rx if left else pw * 0.95 - rx)
            cy = y0 + ph * 0.06 + ry + slot * ry * 1.7
    # keep inside the panel
    ex, ey = (rx * 1.3, ry * 1.3) if kind in ("shout", "thought") else (rx, ry)
    m = style.stroke + 6
    cx = min(max(cx, x0 + ex + m), x1 - ex - m) if pw > 2 * (ex + m) else x0 + pw / 2
    cy = min(max(cy, y0 + ey + m), y1 - ey - m) if ph > 2 * (ey + m) else y0 + ph / 2

    tail = None
    t = b.get("tail")
    if kind != "caption" and t not in (None, False, "none"):
        if isinstance(t, (list, tuple)):
            tail = (x0 + float(t[0]) * pw, y0 + float(t[1]) * ph)
        else:  # tail: true -> point down toward the panel's middle
            tail = (cx + (x0 + pw / 2 - cx) * 0.3, cy + ry + size * 2.2)
    elif kind in ("speech", "shout", "whisper", "thought") and t is None and b.get("speaker"):
        tail = (cx + (x0 + pw / 2 - cx) * 0.25, cy + ry + size * 1.8)

    # region that holds balloon + tail, drawn supersampled then pasted
    pad = style.stroke * 4 + 4
    xs = [cx - rx * 1.32, cx + rx * 1.32] + ([tail[0]] if tail else [])
    ys = [cy - ry * 1.32, cy + ry * 1.32] + ([tail[1]] if tail else [])
    bx0, by0 = int(min(xs)) - pad, int(min(ys)) - pad
    bx1, by1 = int(max(xs)) + pad, int(max(ys)) + pad
    W, H = bx1 - bx0, by1 - by0
    layer = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    paper = style.caption_paper if kind == "caption" else style.paper
    tl = ((tail[0] - bx0) * SS, (tail[1] - by0) * SS) if tail else None
    _draw_shape(d, kind, (cx - bx0) * SS, (cy - by0) * SS, rx * SS, ry * SS, tl, style.stroke * SS, style.ink + (255,), tuple(paper) + (255,))
    layer = layer.resize((W, H), Image.LANCZOS)
    page.alpha_composite(layer, (bx0, by0)) if page.mode == "RGBA" else page.paste(layer, (bx0, by0), layer)

    draw_text_block(ImageDraw.Draw(page), lines, font, cx, cy, style.ink, style.line_spacing)


def _draw_sfx(page: Image.Image, rect, b: dict, style: Style, text: str, slot: int) -> None:
    x0, y0, x1, y1 = rect
    pw, ph = x1 - x0, y1 - y0
    size = int(b.get("size") or style.size * 2.4)
    font = get_font(pick_font(b.get("font") or style.sfx_font, text, style.lang, style.root), size)
    color = b.get("color") or "#ff3b30"
    stroke = max(3, size // 12)
    w = int(font.getlength(text)) + stroke * 4 + 8
    asc, desc = font.getmetrics()
    h = asc + desc + stroke * 4 + 8
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((stroke * 2 + 4, stroke * 2 + 4), text, font=font, fill=color, stroke_width=stroke, stroke_fill="white")
    if b.get("angle"):
        layer = layer.rotate(float(b["angle"]), expand=True, resample=Image.BICUBIC)
    at = b.get("at") or [0.7, 0.75 - 0.15 * slot]
    cx, cy = x0 + float(at[0]) * pw, y0 + float(at[1]) * ph
    px, py = int(cx - layer.width / 2), int(cy - layer.height / 2)
    page.alpha_composite(layer, (max(px, 0), max(py, 0))) if page.mode == "RGBA" else page.paste(layer, (px, py), layer)


def letter_panel(page: Image.Image, rect, balloons: list[dict], style: Style, texts: dict[str, str] | None = None) -> None:
    """Letter every balloon of one panel. texts overrides balloon text by balloon id (translations)."""
    texts = texts or {}
    slots = {"caption": 0, "sfx": 0, "other": 0}
    for b in balloons or []:
        kind = (b.get("type") or "speech").lower()
        group = "caption" if kind in ("caption", "narration") else "sfx" if kind == "sfx" else "other"
        text = texts.get(str(b.get("id")), b.get("text", ""))
        draw_balloon(page, rect, b, style, text, slots[group])
        slots[group] += 1
