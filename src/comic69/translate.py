"""Translation, for both kinds of comic:

1. Comics made with comic69: balloon text lives in the script, so we translate the script
   (chapters/NNN/i18n/<lang>.yaml) and render again. Art is untouched, lettering is clean.

2. Finished comics that only exist as images: find the text on each page, translate it,
   clean the original lettering away, and typeset the translation in the same spot.
   Steps (each can be done by a provider OR by your agent through a JSON job file):
       detect   -> <work>/<page>.json  regions: box, kind (bubble/free), text
       translate-> fills "translation" in those files
       typeset  -> cleaned + lettered pages in <out>/

Job files are plain JSON so any agent can read and fill them in.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .layout import flatten
from .lettering import fit_text, draw_text_block, pick_font
from .project import Chapter, check_lang, load_yaml, save_yaml
from .providers import llm_provider
from .util import Comic69Error, env, extract_json, list_images

LANG_NAMES = {
    "en": "English", "id": "Indonesian", "ms": "Malay", "ja": "Japanese", "ko": "Korean",
    "zh": "Chinese (Simplified)", "zh-TW": "Chinese (Traditional)", "th": "Thai", "vi": "Vietnamese",
    "tl": "Filipino", "es": "Spanish", "pt": "Portuguese", "fr": "French", "de": "German",
    "it": "Italian", "ru": "Russian", "ar": "Arabic", "hi": "Hindi", "tr": "Turkish",
}


def lang_name(code: str) -> str:
    return LANG_NAMES.get(code, code)


TRANSLATOR_SYSTEM = (
    "You translate comic and manga dialogue. Keep the tone, personality and register of each "
    "speaker, keep it short enough to fit a speech balloon, keep sound effects punchy, and use "
    "natural everyday wording in the target language rather than literal translation. Never "
    "add notes. Follow the glossary exactly."
)


def translate_items(items: list[dict], src: str, dst: str, provider: str | None, glossary: dict | None = None, context: str = "", batch: int = 60) -> dict[str, str]:
    """items: [{id, text, speaker?}] -> {id: translation}"""
    llm = llm_provider(provider)
    out: dict[str, str] = {}
    gl = "\n".join(f"- {k} => {v}" for k, v in (glossary or {}).items())
    for i in range(0, len(items), batch):
        chunk = items[i : i + batch]
        prompt = (
            f"Translate these comic lines from {lang_name(src)} to {lang_name(dst)}.\n"
            + (f"Story context: {context}\n" if context else "")
            + (f"Glossary (source => target):\n{gl}\n" if gl else "")
            + "Reply with ONLY a JSON object mapping each id to its translation.\n\n"
            + json.dumps([{k: it[k] for k in ("id", "speaker", "text") if it.get(k)} for it in chunk], ensure_ascii=False, indent=1)
        )
        res = extract_json(llm.complete(prompt, system=TRANSLATOR_SYSTEM))
        if isinstance(res, list):  # tolerate [{id, translation}]
            res = {str(r.get("id")): r.get("translation") or r.get("text") for r in res}
        for it in chunk:
            if str(it["id"]) in res:
                out[str(it["id"])] = str(res[str(it["id"])])
    missing = [it["id"] for it in items if str(it["id"]) not in out]
    if missing:
        raise Comic69Error(f"Translator skipped {len(missing)} line(s): {missing[:10]}")
    return out


# ---------------- 1. script translation ----------------


def script_items(ch: Chapter) -> list[dict]:
    chars = ch.project.characters()
    items = []
    for b in ch.balloons():
        if str(b.get("text", "")).strip():
            spk = b.get("speaker")
            items.append({"id": b["id"], "text": b["text"], "speaker": chars.get(spk, {}).get("name", spk) if spk else None})
    if ch.data.get("title"):
        items.append({"id": "_title", "text": ch.data["title"]})
    return items


def glossary_for(proj, lang: str) -> dict:
    g = proj.data.get("glossary", {}) or {}
    return g.get(lang, {}) if isinstance(g.get(lang), dict) else {}


def _existing(ch: Chapter, to: str) -> dict[str, str]:
    f = ch.i18n_file(to)
    data = load_yaml(f) if f.exists() else {}
    return {str(k): v for k, v in data.items() if v and str(v).strip()} if isinstance(data, dict) else {}


def translate_script(ch: Chapter, to: str, provider: str | None = None, force: bool = False) -> Path:
    """Translate the balloons into i18n/<to>.yaml. Lines already translated there (perhaps edited by
    hand) are kept; only missing ones are sent to the translator, unless force is set."""
    ch.ensure_ids()
    ch.save()
    f = ch.i18n_file(to)
    have = {} if force else _existing(ch, to)
    items = [it for it in script_items(ch) if str(it["id"]) not in have]
    res = translate_items(items, ch.language, to, provider, glossary_for(ch.project, to), ch.project.data.get("synopsis", "")) if items else {}
    save_yaml(f, {**have, **res})
    return f


def export_script_job(ch: Chapter, to: str, force: bool = False) -> Path:
    check_lang(to)
    f = ch.dir / "i18n" / f"{to}.job.json"
    if f.exists() and not force:
        try:
            old = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            old = {}
        if any(it.get("translation") for it in old.get("items") or [] if isinstance(it, dict)):
            raise Comic69Error(f"{f} already has translations in it. Import it with --import {f}, or use --force to write a new job.")
    ch.ensure_ids()
    ch.save()
    have = {} if force else _existing(ch, to)
    job = {
        "kind": "comic69.translate.script",
        "instructions": f"Fill every 'translation' with natural {lang_name(to)} for a comic balloon. Keep it short. Follow the glossary. Then run: comic69 translate script --chapter {ch.data.get('number')} --to {to} --import <this file>",
        "from": ch.language,
        "to": to,
        "glossary": glossary_for(ch.project, to),
        "items": [{**it, "translation": have.get(str(it["id"]), "")} for it in script_items(ch)],
    }
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
    return f


def import_script_job(ch: Chapter, job_file: Path) -> Path:
    job = json.loads(job_file.read_text(encoding="utf-8"))
    res = {str(it["id"]): it["translation"] for it in job["items"] if it.get("translation")}
    missing = [it["id"] for it in job["items"] if not it.get("translation")]
    if missing:
        raise Comic69Error(f"{len(missing)} item(s) have no translation yet: {missing[:10]}")
    f = ch.i18n_file(job["to"])
    save_yaml(f, res)
    return f


# ---------------- 2. image translation ----------------

DETECT_PROMPT = """You get {n} image(s): slices of comic pages, in the order attached (image 1 is the first).
For each image, find every piece of text (balloon dialogue, captions, narration, signs, sound effects) and give:
  "box": [x0, y0, x1, y1]  tight box around the letters, integers 0-1000 relative to THAT image's width (x) and height (y)
  "kind": "bubble" if inside a balloon or caption box with a plain background, else "free"
  "text": the exact text, lines joined with spaces
  "sfx": true for sound effects
List in reading order ({order}).{addon}
Reply with ONLY a JSON object from image number to its list, e.g. {{"1": [...], "2": []}}."""

def _tiles(w: int, h: int) -> list[tuple[int, int]]:
    """Vertical slices for tall webtoon strips (vision models handle ~1:2 images best)."""
    tile = int(w * 2.0)
    if h <= tile * 1.25:
        return [(0, h)]
    step = int(tile * 0.85)
    out, y = [], 0
    while y < h:
        out.append((y, min(h, y + tile)))
        if y + tile >= h:
            break
        y += step
    return out


def _iou(a, b) -> float:
    ix0, iy0, ix1, iy1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, ix1 - ix0) * max(0, iy1 - iy0)
    if not inter:
        return 0.0
    area = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    return inter / min(area(a), area(b))


TRANSLATE_ADDON = """
Also give "translation": natural {lang} as a comic letterer would write it, short enough for the same balloon. {glossary}"""

TILE_W = 1024  # vision models don't need more; smaller files upload and read faster


def _blank(crop: Image.Image) -> bool:
    """A strip with nothing on it (webtoon gutters): no need to ask the AI."""
    from PIL import ImageStat

    small = crop.convert("L").resize((64, max(1, int(64 * crop.height / max(1, crop.width)))))
    return ImageStat.Stat(small).stddev[0] < 3


def _prompt(rtl: bool, to: str | None, glossary: dict | None, n: int = 1) -> str:
    addon = ""
    if to:
        gl = ("Fixed terms: " + "; ".join(f"{k} => {v}" for k, v in glossary.items())) if glossary else ""
        addon = TRANSLATE_ADDON.format(lang=lang_name(to), glossary=gl).rstrip()
    return DETECT_PROMPT.format(n=n, order="right-to-left, top-to-bottom" if rtl else "top-to-bottom, left-to-right", addon=addon)


def _detect_batch(parts: list[tuple[Path, int, int]], provider: str | None, rtl: bool = False,
                  to: str | None = None, glossary: dict | None = None) -> list[list[dict]]:
    """Ask the AI about several page slices in ONE call; boxes come back in page pixels, per slice."""
    results: list[list[dict]] = [[] for _ in parts]
    send, files = [], []
    try:
        for k, (image, y0, y1) in enumerate(parts):
            with Image.open(image) as im:
                crop = im.convert("RGB").crop((0, y0, im.size[0], y1))
            if _blank(crop):
                continue
            if crop.width > TILE_W:
                crop = crop.resize((TILE_W, int(crop.height * TILE_W / crop.width)))
            tf = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
            tf.close()
            crop.save(tf.name, quality=85)
            send.append(k)
            files.append(Path(tf.name))
        if not send:
            return results
        raw = llm_provider(provider).complete(_prompt(rtl, to, glossary, len(send)), images=files)
    finally:
        for f in files:
            f.unlink(missing_ok=True)
    try:
        found = extract_json(raw)
    except Exception:
        raise Comic69Error(f"Could not read the AI's answer about the text on the pages: {raw[:300]}")
    if isinstance(found, list):  # a model that answered for a single image without the wrapper
        found = {"1": found} if len(send) == 1 else {}
    for j, k in enumerate(send, 1):
        image, y0, y1 = parts[k]
        with Image.open(image) as im:
            W = im.size[0]
        th = y1 - y0
        for r in found.get(str(j)) or found.get(j) or []:
            b = r.get("box") or r.get("bbox") if isinstance(r, dict) else None
            if not b or len(b) != 4:
                continue
            box = [int(b[0] / 1000 * W), int(y0 + b[1] / 1000 * th), int(b[2] / 1000 * W), int(y0 + b[3] / 1000 * th)]
            box = [min(box[0], box[2]), min(box[1], box[3]), max(box[0], box[2]), max(box[1], box[3])]
            reg = {"box": box, "kind": r.get("kind", "bubble"), "text": r.get("text", ""), "sfx": bool(r.get("sfx"))}
            if r.get("translation"):
                reg["translation"] = str(r["translation"])
            results[k].append(reg)
    return results


def _size(r: dict) -> tuple:
    b = r["box"]
    return (b[2] - b[0]) * (b[3] - b[1]), len(str(r.get("text", "")))


def _merge(parts: list[list[dict]]) -> list[dict]:
    """Join the regions of overlapping slices. The same text seen twice keeps the larger box: the other
    one was usually cut off at a slice edge."""
    regions: list[dict] = []
    for found in parts:
        for r in found:
            k = next((k for k, o in enumerate(regions) if _iou(r["box"], o["box"]) > 0.6), None)
            if k is None:
                regions.append(r)
            elif _size(r) > _size(regions[k]):
                regions[k] = r
    return regions


def detect_llm(image: Path, provider: str | None, rtl: bool = False, to: str | None = None, glossary: dict | None = None) -> list[dict]:
    with Image.open(image) as im:
        W, H = im.size
    return _merge(_detect_batch([(image, y0, y1) for (y0, y1) in _tiles(W, H)], provider, rtl, to, glossary))


def batch_size() -> int:
    try:
        return max(1, min(20, int(env("COMIC69_BATCH") or 6)))
    except ValueError:
        return 6


def workers() -> int:
    try:
        return max(1, min(16, int(env("COMIC69_WORKERS") or 4)))
    except ValueError:
        return 4


def detect_local(image: Path, provider: str | None) -> list[dict]:
    """Boxes from the comic-text-and-bubble-detector model, text read by the LLM. Optional extra."""
    from .detector_local import detect_boxes  # imported lazily: needs `pip install comic69[local]`

    boxes = detect_boxes(image)
    if not boxes:
        return []
    llm = llm_provider(provider)
    regions = []
    with Image.open(image) as im:
        im = im.convert("RGB")
        crops = []
        for i, (box, kind) in enumerate(boxes):
            c = im.crop(box)
            p = Path(tempfile.gettempdir()) / f"comic69-crop-{os.getpid()}-{i}.png"
            c.save(p)
            crops.append(p)
        try:
            raw = llm.complete(
                "Each attached image is one text region cut from a comic page, in order. "
                "Reply with ONLY a JSON array of strings: the exact text of each image (empty string if none).",
                images=crops,
            )
        finally:
            for p in crops:
                p.unlink(missing_ok=True)
    texts = extract_json(raw)
    for (box, kind), text in zip(boxes, texts):
        if str(text).strip():
            regions.append({"box": list(box), "kind": kind, "text": str(text), "sfx": False})
    return regions


def detect(images: list[Path], work: Path, detector: str, provider: str | None, rtl: bool, log=print,
           to: str | None = None, glossary: dict | None = None) -> list[Path]:
    """Find (and, with `to`, also translate) the text on every page. Page slices go to the AI several at a
    time (COMIC69_BATCH, default 6), calls run in parallel (COMIC69_WORKERS, default 4)."""
    import threading

    from .providers.base import reset_usage
    from concurrent.futures import ThreadPoolExecutor

    work.mkdir(parents=True, exist_ok=True)
    files = job_files(images, work)
    if detector == "agent":
        for img, f in zip(images, files):
            data = {"image": str(img.resolve()), "regions": [], "instructions": "Fill 'regions' with {box:[x0,y0,x1,y1] in pixels, kind:'bubble'|'free', text, translation}."}
            f.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return files
    if detector == "local":
        try:
            from .detector_local import ensure_ready

            ensure_ready(log)
        except Exception as e:
            log(f"Local detector not available ({e}). Using AI vision instead; the result is the same, only slower.")
            detector = "llm"

    # AI vision: page slices go to the AI in batches (several pictures per call); local: one task per page
    slices = []
    for i, img in enumerate(images):
        if detector != "local":
            with Image.open(img) as im:
                W, H = im.size
            slices.extend((i, img, y0, y1) for (y0, y1) in _tiles(W, H))
    B = batch_size()
    tasks = [("local", i, img) for i, img in enumerate(images)] if detector == "local" else \
        [("batch", slices[k:k + B]) for k in range(0, len(slices), B)]
    results: list[list] = [[] for _ in images]
    lock, done = threading.Lock(), [0]

    def step(task):
        if task[0] == "local":
            _, i, img = task
            try:
                found = detect_local(img, provider)
            except Exception as e:
                log(f"Local detector failed on {img.name} ({e}). Using AI vision for this page.")
                found = detect_llm(img, provider, rtl, to, glossary)
            got = [(i, 0, found)]
        else:
            group = task[1]
            answers = _detect_batch([(img, y0, y1) for (_, img, y0, y1) in group], provider, rtl, to, glossary)
            got = [(i, y0, ans) for (i, _, y0, _), ans in zip(group, answers)]
        with lock:
            for i, y0, found in got:
                results[i].append((y0, found))
            done[0] += 1
            log(f"Read {done[0]} of {len(tasks)} parts")

    reset_usage()
    n_workers = min(workers(), max(1, len(tasks)))
    log(f"Reading {len(images)} page(s): {len(tasks)} AI call(s), {n_workers} at a time")
    with ThreadPoolExecutor(n_workers) as pool:
        for _ in pool.map(step, tasks):
            pass
    for i, (img, f) in enumerate(zip(images, files)):
        regions = _merge([found for _, found in sorted(results[i], key=lambda r: r[0])])
        f.write_text(json.dumps({"image": str(img.resolve()), "regions": regions}, ensure_ascii=False, indent=2), encoding="utf-8")
    u = reset_usage()
    log(f"AI usage: {u['calls']} call(s)" + (f", {u['input']:,} tokens in, {u['output']:,} tokens out" if u["input"] else ""))
    return files


def job_files(images: list[Path], work: Path) -> list[Path]:
    """One job file per page. Pages that share a name (01.jpg, 01.png) get the extension added."""
    stems = Counter(i.stem for i in images)
    return [work / (f"{i.stem}.json" if stems[i.stem] == 1 else f"{i.stem}-{i.suffix[1:].lower()}.json") for i in images]


def translate_regions(work: Path, src: str, dst: str, provider: str | None, glossary: dict | None = None,
                      files: list[Path] | None = None) -> int:
    """Translate regions in the job files (default: every *.json in work; pass files to limit it to this run's pages)."""
    files = sorted(work.glob("*.json")) if files is None else [f for f in files if f.exists()]
    items, owners = [], []
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        for i, r in enumerate(data["regions"]):
            if r.get("text", "").strip() and not r.get("translation"):
                items.append({"id": f"{f.stem}#{i}", "text": r["text"]})
                owners.append((f, i))
    if not items:
        return 0
    res = translate_items(items, src, dst, provider, glossary)
    cache: dict[Path, dict] = {}
    for it, (f, i) in zip(items, owners):
        data = cache.setdefault(f, json.loads(f.read_text(encoding="utf-8")))
        data["regions"][i]["translation"] = res[it["id"]]
    for f, data in cache.items():
        f.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(items)


# --- cleaning + typesetting ---


def _bg_color(im: Image.Image, box) -> tuple:
    """Most common colour around the text: the balloon's paper."""
    x0, y0, x1, y1 = box
    region = im.crop((x0, y0, x1, y1)).convert("RGB").quantize(8).convert("RGB")
    colors = region.getcolors(maxcolors=256) or [(1, (255, 255, 255))]
    return max(colors)[1]


def _wipe_text(im: Image.Image, box, bg) -> None:
    """Paint the balloon colour over the old lettering inside `box`, but keep strokes that run into the
    box edge (the balloon's outline, panel borders), so a generous box does not cut the balloon.
    Boxes are padded before this, so lettering itself does not touch the edge."""
    x0, y0, x1, y1 = box
    crop = im.crop(box).convert("RGB")
    w, h = crop.size
    if w < 3 or h < 3:
        return
    ink = ImageChops.difference(crop, Image.new("RGB", crop.size, bg)).convert("L").point(lambda v: 255 if v > 40 else 0)
    work = ink.copy()
    px = work.load()
    edge = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)] + [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)]
    for x, y in edge:
        if px[x, y] != 255:
            continue
        ImageDraw.floodfill(work, (x, y), 0)  # touches the edge: part of the outline or the art, keep it
    keep = ImageChops.subtract(ink, work.point(lambda v: 255 if v else 0))  # the outline pixels we keep
    wipe = work.point(lambda v: 255 if v else 0).filter(ImageFilter.MaxFilter(5))
    wipe = ImageChops.subtract(wipe, keep.filter(ImageFilter.MaxFilter(3)))
    im.paste(Image.new("RGB", (w, h), bg), (x0, y0), wipe)


def _close(a, b, tol=40) -> bool:
    return sum(abs(x - y) for x, y in zip(a, b)) <= tol


def _grow(im: Image.Image, box, bg, limit: float = 0.6):
    """Expand the text box over the balloon's plain interior, to get room for the translation."""
    W, H = im.size
    x0, y0, x1, y1 = box
    mx, my = int((x1 - x0) * limit) + 6, int((y1 - y0) * limit) + 6
    px = im.load()

    def plain(coords):
        coords = list(coords)
        if not coords:
            return False
        ok = sum(1 for (x, y) in coords if _close(px[x, y][:3], bg))
        return ok / len(coords) > 0.97

    for _ in range(max(mx, my)):
        moved = False
        if x0 > 0 and box[0] - x0 < mx and plain((x0 - 1, y) for y in range(y0, y1, 2)):
            x0 -= 1; moved = True
        if x1 < W - 1 and x1 - box[2] < mx and plain((x1 + 1, y) for y in range(y0, y1, 2)):
            x1 += 1; moved = True
        if y0 > 0 and box[1] - y0 < my and plain((x, y0 - 1) for x in range(x0, x1, 2)):
            y0 -= 1; moved = True
        if y1 < H - 1 and y1 - box[3] < my and plain((x, y1 + 1) for x in range(x0, x1, 2)):
            y1 += 1; moved = True
        if not moved:
            break
    return x0, y0, x1, y1


def _inpaint_cmd(im: Image.Image, mask: Image.Image) -> Image.Image | None:
    """Optional: COMIC69_INPAINT_CMD='lama-cli --image {image} --mask {mask} --out {out}'."""
    tmpl = env("COMIC69_INPAINT_CMD")
    if not tmpl:
        return None
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        im.save(t / "image.png")
        mask.save(t / "mask.png")
        vals = {"image": str(t / "image.png"), "mask": str(t / "mask.png"), "out": str(t / "out.png")}
        res = subprocess.run([tok.format(**vals) for tok in shlex.split(tmpl)], capture_output=True, text=True)
        if res.returncode != 0 or not (t / "out.png").exists():
            raise Comic69Error(f"Inpaint command failed: {res.stderr[-500:]}")
        out = Image.open(t / "out.png").convert("RGB")
        out.load()
        return out


def typeset_page(image: Path, regions: list[dict], out: Path, font: str | None, lang: str, uppercase: bool = False) -> Path:
    with Image.open(image) as src:
        im = flatten(src)
    W, H = im.size
    free_mask = Image.new("L", im.size, 0)
    plans = []
    for r in regions:
        text = r.get("translation")
        if not text:
            continue
        x0, y0, x1, y1 = (int(v) for v in r["box"])
        pad = max(3, int(min(x1 - x0, y1 - y0) * 0.08))
        box = (max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad))
        if r.get("kind", "bubble") == "bubble":
            bg = _bg_color(im, box)
            _wipe_text(im, box, bg)  # wipe the original lettering, keep the balloon's outline
            area = _grow(im, box, bg)
            plans.append((area, text, bg, False))
        else:
            ImageDraw.Draw(free_mask).rectangle(box, fill=255)
            plans.append((box, text, None, True))
    if any(p[3] for p in plans):
        cleaned = _inpaint_cmd(im, free_mask)
        if cleaned is None:  # no inpainter: soften the old text under a blurred patch
            blurred = im.filter(ImageFilter.GaussianBlur(12))
            im.paste(blurred, (0, 0), free_mask.filter(ImageFilter.GaussianBlur(3)))
        else:
            im = cleaned
    draw = ImageDraw.Draw(im)
    for (x0, y0, x1, y1), text, bg, free in plans:
        if uppercase:
            text = text.upper()
        bw, bh = (x1 - x0) * 0.9, (y1 - y0) * 0.9
        max_size = max(12, min(int((y1 - y0) * 0.45), int(W / 22)))
        fnt, lines = fit_text(text, pick_font(font, text, lang), bw, bh, max_size, lang, 1.1)
        ink = (20, 20, 20)
        if bg is not None and sum(bg) < 300:
            ink = (245, 245, 245)  # light text on dark boxes
        draw_text_block(draw, lines, fnt, (x0 + x1) / 2, (y0 + y1) / 2, ink, 1.1,
                        stroke=max(2, fnt.size // 9) if free else 0, stroke_fill="white" if free else None)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    return out


def typeset(work: Path, out: Path, font: str | None, lang: str, uppercase: bool = False, log=print,
            files: list[Path] | None = None) -> list[Path]:
    """Clean and letter every page in the job files (default: every *.json in work)."""
    done = []
    files = sorted(work.glob("*.json")) if files is None else [f for f in files if f.exists()]
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        img = Path(data["image"])
        dest = out / f"{f.stem}.png"
        log(f"[typeset] {img.name} -> {dest}")
        done.append(typeset_page(img, data["regions"], dest, font, lang, uppercase))
    return done


def images_in(path: Path) -> list[Path]:
    if path.is_dir():
        return list_images(path)
    if path.exists():
        return [path]
    raise Comic69Error(f"Not found: {path}")
