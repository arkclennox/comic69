"""Page layout: where each panel goes, and rendering a chapter into finished page images.

Two formats:
  * page    - classic manga/comic pages. `layout: [1, 2]` means two rows: 1 panel, then 2.
              Optional `heights: [2, 1]` weights the rows, `widths: [[1], [2, 1]]` weights panels.
  * webtoon - one vertical strip per script page; every panel spans the full width, and its
              height comes from `height` (px) or the panel image's shape.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from .lettering import Style, letter_panel, resolve_font
from .project import Chapter
from .util import Comic69Error

# largest side each format can store; taller webtoon strips are cut into several page files
MAX_SIDE = {"webp": 16383, "jpg": 65500, "jpeg": 65500}

Rect = tuple[int, int, int, int]


def page_settings(ch: Chapter) -> dict:
    p, c = ch.project.data, ch.data
    fmt = ch.format
    width = int(c.get("webtoon_width") or p.get("webtoon_width") or 800) if fmt == "webtoon" else int(
        (c.get("page_size") or p.get("page_size") or [1600, 2400])[0]
    )
    height = None if fmt == "webtoon" else int((c.get("page_size") or p.get("page_size") or [1600, 2400])[1])
    return {
        "format": fmt,
        "width": width,
        "height": height,
        "margin": int(c.get("margin", p.get("margin", 40 if fmt == "page" else 0))),
        "gutter": int(c.get("gutter", p.get("gutter", 24 if fmt == "page" else 60))),
        "border": int(c.get("border", p.get("border", 4 if fmt == "page" else 0))),
        "background": c.get("background", p.get("background", "white")),
    }


def _weights(ws, n):
    ws = list(ws or [])[:n]
    ws += [1] * (n - len(ws))
    return [float(w) for w in ws]


def page_rects(page: dict, s: dict) -> list[Rect]:
    """Panel rectangles for a classic page."""
    panels = page.get("panels") or []
    rows = page.get("layout") or [1] * len(panels)
    if isinstance(rows, int):
        rows = [rows]
    if sum(rows) < len(panels):  # extra panels -> one more row each
        rows = list(rows) + [1] * (len(panels) - sum(rows))
    W, H, m, g = s["width"], s["height"], s["margin"], s["gutter"]
    hw = _weights(page.get("heights"), len(rows))
    avail_h = H - 2 * m - g * (len(rows) - 1)
    rects: list[Rect] = []
    y = m
    widths = page.get("widths") or []
    for ri, n in enumerate(rows):
        rh = avail_h * hw[ri] / sum(hw)
        ww = _weights(widths[ri] if ri < len(widths) else None, n)
        avail_w = W - 2 * m - g * (n - 1)
        x = m
        for ci in range(n):
            cw = avail_w * ww[ci] / sum(ww)
            rects.append((int(x), int(y), int(x + cw), int(y + rh)))
            x += cw + g
        y += rh + g
    return rects[: len(panels)]


def webtoon_heights(ch: Chapter, page: dict, s: dict) -> list[int]:
    out = []
    for panel in page.get("panels") or []:
        if panel.get("height"):
            out.append(int(panel["height"]))
            continue
        path = ch.panel_path(panel)
        if path and path.exists():
            with Image.open(path) as im:
                out.append(int(s["width"] * im.height / im.width))
        else:
            out.append(int(s["width"] * float(panel.get("aspect", 1.25))))
    return out


def panel_size(ch: Chapter, page_index: int, panel_index: int) -> tuple[int, int]:
    """Pixel size a panel will occupy; image generation uses it to pick the right shape."""
    s = page_settings(ch)
    page = ch.pages()[page_index]
    if s["format"] == "webtoon":
        panel = page["panels"][panel_index]
        h = int(panel.get("height") or s["width"] * float(panel.get("aspect", 1.25)))
        return s["width"], h
    x0, y0, x1, y1 = page_rects(page, s)[panel_index]
    return x1 - x0, y1 - y0


def flatten(im: Image.Image, background="white") -> Image.Image:
    """RGB copy of im; transparent parts (RGBA, LA, palette with transparency) go onto `background`."""
    if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, background)
        return Image.alpha_composite(bg, im).convert("RGB")
    return im.convert("RGB")


def fit_image(im: Image.Image, size: tuple[int, int], focus=(0.5, 0.5)) -> Image.Image:
    return ImageOps.fit(flatten(im), size, Image.LANCZOS, centering=tuple(focus))


def lettering_style(ch: Chapter, lang: str | None, s: dict) -> Style:
    p = ch.project.data
    lang = lang or ch.language
    fonts = p.get("fonts", {}) or {}
    root = ch.project.root
    default_size = round(s["width"] / (36 if s["format"] == "page" else 28))
    return Style(
        font=resolve_font(fonts.get(lang) or fonts.get("default"), root),
        sfx_font=resolve_font(fonts.get("sfx", "sfx"), root),
        root=root,
        size=int(ch.data.get("font_size") or p.get("font_size") or default_size),
        uppercase=bool(p.get("uppercase", False)),
        lang=lang,
    )


def _placeholder(size, text):
    im = Image.new("RGB", size, (235, 235, 240))
    d = ImageDraw.Draw(im)
    d.line([0, 0, *size], fill=(200, 200, 210), width=3)
    d.line([0, size[1], size[0], 0], fill=(200, 200, 210), width=3)
    d.text((12, 12), text, fill=(120, 120, 130))
    return im


def render_page(ch: Chapter, page_index: int, lang: str | None = None, letter: bool = True) -> Image.Image:
    s = page_settings(ch)
    page = ch.pages()[page_index] or {}
    panels = page.get("panels") or []
    texts = ch.translations(lang) if letter else {}
    style = lettering_style(ch, lang, s)

    if s["format"] == "webtoon":
        hs = webtoon_heights(ch, page, s)
        total = sum(hs) + s["gutter"] * max(0, len(hs) - 1) + 2 * s["margin"]
        rects, y = [], s["margin"]
        for h in hs:
            rects.append((s["margin"], y, s["width"] - s["margin"], y + h))
            y += h + s["gutter"]
        canvas = Image.new("RGBA", (s["width"], max(1, total)), s["background"])
    else:
        rects = page_rects(page, s)
        canvas = Image.new("RGBA", (s["width"], s["height"]), s["background"])

    d = ImageDraw.Draw(canvas)
    for panel, r in zip(panels, rects):
        size = (r[2] - r[0], r[3] - r[1])
        path = ch.panel_path(panel)
        if path and path.exists():
            with Image.open(path) as im:
                tile = fit_image(im, size, panel.get("focus", (0.5, 0.5)))
        else:
            tile = _placeholder(size, f"{panel.get('id', '')}: no image yet")
        canvas.paste(tile, r[:2])
        if s["border"]:
            d.rectangle(r, outline="black", width=s["border"])
    if letter:
        for panel, r in zip(panels, rects):
            letter_panel(canvas, r, panel.get("balloons") or [], style, texts)
    return canvas.convert("RGB")


def _save(im: Image.Image, base: Path, fmt: str) -> list[Path]:
    """Write one rendered page; a strip taller than the format allows becomes base-01, base-02, ..."""
    from .util import image_to_bytes

    limit = MAX_SIDE.get(fmt.lower())
    if limit and im.width > limit:  # too wide to split sensibly: keep it whole as PNG
        fmt, limit = "png", None
    parts = [im] if not limit or im.height <= limit else [
        im.crop((0, y, im.width, min(im.height, y + limit))) for y in range(0, im.height, limit)]
    paths = []
    for k, part in enumerate(parts, 1):
        p = base.with_name(base.name + (f"-{k:02d}" if len(parts) > 1 else "") + f".{fmt}")
        try:
            p.write_bytes(image_to_bytes(part, fmt))
        except (OSError, ValueError) as e:
            raise Comic69Error(f"Could not save {p.name} ({part.width}x{part.height} px as {fmt}): {e}. Try --format png.")
        paths.append(p)
    return paths


def render_chapter(ch: Chapter, lang: str | None = None, fmt: str = "png", out: Path | None = None, letter: bool = True) -> list[Path]:
    own = out is None  # only clear old pages in the chapter's own out folder, never in a folder the user gave
    out = out or ch.out_dir(lang)
    out.mkdir(parents=True, exist_ok=True)
    if own:
        for old in out.glob("page-*.*"):
            old.unlink()
    paths: list[Path] = []
    n = 0
    for i, page in enumerate(ch.pages()):
        if ch.format == "webtoon" and not (page or {}).get("panels"):
            continue  # an empty webtoon segment has nothing to show
        n += 1
        paths += _save(render_page(ch, i, lang, letter), out / f"page-{n:03d}", fmt)
    return paths
