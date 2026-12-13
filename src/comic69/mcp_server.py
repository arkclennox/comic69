"""comic69 as an MCP server, so AI agents (Claude Code, Codex, Gemini CLI, OpenCode, Claude Desktop,
Cursor...) can make, translate and publish comics from their own chat window.

    comic69 mcp                          # stdio, over the comics in ~/comic69 (or $COMIC69_HOME)
    comic69 mcp --dir ~/komik
    comic69 mcp --http --port 6970       # Streamable HTTP at /mcp (for a server; needs COMIC69_MCP_TOKEN
                                         # unless it only listens on 127.0.0.1)

The agent is the AI. comic69 never calls an AI or needs an API key here: the agent looks at the
pages with its own eyes (read_page), reads and translates the text itself, and hands the result
back (letter_page). comic69 does the rest: getting pages from links, finding balloons with a small
local detector, wiping the old text, lettering, laying out, exporting and publishing.

It works on the same folder as the comic69 web app, so the person and their agent can take turns.
Plain JSON-RPC, no extra packages. Speaks MCP revisions 2024-11-05 to 2025-11-25.
"""
from __future__ import annotations

import base64
import io
import json
import os
import sys
import threading
import time
import traceback
from pathlib import Path

from . import __version__
from .util import Comic69Error, list_images

PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
PART_H = 1400      # tall webtoon pages are shown in parts about this tall
OVERLAP = 120      # parts overlap so no balloon is only half visible
MAX_W = 1000       # wider pages are shown scaled down
MAX_BODY = 50 * 1024 * 1024   # one HTTP request (base64 uploads included)
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
LINK_HOURS = 24    # export download links stop working after this long (COMIC69_LINK_HOURS)

INSTRUCTIONS = """comic69 makes, translates and publishes comics. YOU are the AI: comic69 never calls another AI and
needs no API key. You read, translate and write; comic69 handles images, lettering, files and publishing.
Comics live in the person's comics folder (list_comics); the comic69 web app shows the same comics.

Translate a finished comic (from a link or image files):
 1. create_comic(title, language=original language) -> add_pages(comic, chapter, links=[...] or files=[...]).
    Links run as a job: job_status(job) until done.
 2. For every page and every part: read_page(comic, chapter, page, part). It shows the image with numbered boxes
    around speech balloons and text (found by a local detector), and a pixel ruler.
 3. letter_page(comic, chapter, page, lang, part, regions=[{box: 3, translation: "..."}, ...]): refer to a numbered box,
    or give box: [x0, y0, x1, y1] in pixels of the image you saw. kind: bubble (text on a plain balloon, default)
    or free (text over artwork). Leave out text you don't want changed (sound effects you keep, signs...).
    It returns the lettered part so you can check it; fix by calling it again for that part.
 4. Pages with no text need nothing. export(as=cbz|pdf|zip) or publish when done.
 Keep names consistent: put character/place names in the comic's glossary (update_comic).

Make a new comic: create_comic -> set_script (you write pages, panels, balloons) -> show the person the script ->
 panel_prompts, then make each picture with your own image tool or use the person's drawings: set_panel_image ->
 render -> read_page to check. Other languages: set_translation (balloon id -> text), then render(lang).

Publishing (publish, mangaters_update_comic) is visible to readers: run publish(dry_run=true), show the person what
would be sent and get their OK. Only then call it again with confirmed=true; comic69 refuses without it.
Only translate or republish other people's comics with their permission."""


def _s(desc: str, **kw) -> dict:
    return {"type": "string", "description": desc, **kw}


def _obj(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, **({"required": required} if required else {})}


COMIC = _s("Comic folder name (its slug), from list_comics or create_comic.")
CHAPTER = {"type": "number", "description": "Chapter number, e.g. 1 or 10.5."}
PAGE = {"type": "integer", "description": "Page number, from 1."}
PART = {"type": "integer", "description": "Part of a tall page, from 1 (read_page says how many parts a page has)."}
LANG = _s("Language code, e.g. id, en, ja, ko, zh.")
CONFIRMED = {"type": "boolean", "description": "true only after the person has seen what will change and said yes in the chat. "
                                               "Without it comic69 refuses and you must ask them first."}
RO = {"readOnlyHint": True}

TOOLS: list[dict] = [
    {"name": "list_comics", "description": "List the comics in the person's comics folder.", "inputSchema": _obj({}), "annotations": RO},
    {"name": "get_comic", "description": "One comic: title, language, glossary, characters, settings, and every chapter with its progress.",
     "inputSchema": _obj({"comic": COMIC}, ["comic"]), "annotations": RO},
    {"name": "create_comic", "description": "Create a new comic. Returns its slug, which the other tools take as `comic`.",
     "inputSchema": _obj({
         "title": _s("Title of the comic."),
         "language": _s("Language its text is written in (default en). For a comic you will translate: the language of the original pages."),
         "format": _s("webtoon (one long vertical strip per chapter, default) or page (printed-style pages).", enum=["webtoon", "page"]),
         "type": _s("Manhwa, Manga or Manhua.", enum=["Manhwa", "Manga", "Manhua"]),
         "synopsis": _s("Short summary (optional).")}, ["title"])},
    {"name": "update_comic", "description": "Change a comic's settings (keys of comic.yaml): title, synopsis, type, status, genres, author, artist, style (art style for picture prompts), characters ({id: {name, description}}), glossary ({lang: {term: translation}}), translations ({lang: {title, synopsis}}), fonts, uppercase.",
     "inputSchema": _obj({"comic": COMIC, "fields": {"type": "object", "description": "Keys to set."}}, ["comic", "fields"])},
    {"name": "add_pages", "description": "Add finished comic pages to a chapter (created if missing). Files on this computer (images, folders of images, .zip/.cbz) and/or links: image URLs, a ZIP/CBZ, a Google Drive or Dropbox file, or a web page showing the comic (its images are found and downloaded). Links run as a background job.",
     "inputSchema": _obj({
         "comic": COMIC, "chapter": CHAPTER,
         "files": {"type": "array", "items": {"type": "string"}, "description": "Absolute paths, in reading order."},
         "links": {"type": "array", "items": {"type": "string"}, "description": "http(s) links."},
         "uploads": {"type": "array", "description": "The images themselves, for pages you have but comic69 cannot reach (when comic69 runs on a server).",
                     "items": {"type": "object", "properties": {"name": _s("File name with extension, e.g. 001.jpg or chapter.zip."),
                                                                "data": _s("The file as base64.")}, "required": ["name", "data"]}},
         "title": _s("Chapter title (optional)."), "language": _s("Language of the text in these pages, if not the comic's."),
         "replace": {"type": "boolean", "description": "Remove the chapter's pages first (default false: append)."}}, ["comic", "chapter"])},
    {"name": "get_chapter", "description": "One chapter: its pages (with how many parts each has), or for a comic written in comic69 its full script with balloon ids; translations and finished files.",
     "inputSchema": _obj({"comic": COMIC, "chapter": CHAPTER}, ["comic", "chapter"]), "annotations": RO},
    {"name": "read_page", "description": "Look at one page (or one part of a tall webtoon page) to read its text. Shows numbered boxes around speech balloons and text found by the local detector, and a pixel ruler, so you can point at text in letter_page. With lang it shows that translated edition instead, to check your work.",
     "inputSchema": _obj({"comic": COMIC, "chapter": CHAPTER, "page": PAGE, "part": PART,
                          "lang": _s("Show this translated edition instead of the original (optional)."),
                          "boxes": {"type": "boolean", "description": "Find and number the text boxes (default true on the original)."}},
                         ["comic", "chapter", "page"]), "annotations": RO},
    {"name": "letter_page", "description": "Write your translation into one part of a page: wipes the original text in each region and letters your text in its place. The regions you send replace the ones you sent before for this part. Returns the lettered part to check. Pages you never letter stay as they are in the translated edition.",
     "inputSchema": _obj({
         "comic": COMIC, "chapter": CHAPTER, "page": PAGE, "part": PART, "lang": LANG,
         "regions": {"type": "array", "description": "One per piece of text to replace.", "items": _obj({
             "box": {"description": "A box number from read_page, or [x0, y0, x1, y1] in pixels of the image read_page showed for this part: around the text with a small margin, or around the whole balloon.",
                     "oneOf": [{"type": "integer"}, {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4}]},
             "translation": _s("Your text for this region."),
             "text": _s("The original text (optional, kept for reference)."),
             "kind": _s("bubble: text on a plain balloon or caption box (default). free: text over artwork (blurred away, lettered with an outline).", enum=["bubble", "free"])},
             ["box", "translation"])},
         "uppercase": {"type": "boolean", "description": "Letter in capitals (common in comics)."}},
         ["comic", "chapter", "page", "lang", "regions"])},
    {"name": "set_script", "description": "Write a chapter script (creates the chapter if missing). `script`: {title, pages: [{layout: [1, 2] (panels per row), panels: [{description, shot, characters: [ids], balloons: [{type: speech|thought|shout|whisper|caption|narration|sfx, speaker, text}]}]}]}. Panel and balloon ids are added automatically; existing panel pictures are kept when ids match. Full format: get_script_format.",
     "inputSchema": _obj({"comic": COMIC, "chapter": CHAPTER, "script": {"type": "object", "description": "The chapter object described above."}}, ["comic", "chapter", "script"])},
    {"name": "get_script_format", "description": "Full reference of comic.yaml and chapter.yaml.", "inputSchema": _obj({}), "annotations": RO},
    {"name": "set_translation", "description": "Translate a comic written in comic69: give each balloon's text in another language, by balloon id (get_chapter lists them). Then render(lang).",
     "inputSchema": _obj({"comic": COMIC, "chapter": CHAPTER, "lang": LANG,
                          "texts": {"type": "object", "description": "{balloon id: translated text}."},
                          "title": _s("Translated chapter title (optional).")}, ["comic", "chapter", "lang", "texts"])},
    {"name": "panel_prompts", "description": "Picture prompts for panels that still need art, with size, reference images and a save_to path. Make each picture with your own image tool (or use the person's drawing) and call set_panel_image.",
     "inputSchema": _obj({"comic": COMIC, "chapter": CHAPTER, "force": {"type": "boolean", "description": "Include panels that already have a picture."}}, ["comic", "chapter"]),
     "annotations": RO},
    {"name": "set_panel_image", "description": "Use a picture for one panel: a file on this computer or an http(s) image URL.",
     "inputSchema": _obj({"comic": COMIC, "chapter": CHAPTER, "panel": _s("Panel id, e.g. p1-2."), "source": _s("Absolute file path or image URL.")},
                         ["comic", "chapter", "panel", "source"])},
    {"name": "render", "description": "Lay out a comic written in comic69 and letter its balloons (original language or a translation). Background job.",
     "inputSchema": _obj({"comic": COMIC, "chapter": CHAPTER, "lang": LANG}, ["comic", "chapter"])},
    {"name": "export", "description": "Save a chapter as one file to open or share: cbz (comic reader apps), pdf, or zip of images. Returns the file path.",
     "inputSchema": _obj({"comic": COMIC, "chapter": CHAPTER, "lang": LANG, "as": _s("cbz, pdf or zip (default cbz).", enum=["cbz", "pdf", "zip"])}, ["comic", "chapter"])},
    {"name": "publish", "description": "Publish a chapter to the person's Mangaters site (or folder/cbz). VISIBLE TO READERS: run with dry_run=true first, show the person, and only after they say yes call it with confirmed=true (refused otherwise). Background job.",
     "inputSchema": _obj({
         "comic": COMIC, "chapter": CHAPTER, "lang": _s("Which language edition (default the original)."),
         "target": _s("mangaters (default), folder or cbz."), "dry_run": {"type": "boolean", "description": "Only show what would be sent."},
         "replace": {"type": "boolean", "description": "Replace the chapter if it is already there."},
         "draft": {"type": "boolean", "description": "Upload but keep hidden."}, "cover": {"type": "boolean", "description": "Upload the cover too."},
         "update_meta": {"type": "boolean", "description": "Also update title, synopsis and genres there."},
         "confirmed": CONFIRMED}, ["comic", "chapter"])},
    {"name": "job_status", "description": "Progress of a background job. Waits up to `wait` seconds (default 25) for it to finish; call again while status is running.",
     "inputSchema": _obj({"job": _s("Job id."), "wait": {"type": "number", "description": "Seconds to wait, 0-50."}}, ["job"]), "annotations": RO},
    {"name": "mangaters_comics", "description": "Comics on the person's Mangaters site (hidden ones too), or one comic with its chapters when `id` is given.",
     "inputSchema": _obj({"id": _s("Comic id (slug) on Mangaters (optional)."), "q": _s("Search text (optional).")}), "annotations": RO},
    {"name": "mangaters_update_comic", "description": "Change a comic's details on Mangaters: title, alt, type (Manhwa|Manga|Manhua), status (Ongoing|Completed), author, artist, rating (0-10), genres, synopsis, published (false hides it). Visible to readers: show the person the change, and only after they say yes call it with confirmed=true (refused otherwise).",
     "inputSchema": _obj({"id": _s("Comic id (slug) on Mangaters."), "fields": {"type": "object"}, "confirmed": CONFIRMED}, ["id", "fields", "confirmed"])},
]
TOOL_NAMES = {t["name"] for t in TOOLS}


# ---------------- page parts and drawing ----------------

def page_parts(w: int, h: int) -> tuple[float, list[tuple[int, int]]]:
    """Scale used to show the page, and the (top, bottom) of each part in page pixels."""
    scale = min(1.0, MAX_W / w)
    step_h = int(PART_H / scale)
    ov = int(OVERLAP / scale)
    if h <= step_h + ov:
        return scale, [(0, h)]
    parts, y = [], 0
    while True:
        y1 = min(h, y + step_h)
        if h - y1 < ov * 2:  # don't leave a sliver
            y1 = h
        parts.append((y, y1))
        if y1 >= h:
            return scale, parts
        y = y1 - ov


def _font(size: int):
    from PIL import ImageFont

    try:
        return ImageFont.load_default(size)
    except TypeError:  # old Pillow
        return ImageFont.load_default()


def _ruler(im):
    """Faint lines every 100 px with labels, to help point at things."""
    from PIL import Image, ImageDraw

    over = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    f = _font(13)
    for x in range(100, im.width, 100):
        d.line([(x, 0), (x, im.height)], fill=(0, 140, 255, 60), width=1)
        d.text((x + 2, 2), str(x), fill=(0, 110, 230, 220), font=f)
    for y in range(100, im.height, 100):
        d.line([(0, y), (im.width, y)], fill=(0, 140, 255, 60), width=1)
        d.text((2, y + 2), str(y), fill=(0, 110, 230, 220), font=f)
    return Image.alpha_composite(im.convert("RGBA"), over)


def _boxes_overlay(im, boxes: list):
    from PIL import ImageDraw

    d = ImageDraw.Draw(im)
    f = _font(20)
    for n, (x0, y0, x1, y1), kind in boxes:
        col = (230, 30, 60, 255) if kind == "bubble" else (210, 120, 0, 255)
        d.rectangle([x0, y0, x1, y1], outline=col, width=3)
        lab = str(n)
        top = max(0, y0 - 24)
        d.rectangle([x0, top, x0 + 12 * len(lab) + 10, top + 24], fill=col)
        d.text((x0 + 5, top + 1), lab, fill=(255, 255, 255, 255), font=f)
    return im


def _jpeg(im, quality: int = 85) -> str:
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode()


def _iou(a, b) -> float:
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    if not inter:
        return 0.0
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


# ---------------- the server ----------------

class Server:
    def __init__(self, directory: str | None = None, remote: bool = False):
        from .web.server import Workspace

        self.ws = Workspace(Path(directory or os.environ.get("COMIC69_HOME") or Path.home() / "comic69"))
        self.remote = remote  # reached over HTTP from another machine: no local file paths
        self.lock = threading.Lock()
        self.store = None  # CloudStore when the comics folder lives in cloud storage
        self.here = threading.local()  # per request: public address of this server, for download links

    # -- helpers --
    def project(self, a):
        return self.ws.project(str(a.get("comic") or ""))

    def chapter(self, a, create: bool = False, kind: str | None = None):
        p = self.project(a)
        num = float(a.get("chapter") or 1)
        try:
            return p.chapter(num)
        except Comic69Error:
            if not create:
                raise
            ch = p.new_chapter(num, a.get("title") or "", 0 if kind == "images" else 1)
            if kind == "images":
                ch.data["kind"] = "images"
                ch.data["pages"] = []
                ch.save()
            return ch

    def _started(self, j) -> dict:
        return {"job": j.id, "status": "running", "next": f"call job_status with job={j.id}"}

    def originals(self, ch) -> list[Path]:
        from .web.server import panel_file

        return [p for *_, pn in ch.panels() if (p := panel_file(ch, pn)) and p.exists()]

    def page_file(self, ch, page: int, lang: str | None) -> Path:
        from .project import check_lang

        lang = check_lang(lang) if lang else None
        if ch.data.get("kind") == "images":
            pages = self.originals(ch)
            if lang and lang != ch.language:
                out = ch.out_dir(lang)
                tr = {f.stem: f for f in list_images(out)} if out.exists() else {}
                pages = [tr.get(p.stem, p) for p in pages]
        else:
            from .cli import _rendered_pages

            pages = _rendered_pages(ch, lang or ch.language, "png", render=False)
        if not pages:
            raise Comic69Error("This chapter has no pages yet")
        if not 1 <= page <= len(pages):
            raise Comic69Error(f"Page {page} does not exist: the chapter has {len(pages)} page(s)")
        return pages[page - 1]

    def detected(self, ch, img: Path) -> list | None:
        """Text boxes on an original page, found once by the local detector and kept beside the chapter."""
        cache = ch.dir / "work" / "_boxes" / f"{img.stem}.json"
        if cache.exists() and cache.stat().st_mtime >= img.stat().st_mtime:
            return [(b, k) for b, k in json.loads(cache.read_text(encoding="utf-8"))]
        if os.environ.get("COMIC69_NO_DETECTOR"):
            return None
        try:
            from .detector_local import detect_boxes, ensure_ready

            ensure_ready(lambda m: print(m, file=sys.stderr))
            found = [(list(b), k) for b, k in detect_boxes(img)]
        except Exception as e:
            print(f"comic69: local detector not available ({e})", file=sys.stderr)
            return None
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(found), encoding="utf-8")
        return found

    # -- dispatch --
    def call(self, name: str, a: dict):
        if self.store:
            self.store.ready.wait(300)  # comics are still coming down from cloud storage
        self.ws.load_env()  # pick up settings the person saved in the app since we started
        a = a or {}
        if self.store and a.get("comic"):
            self.store.ensure(str(a["comic"]))
        return getattr(self, "t_" + name)(a)

    def download_link(self, path: Path) -> str | None:
        """A link the agent can open to get a file, when comic69 runs in the cloud."""
        base = getattr(self.here, "public", "")
        token = os.environ.get("COMIC69_MCP_TOKEN", "")
        if not (self.store and base and token):
            return None
        import hashlib
        import hmac
        from urllib.parse import quote

        self.store.flush()
        key = Path(path).resolve().relative_to(self.ws.root.resolve()).as_posix()
        try:
            hours = float(os.environ.get("COMIC69_LINK_HOURS") or LINK_HOURS)
        except ValueError:
            hours = LINK_HOURS
        exp = int(time.time() + max(0.1, hours) * 3600)
        # the Worker checks the same HMAC over "<key>\n<exp>" and refuses the link after exp
        sig = hmac.new(token.encode(), f"{key}\n{exp}".encode(), hashlib.sha256).hexdigest()[:32]
        return f"{base.rstrip('/')}/file/{quote(key)}?exp={exp}&sig={sig}"

    # -- comics --
    def t_list_comics(self, a):
        return {"folder": str(self.ws.root), "comics": self.ws.projects()}

    def t_get_comic(self, a):
        from .project import Chapter

        p = self.project(a)
        chapters = []
        for d in p.chapter_dirs():
            ch = Chapter(p, d)
            panels = list(ch.panels())
            out_langs = {x.name for x in (d / "out").iterdir() if x.is_dir()} if (d / "out").exists() else set()
            chapters.append({
                "number": ch.data.get("number"), "title": ch.data.get("title", ""),
                "kind": "finished pages" if ch.data.get("kind") == "images" else "script",
                "pages": len(ch.pages()), "panels": len(panels),
                "panels_with_image": len(self.originals(ch)),
                "languages": sorted(out_langs | {ch.language}),
            })
        return {"slug": p.root.name, "folder": str(p.root), "comic": p.data, "chapters": chapters}

    def t_create_comic(self, a):
        slug = self.ws.create(a)
        return {"comic": slug, "folder": str(self.ws.root / slug)}

    def t_update_comic(self, a):
        p = self.project(a)
        fields = dict(a.get("fields") or {})
        if not fields.get("id"):
            fields.pop("id", None)
        for k in ("glossary", "characters", "translations"):  # merge, so one call does not drop the rest
            if isinstance(fields.get(k), dict) and isinstance(p.data.get(k), dict):
                merged = dict(p.data[k])
                for kk, v in fields[k].items():
                    merged[kk] = {**merged[kk], **v} if isinstance(v, dict) and isinstance(merged.get(kk), dict) else v
                fields[k] = merged
        p.data.update(fields)
        p.save()
        return {"comic": p.root.name, "saved": sorted(fields)}

    # -- finished pages --
    def t_add_pages(self, a):
        from .project import check_lang
        from .util import IMAGE_EXTS
        from .web.server import add_pages, chapter_lock, reload_chapter, run_job, unzip_images

        if self.remote and a.get("files"):
            raise Comic69Error("This comic69 runs on a server: give links, or the images themselves in `uploads`, instead of file paths")
        if a.get("language"):
            check_lang(str(a["language"]))
        ch = self.chapter(a, create=True, kind="images")
        files: list[tuple[str, bytes]] = []
        for f in a.get("files") or []:
            p = Path(f).expanduser()
            if p.is_dir():
                files += [(x.name, x.read_bytes()) for x in list_images(p)]
            elif p.suffix.lower() in (".zip", ".cbz") and p.is_file():
                files += unzip_images(p.read_bytes())
            elif p.suffix.lower() in IMAGE_EXTS and p.is_file():
                files.append((p.name, p.read_bytes()))
            else:
                raise Comic69Error(f"Not an image, folder or zip: {p}")
        for u in a.get("uploads") or []:
            import base64

            name = str(u.get("name") or f"page{len(files) + 1:03d}.png")
            try:
                data = base64.b64decode(str(u.get("data") or "").split(",")[-1], validate=False)
            except ValueError:
                raise Comic69Error(f"uploads: {name} is not base64") from None
            if Path(name).suffix.lower() in (".zip", ".cbz"):
                files += unzip_images(data)
            elif Path(name).suffix.lower() in IMAGE_EXTS:
                files.append((Path(name).name, data))
            else:
                raise Comic69Error(f"uploads: {name} is not an image or zip")
        with chapter_lock(ch):  # start from what is on disk now: a links job may have just added pages
            ch = reload_chapter(ch)
            ch.data["kind"] = "images"
            for k in ("language", "title"):
                if a.get(k):
                    ch.data[k] = a[k]
            if files or a.get("replace"):
                add_pages(ch, files, replace=bool(a.get("replace")))
            else:
                ch.save()
        out = {"comic": ch.project.root.name, "chapter": ch.data.get("number"), "added": len(files), "pages": len(ch.pages())}
        links = [str(x).strip() for x in (a.get("links") or []) if str(x).strip()]
        if links:
            from .fetch import fetch_pages

            slug, num = ch.project.root.name, float(ch.data["number"])

            def fn(log):
                got = fetch_pages("\n".join(links), log, public_only=self.remote)
                fresh = self.ws.project(slug).chapter(num)
                add_pages(fresh, got, origin="url")
                return {"added": len(got), "pages": len(fresh.pages()), "next": "read_page each page, then letter_page"}
            out.update(self._started(run_job(f"Pages from link · ch {num:g}", fn)))
        elif files:
            out["next"] = "read_page each page, then letter_page"
        return out

    def t_get_chapter(self, a):
        from PIL import Image

        ch = self.chapter(a)
        if ch.ensure_ids():
            ch.save()
        out = {"comic": ch.project.root.name, "number": ch.data.get("number"), "title": ch.data.get("title", ""),
               "language": ch.language, "folder": str(ch.dir)}
        langs = sorted(x.name for x in (ch.dir / "out").iterdir() if x.is_dir()) if (ch.dir / "out").exists() else []
        if ch.data.get("kind") == "images":
            pages = []
            for i, p in enumerate(self.originals(ch), 1):
                with Image.open(p) as im:
                    w, h = im.size
                pages.append({"page": i, "file": str(p), "size": [w, h], "parts": len(page_parts(w, h)[1])})
            out.update({"kind": "finished pages", "pages": pages, "translated_languages": langs,
                        "next": "read_page(page, part) for each page and part, then letter_page"})
        else:
            out.update({"kind": "script", "script": ch.data,
                        "translations": sorted(f.stem for f in (ch.dir / "i18n").glob("*.yaml")) if (ch.dir / "i18n").exists() else [],
                        "rendered": {lg: [str(f) for f in list_images(ch.dir / "out" / lg)] for lg in langs}})
        return out

    def t_read_page(self, a):
        from PIL import Image

        ch = self.chapter(a)
        n = int(a.get("page") or 1)
        lang = str(a.get("lang") or "").strip() or None
        if lang == ch.language:
            lang = None
        img = self.page_file(ch, n, lang)
        im = Image.open(img).convert("RGB")
        W, H = im.size
        scale, parts = page_parts(W, H)
        k = int(a.get("part") or 1)
        if not 1 <= k <= len(parts):
            raise Comic69Error(f"Part {k} does not exist: page {n} has {len(parts)} part(s)")
        y0, y1 = parts[k - 1]
        crop = im.crop((0, y0, W, y1))
        if scale < 1:
            crop = crop.resize((round(W * scale), round((y1 - y0) * scale)))
        lines = [f"Page {n}, part {k} of {len(parts)}{' (' + lang + ' edition)' if lang else ''}. Image size {crop.width}x{crop.height}."]
        numbered: list = []
        original = ch.data.get("kind") == "images" and not lang
        if original and a.get("boxes", True):
            found = self.detected(ch, img)
            if found is None:
                lines.append("No box detector here: give boxes as [x0, y0, x1, y1] in this image's pixels (use the ruler).")
            else:
                for i, (b, kind) in enumerate(found, 1):
                    if b[3] <= y0 or b[1] >= y1:
                        continue
                    sb = [round(b[0] * scale), round((max(b[1], y0) - y0) * scale), round(b[2] * scale), round((min(b[3], y1) - y0) * scale)]
                    numbered.append((i, sb, kind))
                lines.append(f"{len(numbered)} numbered box(es) here (red: balloon, orange: text over art). Refer to them by number in "
                             "letter_page, or give [x0, y0, x1, y1] for text without a box." if numbered else
                             "No text boxes found in this part. If there is text, give its [x0, y0, x1, y1] in this image's pixels.")
        shown = _ruler(crop) if original else crop.convert("RGBA")
        if numbered:
            shown = _boxes_overlay(shown, numbered)
        if k < len(parts):
            lines.append(f"Next: part {k + 1}.")
        return [{"type": "text", "text": " ".join(lines)}, {"type": "image", "data": _jpeg(shown), "mimeType": "image/jpeg"}]

    def t_letter_page(self, a):
        from PIL import Image

        from .lettering import resolve_font
        from .project import check_lang
        from .translate import typeset_page

        ch = self.chapter(a)
        if ch.data.get("kind") != "images":
            raise Comic69Error("letter_page is for finished pages. For a comic written in comic69 use set_translation and render.")
        lang = str(a.get("lang") or "").strip()
        if not lang or lang == ch.language:
            raise Comic69Error("Give `lang`: the language of your translation (not the original's)")
        lang = check_lang(lang)
        n, k = int(a.get("page") or 1), int(a.get("part") or 1)
        originals = self.originals(ch)
        img = self.page_file(ch, n, None)
        with Image.open(img) as im:
            W, H = im.size
        scale, parts = page_parts(W, H)
        if not 1 <= k <= len(parts):
            raise Comic69Error(f"Part {k} does not exist: page {n} has {len(parts)} part(s)")
        y0, y1 = parts[k - 1]
        found = None
        regions = []
        for r in a.get("regions") or []:
            text = str(r.get("translation") or "").strip()
            box = r.get("box")
            if isinstance(box, (int, float)) or (isinstance(box, str) and box.strip().isdigit()):
                found = found if found is not None else (self.detected(ch, img) or [])
                i = int(box)
                if not 1 <= i <= len(found):
                    raise Comic69Error(f"There is no box {i} on page {n}. read_page shows the numbers.")
                b, kind = found[i - 1]
                full = list(b)
                kind = r.get("kind") or kind
            elif isinstance(box, list) and len(box) == 4:
                x0, by0, x1, by1 = (float(v) for v in box)
                x0, x1 = sorted((x0, x1))
                by0, by1 = sorted((by0, by1))
                full = [round(x0 / scale), round(by0 / scale) + y0, round(x1 / scale), round(by1 / scale) + y0]
                full = [max(0, min(W, full[0])), max(0, min(H, full[1])), max(0, min(W, full[2])), max(0, min(H, full[3]))]
                kind = r.get("kind") or "bubble"
            else:
                raise Comic69Error("Each region needs `box`: a box number from read_page or [x0, y0, x1, y1]")
            if full[2] - full[0] < 4 or full[3] - full[1] < 4:
                raise Comic69Error(f"Box {box} is too small")
            if text:
                regions.append({"box": full, "kind": kind if kind in ("bubble", "free") else "bubble",
                                "text": r.get("text", ""), "translation": text, "part": k})

        with self.lock:
            work = ch.work_dir(lang)
            work.mkdir(parents=True, exist_ok=True)
            jf = work / f"{img.stem}.json"
            data = json.loads(jf.read_text(encoding="utf-8")) if jf.exists() else {"regions": []}
            keep = [r for r in data.get("regions", []) if r.get("part", 0) != k]
            # a balloon in the overlap of two parts: the newest wins
            keep = [r for r in keep if not any(_iou(r["box"], nr["box"]) > 0.4 for nr in regions)]
            data["regions"] = keep + regions
            data["image"] = str(img.resolve())
            jf.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            out = ch.out_dir(lang)
            out.mkdir(parents=True, exist_ok=True)
            for p in originals:  # the translated edition has every page, lettered or not
                if not any(out.glob(f"{p.stem}.*")):
                    with Image.open(p) as src:
                        src.convert("RGB").save(out / f"{p.stem}.png")
            for old in out.glob(f"{img.stem}.*"):
                old.unlink()
            proj = ch.project
            font = resolve_font((proj.data.get("fonts", {}) or {}).get(lang), proj.root)
            upper = bool(a.get("uppercase", proj.data.get("uppercase", False)))
            dest = typeset_page(img, data["regions"], out / f"{img.stem}.png", font, lang, upper)

        with Image.open(dest) as im:
            crop = im.convert("RGB").crop((0, y0, W, y1))
        if scale < 1:
            crop = crop.resize((round(W * scale), round((y1 - y0) * scale)))
        msg = (f"Lettered {len(regions)} region(s) on page {n}, part {k} of {len(parts)} ({lang}). Check it below; to fix, "
               "call letter_page again for this part with all its regions.")
        if k < len(parts):
            msg += f" Next: read_page page {n} part {k + 1}."
        elif n < len(originals):
            msg += f" Next: read_page page {n + 1}."
        else:
            msg += " That was the last page: export or publish when ready."
        return [{"type": "text", "text": msg}, {"type": "image", "data": _jpeg(crop), "mimeType": "image/jpeg"}]

    # -- comics written in comic69 --
    def t_set_script(self, a):
        sc = a.get("script")
        if isinstance(sc, str):
            import yaml

            sc = yaml.safe_load(sc)
        if not isinstance(sc, dict) or not isinstance(sc.get("pages"), list):
            raise Comic69Error("`script` must be an object with a `pages` list")
        from .project import check_id
        from .web.server import chapter_lock, panel_file, reload_chapter

        ch = self.chapter(a, create=True)
        with chapter_lock(ch):
            ch = reload_chapter(ch)
            old = {pn.get("id"): pn for *_, pn in ch.panels()}
            for page in sc["pages"]:
                if not isinstance(page, dict):
                    raise Comic69Error("Each page in `script.pages` must be an object")
                for pn in page.get("panels", []) or []:
                    if not isinstance(pn, dict):
                        raise Comic69Error("Each panel must be an object")
                    prev = old.get(pn.get("id"))
                    if prev and prev.get("image") and not pn.get("image"):
                        pn["image"] = prev["image"]
            number = ch.data.get("number")
            ch.data = {**{k: v for k, v in ch.data.items() if k not in ("pages", "kind")}, **sc, "number": number}
            ch.ensure_ids()
            for *_, pn in ch.panels():  # ids become file names and images are paths: both must stay in the chapter
                check_id(str(pn.get("id")), "panel id")
                panel_file(ch, pn)
            ch.save()
        return {"comic": ch.project.root.name, "chapter": number, "pages": len(ch.pages()),
                "panels": [pn["id"] for *_, pn in ch.panels()],
                "balloons": {b["id"]: b.get("text", "") for b in ch.balloons()}, "file": str(ch.file)}

    def t_get_script_format(self, a):
        f = Path(__file__).parent / "assets" / "script-format.md"
        if f.exists():
            return f.read_text(encoding="utf-8")
        return "See https://github.com/arkclennox/comic69/blob/main/docs/script-format.md"

    def t_set_translation(self, a):
        from .project import check_lang, load_yaml, save_yaml

        ch = self.chapter(a)
        lang = str(a.get("lang") or "").strip()
        if not lang or lang == ch.language:
            raise Comic69Error("Give `lang`: a language code other than the original's")
        lang = check_lang(lang)
        if ch.ensure_ids():
            ch.save()
        ids = {b["id"] for b in ch.balloons()}
        texts = a.get("texts") or {}
        unknown = [k for k in texts if k not in ids]
        if unknown:
            raise Comic69Error(f"Unknown balloon id(s): {', '.join(unknown[:10])}. get_chapter lists them.")
        f = ch.i18n_file(lang)
        cur = (load_yaml(f) if f.exists() else {}) or {}
        cur.update({k: v for k, v in texts.items() if str(v).strip()})
        if a.get("title"):
            cur["_title"] = a["title"]
        save_yaml(f, cur)
        return {"saved": len(texts), "file": str(f), "missing": sorted(ids - set(cur)), "next": f"render with lang={lang}"}

    def t_panel_prompts(self, a):
        from .sources import export_prompts

        return {"panels": export_prompts(self.chapter(a), None, bool(a.get("force")))}

    def t_set_panel_image(self, a):
        from .sources import import_panel

        src = str(a.get("source") or "")
        if self.remote and not src.startswith(("http://", "https://")):
            raise Comic69Error("This comic69 runs on a server: give an image URL")
        from .project import check_id
        from .web.server import chapter_lock, reload_chapter

        pid = check_id(str(a.get("panel") or ""), "panel id")
        ch = self.chapter(a)
        with chapter_lock(ch):
            return {"saved": str(import_panel(reload_chapter(ch), pid, src, public_only=self.remote))}

    def t_render(self, a):
        from .web.server import job_action

        ch = self.chapter(a)
        if ch.data.get("kind") == "images":
            raise Comic69Error("This chapter is finished pages: translate it with letter_page; it needs no render.")
        return self._started(job_action(self.ws, ch.project.root.name, float(ch.data["number"]), "render", {"lang": a.get("lang")}))

    # -- finish --
    def t_export(self, a):
        from .web.server import build_download

        ch = self.chapter(a)
        kind = a.get("as") or "cbz"
        if kind not in ("cbz", "pdf", "zip"):
            raise Comic69Error("`as` must be cbz, pdf or zip")
        path, _ = build_download(ch, a.get("lang") or ch.language, kind)
        link = self.download_link(path)
        return {"file": str(path), "download": link} if link else {"file": str(path)}

    def t_publish(self, a):
        from .web.server import job_action

        ch = self.chapter(a)
        if not a.get("dry_run") and a.get("confirmed") is not True:
            raise Comic69Error("Publishing is visible to readers. Run publish with dry_run=true, show the person what would be sent, "
                               "ask them, and only after they say yes call publish again with confirmed=true.")
        prm = {k: a.get(k) for k in ("lang", "target", "replace", "draft", "dry_run", "cover", "update_meta") if a.get(k) not in (None, "")}
        return self._started(job_action(self.ws, ch.project.root.name, float(ch.data["number"]), "publish", prm))

    def t_job_status(self, a):
        from .web.server import JOBS

        j = JOBS.get(str(a.get("job") or ""))
        if not j:
            return {"status": "missing", "note": "Unknown job (jobs are forgotten when comic69 restarts). get_chapter shows what was saved."}
        end = time.time() + max(0.0, min(float(a.get("wait", 25) or 0), 50.0))
        while j.status == "running" and time.time() < end:
            time.sleep(0.5)
        out = {"job": j.id, "title": j.title, "status": j.status, "seconds": int(time.time() - j.started), "log": j.log[-15:]}
        if j.status == "done":
            out["result"] = j.result
        elif j.status == "error":
            out["error"] = j.error
        else:
            out["next"] = "still working: call job_status again"
        return out

    # -- Mangaters --
    def _mg(self):
        from .targets.builtin import Mangaters

        try:
            return Mangaters()._api({})
        except Comic69Error:
            if self.store:
                raise Comic69Error("Mangaters is not connected yet. On the comic69 Worker in Cloudflare, set the MANGATERS_URL variable "
                                   "(the site address) and the MANGATERS_API_KEY secret (the site's AGENT_API_KEY).") from None
            raise Comic69Error("Mangaters is not connected yet. The person adds the site address and its API key in the comic69 app "
                               "(Pengaturan > Mangaters), saved as MANGATERS_URL and MANGATERS_API_KEY.") from None

    def t_mangaters_comics(self, a):
        from urllib.parse import quote

        from .util import http

        api, auth = self._mg()
        if a.get("id"):
            return http("GET", f"{api}/comics/{quote(str(a['id']))}", headers=auth).json()
        q = f"?q={quote(str(a['q']))}" if a.get("q") else ""
        return http("GET", f"{api}/comics{q}", headers=auth).json()

    def t_mangaters_update_comic(self, a):
        from urllib.parse import quote

        from .util import http

        if a.get("confirmed") is not True:
            raise Comic69Error("This changes the comic on the live Mangaters site. Show the person the change, ask them, and only "
                               "after they say yes call mangaters_update_comic again with confirmed=true.")
        api, auth = self._mg()
        return http("PATCH", f"{api}/comics/{quote(str(a.get('id') or ''))}", headers=auth, json=a.get("fields") or {}).json()


# ---------------- JSON-RPC ----------------

def _content(result) -> dict:
    if isinstance(result, list):
        return {"content": result}
    text = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=1, default=str)
    return {"content": [{"type": "text", "text": text}]}


def handle(server: Server, msg: dict) -> dict | None:
    """One JSON-RPC message in, its response out (None for notifications)."""
    mid = msg.get("id")
    method = msg.get("method")
    if mid is None:
        return None

    def ok(res):
        return {"jsonrpc": "2.0", "id": mid, "result": res}

    def err(code, text):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}

    prm = msg.get("params") or {}
    if method == "initialize":
        want = prm.get("protocolVersion")
        return ok({"protocolVersion": want if want in PROTOCOLS else PROTOCOLS[0],
                   "capabilities": {"tools": {"listChanged": False}},
                   "serverInfo": {"name": "comic69", "title": "comic69", "version": __version__},
                   "instructions": INSTRUCTIONS})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method in ("resources/list", "prompts/list"):
        return ok({method.split("/")[0]: []})
    if method == "tools/call":
        name = prm.get("name")
        if name not in TOOL_NAMES:
            return err(-32602, f"Unknown tool: {name}")
        try:
            return ok(_content(server.call(name, prm.get("arguments") or {})))
        except Comic69Error as e:
            return ok({**_content(str(e)), "isError": True})
        except Exception as e:  # report it, keep serving
            traceback.print_exc(file=sys.stderr)
            return ok({**_content(f"{type(e).__name__}: {e}"), "isError": True})
    return err(-32601, f"Method not found: {method}")


def serve(directory: str | None = None) -> None:
    """stdio transport: one JSON message per line."""
    out = sys.stdout
    sys.stdout = sys.stderr  # anything the engine prints must not break the protocol stream
    lock = threading.Lock()
    server = Server(directory)

    def send(obj):
        line = json.dumps(obj, ensure_ascii=False)
        with lock:
            out.write(line + "\n")
            out.flush()

    def work(msg):
        try:
            res = handle(server, msg)
        except Exception as e:
            res = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": str(e)}}
        if res is not None:
            send(res)

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        for m in msg if isinstance(msg, list) else [msg]:
            if isinstance(m, dict) and "method" in m:
                # each request on its own thread: job_status may wait while other calls go on
                threading.Thread(target=work, args=(m,), daemon=True).start()


def _hostname(url: str) -> str | None:
    """Host name of a URL or of '//host:port', or None if it cannot be read."""
    from urllib.parse import urlparse

    try:
        return urlparse(url).hostname
    except ValueError:
        return None


def serve_http(directory: str | None = None, host: str = "127.0.0.1", port: int = 6970) -> None:
    """Streamable HTTP transport (stateless, JSON responses) at /mcp, for running comic69 on a server."""
    import hmac
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    token = os.environ.get("COMIC69_MCP_TOKEN", "")
    local = host in ("127.0.0.1", "localhost", "::1")
    if not local and len(token) < 16:
        raise Comic69Error("Set COMIC69_MCP_TOKEN (16+ characters) before serving to other machines")
    server = Server(directory, remote=not local)
    from .cloudstore import from_env

    server.store = from_env(server.ws.root)
    if server.store:  # answer right away; tool calls wait until the comics are down
        threading.Thread(target=server.store.start, daemon=True).start()

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            pass

        def reply(self, code: int, body: bytes = b""):
            self.send_response(code)
            if body:
                self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def allowed(self) -> bool:
            if token and not hmac.compare_digest(self.headers.get("Authorization", "").encode(), f"Bearer {token}".encode()):
                self.reply(401, b'{"error":"unauthorized"}')
                return False
            if local:  # a web page in the person's browser must not reach this (cross-site requests, DNS rebinding)
                origin = self.headers.get("Origin")
                if origin is not None and _hostname(origin) not in LOCAL_HOSTS:
                    self.reply(403, b'{"error":"bad origin"}')
                    return False
                if _hostname("//" + self.headers.get("Host", "")) not in LOCAL_HOSTS:
                    self.reply(403, b'{"error":"bad host"}')
                    return False
            return True

        def do_GET(self):
            self.reply(405 if self.path.startswith("/mcp") else 404)

        def do_DELETE(self):
            self.reply(405)

        def do_POST(self):
            if self.path.split("?")[0].rstrip("/") != "/mcp":
                return self.reply(404)
            if not self.allowed():
                return
            if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                return self.reply(415, b'{"error":"Content-Type must be application/json"}')
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if n < 0:
                return self.reply(400, b'{"error":"bad Content-Length"}')
            if n > MAX_BODY:  # checked before reading anything
                self.close_connection = True
                return self.reply(413, b'{"error":"request too large"}')
            try:
                msg = json.loads(self.rfile.read(n) or b"null")
            except (json.JSONDecodeError, UnicodeDecodeError):
                return self.reply(400, b'{"jsonrpc":"2.0","id":null,"error":{"code":-32700,"message":"Parse error"}}')
            msgs = msg if isinstance(msg, list) else [msg]
            server.here.public = self.headers.get("X-Comic69-Public", "")
            res = [r for m in msgs if isinstance(m, dict) for r in [handle(server, m)] if r is not None]
            if not res:
                return self.reply(202)
            self.reply(200, json.dumps(res if isinstance(msg, list) else res[0], ensure_ascii=False).encode())

    httpd = ThreadingHTTPServer((host, port), H)
    print(f"comic69 MCP at http://{host}:{port}/mcp", file=sys.stderr)
    httpd.serve_forever()
