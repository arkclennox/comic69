"""comic69 web UI: a small local web server over the same engine the CLI uses.

    comic69 ui                 # opens http://127.0.0.1:6969 in your browser
    comic69 ui --dir ~/komik   # where comics are kept (default ~/comic69)

It only listens on this computer (127.0.0.1). API keys entered in Settings are written to
<dir>/.env, a plain file on this computer, and never leave it except in calls to the provider.
"""
from __future__ import annotations

import json
import mimetypes
import os
import re
import shutil
import threading
import time
import traceback
import uuid
import webbrowser
from glob import escape as glob_escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .. import __version__
from ..project import Chapter, Project, check_id, check_lang, init_project, load_yaml, save_yaml
from ..util import IMAGE_EXTS, Comic69Error, download, image_from_bytes, list_images, slugify

STATIC = Path(__file__).parent / "static"
AI_NAMES = ("claude-code", "codex", "gemini-cli", "opencode", "anthropic", "openai", "gemini", "custom")

# Settings the UI may read/write in <dir>/.env. Secret ones are never sent back to the browser.
SETTINGS = {
    "COMIC69_IMAGE_PROVIDER": False, "COMIC69_LLM_PROVIDER": False,
    "OPENAI_API_KEY": True, "OPENAI_BASE_URL": False, "COMIC69_OPENAI_MODEL": False,
    "COMIC69_OPENAI_IMAGE_MODEL": False,
    "GEMINI_API_KEY": True, "COMIC69_GEMINI_MODEL": False, "COMIC69_GEMINI_IMAGE_MODEL": False,
    "ANTHROPIC_API_KEY": True, "COMIC69_ANTHROPIC_MODEL": False,
    "REPLICATE_API_TOKEN": True, "COMIC69_REPLICATE_MODEL": False,
    "COMIC69_A1111_URL": False, "COMIC69_IMAGE_CMD": False, "COMIC69_LLM_CMD": False,
    "COMIC69_INPAINT_CMD": False,
    "MANGATERS_URL": False, "MANGATERS_API_KEY": True,
    "COMIC69_CUSTOM_BASE_URL": False, "COMIC69_CUSTOM_MODEL": False, "COMIC69_CUSTOM_API_KEY": True,
    **{f"COMIC69_{t}_{x}": False for t in ("CLAUDE_CODE", "CODEX", "GEMINI_CLI", "OPENCODE") for x in ("BIN", "MODEL")},
}
# Settings that name a program comic69 runs: only changeable when the UI runs on this computer (or via the
# server's own environment), so the UI password alone never gives a shell on a server.
LOCAL_ONLY_SETTINGS = {"COMIC69_IMAGE_CMD", "COMIC69_LLM_CMD", "COMIC69_INPAINT_CMD"}
ENV_KEY = re.compile(r"[A-Z0-9_]+")

MAX_UPLOAD = 500 * 1024 * 1024         # one request body
MAX_ZIP_FILES = 3000                   # images in one .zip/.cbz
MAX_ZIP_TOTAL = 2 * 1024 * 1024 * 1024  # uncompressed bytes in one .zip/.cbz
MAX_JOBS = 200                         # finished jobs kept for job_status
JOB_KEEP_SECONDS = 3600


def runs_a_program(key: str) -> bool:
    return key in LOCAL_ONLY_SETTINGS or key.endswith("_BIN")


def one_line(v: str) -> str:
    """A value for one .env line: every line break Python knows (\\r, \\x0b, \\x85, \\u2028...) becomes a space."""
    return " ".join(v.splitlines()).strip()


# ---------------- one writer per chapter ----------------

_CHAPTER_LOCKS: dict[str, threading.RLock] = {}
_CHAPTER_LOCKS_GUARD = threading.Lock()


def chapter_lock(ch_or_dir) -> threading.RLock:
    """Lock for one chapter folder: hold it around read-modify-write of chapter.yaml (web app and MCP alike)."""
    d = getattr(ch_or_dir, "dir", ch_or_dir)
    key = str(Path(d).resolve())
    with _CHAPTER_LOCKS_GUARD:
        return _CHAPTER_LOCKS.setdefault(key, threading.RLock())


def reload_chapter(ch: Chapter) -> Chapter:
    """The chapter as it is on disk now (call while holding its lock)."""
    return Chapter(ch.project, ch.dir)


def panel_file(ch: Chapter, panel: dict) -> Path | None:
    """A panel's picture, refusing paths that leave the chapter folder."""
    img = panel.get("image")
    return ch.inside(str(img)) if img else None


def safe_filename(name: str, default: str = "comic") -> str:
    """File name for downloads and exports: letters, numbers, . _ - only."""
    out = re.sub(r"[^A-Za-z0-9._-]+", "-", str(name or "")).strip(".-")
    return out[:120] or default


def content_disposition(name: str) -> str:
    """attachment header (RFC 6266): a plain ASCII filename plus the exact one as filename*=UTF-8''..."""
    from urllib.parse import quote

    name = "".join(c for c in str(name) if c.isprintable() and c not in "\r\n")
    ascii_name = safe_filename(name, "download")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name, safe='')}"


# ---------------- background jobs ----------------


class Job:
    def __init__(self, title: str):
        self.id = uuid.uuid4().hex[:12]
        self.title = title
        self.status = "running"
        self.log: list[str] = []
        self.result = None
        self.error = None
        self.started = time.time()
        self.ended: float | None = None

    def write(self, msg) -> None:
        self.log.append(str(msg))

    def to_json(self):
        return {"id": self.id, "title": self.title, "status": self.status, "log": self.log[-200:], "result": self.result, "error": self.error}


JOBS: dict[str, Job] = {}
_JOBS_LOCK = threading.Lock()


def prune_jobs(now: float | None = None) -> None:
    """Forget finished jobs after an hour, and keep at most MAX_JOBS of them."""
    now = now or time.time()
    with _JOBS_LOCK:
        done = sorted((j for j in JOBS.values() if j.status != "running"), key=lambda j: j.ended or j.started)
        drop = [j for j in done if now - (j.ended or j.started) > JOB_KEEP_SECONDS]
        rest = [j for j in done if j not in drop]
        drop += rest[:max(0, len(rest) - MAX_JOBS)]
        for j in drop:
            JOBS.pop(j.id, None)


def run_job(title: str, fn) -> Job:
    prune_jobs()
    job = Job(title)
    with _JOBS_LOCK:
        JOBS[job.id] = job

    def target():
        try:
            job.result = fn(job.write)
            job.status = "done"
        except Comic69Error as e:
            job.error, job.status = str(e), "error"
        except Exception as e:  # show the reason in the UI rather than dying silently
            job.error, job.status = f"{type(e).__name__}: {e}", "error"
            job.write(traceback.format_exc(limit=3))
        finally:
            job.ended = time.time()

    threading.Thread(target=target, daemon=True).start()
    return job


# ---------------- workspace helpers ----------------


class Workspace:
    def __init__(self, root: Path):
        self.root = root.expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.env_file = self.root / ".env"
        self.load_env()

    def load_env(self) -> None:
        for k, v in self.read_env().items():
            os.environ[k] = v

    def read_env(self) -> dict[str, str]:
        out = {}
        if self.env_file.exists():
            for line in self.env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    out[k.strip()] = v.strip().strip('"').strip("'")
        return out

    def write_env(self, updates: dict[str, str]) -> None:
        cur = self.read_env()
        for k, v in updates.items():
            if k not in SETTINGS or not ENV_KEY.fullmatch(k):
                continue
            v = one_line(v or "")
            if v:
                cur[k] = v
                os.environ[k] = v
            else:
                cur.pop(k, None)
                os.environ.pop(k, None)
        lines = ["# comic69 settings (written by the web UI). Keep this file private."]
        lines += [f"{k}={one_line(v)}" for k, v in cur.items() if ENV_KEY.fullmatch(k)]
        self.env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        try:
            os.chmod(self.env_file, 0o600)
        except OSError:
            pass

    def project(self, slug: str) -> Project:
        if not re.fullmatch(r"[A-Za-z0-9._-]+", slug or "") or slug.startswith("."):
            raise Comic69Error("Invalid project name")
        d = self.root / slug
        if not (d / "comic.yaml").exists():
            raise Comic69Error(f"No comic '{slug}'")
        return Project(d)

    def create(self, d: dict) -> str:
        """New comic from {title, language, format, type, synopsis}; returns its folder name (slug)."""
        title = (d.get("title") or "").strip()
        if not title:
            raise Comic69Error("Title is required")
        base = slug = slugify(title)
        n = 2
        while (self.root / slug).exists():  # same title again: keep both comics
            slug, n = f"{base}-{n}", n + 1
        p = init_project(self.root / slug, title, d.get("language") or "en", d.get("format") or "webtoon")
        for k in ("type", "synopsis"):
            if d.get(k):
                p.data[k] = d[k]
        p.save()
        return slug

    def projects(self) -> list[dict]:
        out = []
        for d in sorted(self.root.iterdir()):
            if (d / "comic.yaml").exists():
                try:
                    p = Project(d)
                    out.append({"slug": d.name, "title": p.data.get("title"), "type": p.data.get("type"),
                                "language": p.language, "format": p.data.get("format"),
                                "cover": p.data.get("cover") or _first_page(p), "chapters": len(p.chapter_dirs())})
                except Comic69Error:
                    continue
        return out


def _first_page(p: Project) -> str:
    """No cover yet: show the first page of the first chapter instead of a letter."""
    for d in p.chapter_dirs()[:1]:
        try:
            ch = Chapter(p, d)
            for _, _, pn in ch.panels():
                path = panel_file(ch, pn)
                if path and path.exists():
                    return str(path.relative_to(p.root))
        except Exception:
            return ""
    return ""


def safe_path(base: Path, rel: str) -> Path:
    p = (base / rel).resolve()
    if base.resolve() not in p.parents and p != base.resolve():
        raise Comic69Error("Path outside the project")
    return p


def chapter_json(ch: Chapter) -> dict:
    if ch.ensure_ids():
        ch.save()
    panels = {}
    for _, _, pn in ch.panels():
        try:
            p = panel_file(ch, pn)
        except Comic69Error:
            p = None
        panels[pn["id"]] = {"has_image": bool(p and p.exists()), "mtime": int(p.stat().st_mtime) if p and p.exists() else 0}
    i18n = sorted(f.stem for f in (ch.dir / "i18n").glob("*.yaml")) if (ch.dir / "i18n").exists() else []
    rendered = {}
    if (ch.dir / "out").exists():
        for d in sorted((ch.dir / "out").iterdir()):
            if d.is_dir():
                rendered[d.name] = [str(f.relative_to(ch.project.root)) for f in list_images(d)]
    return {"dir": ch.dir.name, "data": ch.data, "panels": panels, "translations": i18n, "rendered": rendered,
            "language": ch.language, "format": ch.format}


def unzip_images(data: bytes) -> list[tuple[str, bytes]]:
    """Images from a .zip/.cbz, sorted naturally by their path (001.jpg, 002.jpg, ..., 010.jpg)."""
    import io
    import zipfile

    def key(n):
        return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", n)]

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        infos = [i for i in z.infolist() if not i.is_dir() and Path(i.filename).suffix.lower() in IMAGE_EXTS
                 and not Path(i.filename).name.startswith(".") and "__MACOSX" not in i.filename]
        if len(infos) > MAX_ZIP_FILES:
            raise Comic69Error(f"Too many images in that archive (max {MAX_ZIP_FILES})")
        if sum(i.file_size for i in infos) > MAX_ZIP_TOTAL:
            raise Comic69Error(f"That archive is too big unpacked (max {MAX_ZIP_TOTAL // 2**30} GB)")
        out, left = [], MAX_ZIP_TOTAL
        for i in sorted(infos, key=lambda i: key(i.filename)):
            with z.open(i) as f:  # sizes in the archive can lie: count what really comes out
                b = f.read(min(left, i.file_size) + 1)
            if len(b) > i.file_size or len(b) > left:
                raise Comic69Error(f"That archive is too big unpacked (max {MAX_ZIP_TOTAL // 2**30} GB)")
            left -= len(b)
            out.append((Path(i.filename).name, b))
        return out


def add_pages(ch: Chapter, files: list[tuple[str, bytes]], origin: str = "file", replace: bool = False) -> None:
    """Append finished pages to an image chapter, one full-page panel each.

    Holds the chapter's lock and starts from the pages on disk, so a links job and an upload running at the
    same time both keep their pages. Other changes the caller made to ch.data (kind, title...) are kept;
    replace=True drops the pages that were there.
    """
    with chapter_lock(ch):
        disk = reload_chapter(ch).data if ch.file.exists() else {}
        ch.data = {**disk, **{k: v for k, v in ch.data.items() if k != "pages"},
                   "pages": [] if replace else list(disk.get("pages") or [])}
        used = {pn.get("id") for *_, pn in ch.panels()}
        for name, data in files:
            n = len(ch.pages()) + 1
            pid = f"p{n}-1"
            while pid in used:
                n += 1
                pid = f"p{n}-1"
            used.add(pid)
            dest = save_upload(ch.dir / "panels", pid, data, name)
            ch.pages().append({"layout": [1], "panels": [{"id": pid, "image": f"panels/{dest.name}", "source": origin, "balloons": []}]})
        ch.save()


def save_upload(dest_dir: Path, stem: str, body: bytes, filename: str = "") -> Path:
    stem = check_id(stem, "file name")  # used as a file name and in a glob: no paths, no wildcards
    ext = Path(filename).suffix.lower()
    if ext not in IMAGE_EXTS:
        im = image_from_bytes(body)  # validates it is an image
        ext = "." + (im.format or "png").lower().replace("jpeg", "jpg")
    else:
        image_from_bytes(body)
    dest_dir.mkdir(parents=True, exist_ok=True)
    for old in dest_dir.glob(f"{glob_escape(stem)}.*"):
        old.unlink()
    dest = dest_dir / f"{stem}{ext}"
    dest.write_bytes(body)
    return dest


def build_download(ch: Chapter, lang: str, kind: str) -> tuple[Path, str]:
    """Package a chapter's pages for download: zip of images, cbz, or pdf."""
    import zipfile

    from PIL import Image

    from ..cli import _rendered_pages
    from ..targets import get_target

    lang = check_lang(lang)
    fmt = "jpg" if kind == "zip-jpg" else "webp" if kind == "zip-webp" else "png"
    pages = _rendered_pages(ch, lang, fmt)
    if not pages:
        raise Comic69Error("No pages to download yet")
    proj = ch.project
    base = safe_filename(f"{proj.id}{'-' + lang if lang != proj.language else ''}-ch{ch.dir.name}")
    out_dir = proj.root / "publish"
    out_dir.mkdir(exist_ok=True)
    if kind == "cbz":
        return Path(get_target("cbz").publish(project=proj, chapter=ch, lang=lang, pages=pages, options={})), f"{base}.cbz"
    if kind == "pdf":
        dest = out_dir / f"{base}.pdf"
        ims = [Image.open(p).convert("RGB") for p in pages]
        ims[0].save(dest, save_all=True, append_images=ims[1:])
        return dest, dest.name
    dest = out_dir / f"{base}.zip"
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_STORED) as z:
        for i, p in enumerate(pages):
            z.write(p, f"{i + 1:03d}{p.suffix.lower()}")
    return dest, dest.name


# ---------------- actions run as jobs ----------------


def job_action(ws: Workspace, slug: str, number: float, action: str, prm: dict) -> Job:
    from ..cli import _rendered_pages
    from ..layout import render_chapter
    from ..lettering import resolve_font
    from ..script import write_script
    from ..sources import generate_panels
    from ..targets import get_target
    from ..translate import (
        detect,
        glossary_for,
        translate_regions,
        translate_script,
        typeset,
    )

    proj = ws.project(slug)
    ch = proj.chapter(number)
    prov = prm.get("provider") or None

    if action == "generate":
        ids = prm.get("ids") or None
        return run_job(f"Generate panels ch {number:g}", lambda log: len(generate_panels(ch, prov, ids, bool(prm.get("force")), log=log)))
    if action == "script":
        def fn(log):
            log("Writing the script...")
            write_script(ch, prm.get("idea", ""), int(prm.get("pages") or 3), prov, str(prm.get("panels") or "3-5"))
            return len(ch.pages())
        return run_job(f"Write script ch {number:g}", fn)
    if action == "render":
        lang = check_lang(prm.get("lang") or ch.language)
        def fn(log):
            if ch.data.get("kind") == "images":
                return [str(p.relative_to(proj.root)) for p in _rendered_pages(ch, lang, "png")]
            paths = render_chapter(ch, lang, "png")
            log(f"Rendered {len(paths)} page(s)")
            return [str(p.relative_to(proj.root)) for p in paths]
        return run_job(f"Render ch {number:g} ({lang})", fn)
    if action == "translate_script":
        to = check_lang(prm["to"])
        def fn(log):
            log(f"Translating to {to}...")
            f = translate_script(ch, to, prov)
            render_chapter(ch, to, "png")
            log("Rendered translated pages")
            return to
        return run_job(f"Translate ch {number:g} -> {to}", fn)
    if action == "translate_link":
        # the whole flow from one link: get the pages, find the balloons, translate, re-letter
        from ..fetch import fetch_pages
        to = check_lang(prm["to"])
        def fn(log):
            log("STEP 1/4 · Getting the comic pages from the link")
            meta: dict = {}
            files = fetch_pages(prm.get("links", ""), log, public_only=bool(prm.get("_public_only")), meta=meta)
            if prm.get("auto_title") and meta.get("title"):  # name the comic after the page, not the website
                pr = ws.project(slug)
                pr.data["title"] = meta["title"]
                pr.save()
            fresh = ws.project(slug).chapter(number)
            fresh.data["kind"] = "images"
            add_pages(fresh, files, origin="url", replace=True)
            images = [p for *_, pn in fresh.panels() if (p := panel_file(fresh, pn))]
            work, out = fresh.work_dir(to), fresh.out_dir(to)
            if work.exists():
                shutil.rmtree(work)
            log(f"STEP 2/4 · Finding and translating the speech balloons on {len(images)} page(s)")
            detect(images, work, prm.get("detector") or "llm", prov, bool(prm.get("rtl")), log=log,
                   to=to, glossary=glossary_for(proj, to))
            log("STEP 3/4 · Translating any text that is left")
            n = translate_regions(work, prm.get("from") or fresh.language, to, prov, glossary_for(proj, to))
            log(f"Translated {n} text region(s)")
            log("STEP 4/4 · Cleaning the balloons and writing the translation in")
            if out.exists():
                shutil.rmtree(out)
            typeset(work, out, resolve_font((proj.data.get("fonts", {}) or {}).get(to), proj.root), to, bool(proj.data.get("uppercase")), log=log)
            return to
        return run_job(f"Translate from link · ch {number:g} -> {to}", fn)
    if action == "translate_images":
        to = check_lang(prm["to"])
        def fn(log):
            images = [p for *_, pn in ch.panels() if (p := panel_file(ch, pn))]
            work, out = ch.work_dir(to), ch.out_dir(to)
            if not prm.get("typeset_only"):
                detect(images, work, prm.get("detector") or "llm", prov, bool(prm.get("rtl")), log=log,
                       to=to, glossary=glossary_for(proj, to))
                n = translate_regions(work, prm.get("from") or ch.language, to, prov, glossary_for(proj, to))
                log(f"Translated {n} text region(s)")
            if out.exists():
                shutil.rmtree(out)
            typeset(work, out, resolve_font((proj.data.get("fonts", {}) or {}).get(to), proj.root), to, bool(proj.data.get("uppercase")), log=log)
            return to
        return run_job(f"Translate images ch {number:g} -> {to}", fn)
    if action == "publish":
        lang = check_lang(prm.get("lang") or ch.language)
        pub = proj.data.get("publish", {}) or {}
        target = prm.get("target") or pub.get("target") or "mangaters"
        def fn(log):
            pages = _rendered_pages(ch, lang, pub.get("format", "webp"))
            opts = {**pub, "replace": bool(prm.get("replace")), "draft": bool(prm.get("draft")),
                    "dry_run": bool(prm.get("dry_run")), "cover": bool(prm.get("cover")), "update_meta": bool(prm.get("update_meta"))}
            where = get_target(target).publish(project=proj, chapter=ch, lang=lang, pages=pages, options=opts, log=log)
            log(f"Done: {where}")
            return where
        return run_job(f"Publish ch {number:g} ({lang}) -> {target}", fn)
    raise Comic69Error(f"Unknown action {action}")


# ---------------- HTTP ----------------


def make_handler(ws: Workspace, port: int, local_only: bool = True, password: str | None = None):
    import base64
    import hmac

    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class H(BaseHTTPRequestHandler):
        server_version = f"comic69/{__version__}"

        def log_message(self, fmt, *args):
            pass

        # -- responses --
        def send_json(self, data, code=200):
            body = json.dumps(data, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def send_file(self, path: Path):
            if not path.is_file():
                return self.send_json({"error": "not found"}, 404)
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(str(path))[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)

        def send_download(self, path: Path, name: str):
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(name)[0] or "application/octet-stream")
            self.send_header("Content-Disposition", content_disposition(name))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def body(self) -> bytes:
            n = int(self.headers.get("Content-Length") or 0)  # checked before anything is read
            if n < 0:
                raise Comic69Error("Bad Content-Length")
            if n > MAX_UPLOAD:
                raise Comic69Error(f"Upload too large (max {MAX_UPLOAD // 2**20} MB)")
            return self.rfile.read(n) if n else b""

        def jbody(self) -> dict:
            b = self.body()
            return json.loads(b) if b else {}

        # -- guard: only this computer, only our own page --
        def guard(self, write: bool) -> bool:
            if password:
                auth = self.headers.get("Authorization", "")
                ok = False
                if auth.startswith("Basic "):
                    try:
                        given = base64.b64decode(auth[6:]).decode("utf-8").split(":", 1)[-1]
                        ok = hmac.compare_digest(given.encode("utf-8"), password.encode("utf-8"))
                    except Exception:
                        ok = False
                if not ok:
                    self.send_response(401)
                    self.send_header("WWW-Authenticate", 'Basic realm="comic69"')
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return False
            if local_only and self.headers.get("Host") not in allowed_hosts:
                self.send_json({"error": "bad host"}, 403)
                return False
            if write and self.headers.get("X-Comic69") != "1":
                self.send_json({"error": "missing header"}, 403)
                return False
            return True

        def route(self, method: str):
            url = urlparse(self.path)
            path = unquote(url.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            if not path.startswith("/api/"):
                if not self.guard(False):
                    return
                rel = "index.html" if path in ("/", "") else path.lstrip("/")
                f = (STATIC / rel).resolve()
                if STATIC.resolve() not in f.parents:
                    return self.send_json({"error": "not found"}, 404)
                return self.send_file(f)
            if not self.guard(method != "GET"):
                return
            try:
                res = self.api(method, path[5:].strip("/").split("/"), q)
                if res is not None:
                    self.send_json(res)
            except Comic69Error as e:
                self.send_json({"error": str(e)}, 400)
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                self.send_json({"error": f"Bad request: {e}"}, 400)
            except Exception as e:
                traceback.print_exc()
                self.send_json({"error": f"{type(e).__name__}: {e}"}, 500)

        def api(self, m: str, parts: list[str], q: dict):
            from ..providers import available
            from ..targets import _TARGETS, get_target

            match parts:
                case ["info"]:
                    get_target("folder")
                    from ..providers import auto_image, auto_llm, ready
                    from ..providers.agent_cli import detected
                    return {"version": __version__, "dir": str(ws.root), **available(), "targets": sorted(_TARGETS),
                            "auto": {"image": auto_image(), "llm": auto_llm()}, "agents": detected(), "ready": ready()}
                case ["ai", "status"]:
                    from ..providers import connect, forget_tool_choice
                    forget_tool_choice()  # look again: something may have been installed or signed in
                    return connect.status()
                case ["ai", name, action] if name in AI_NAMES:
                    from ..providers import connect
                    if action == "models":
                        return {"models": connect.models(name)}
                    if action == "test" and m == "POST":
                        return {"job": run_job(f"Test {name}", lambda log: connect.test(name)).id}
                    if action in ("install", "login") and m == "POST":
                        if not local_only:
                            raise Comic69Error("Installing and signing in to AI tools only works when comic69 runs on your own computer.")
                        if action == "install":
                            return {"job": run_job(f"Install {name}", lambda log: connect.install(name, log)).id}
                        return {"command": connect.open_login(name)}
                    raise Comic69Error("Not found")
                case ["settings"] if m == "GET":
                    env = ws.read_env()
                    return {k: ({"set": bool(os.environ.get(k))} if secret else {"value": env.get(k, "")}) for k, secret in SETTINGS.items()}
                case ["settings"] if m == "PUT":
                    upd = {k: v for k, v in self.jbody().items() if isinstance(v, str)}
                    if not local_only:
                        cur = ws.read_env()
                        locked = sorted(k for k, v in upd.items() if runs_a_program(k) and one_line(v) != cur.get(k, ""))
                        if locked:
                            raise Comic69Error(f"{', '.join(locked)} can only be changed when comic69 runs on your own computer "
                                               "(or in the server's own environment), not from the web.")
                    ws.write_env(upd)
                    from ..providers import forget_tool_choice
                    forget_tool_choice()
                    return {"ok": True}
                case ["jobs", jid]:
                    job = JOBS.get(jid)
                    return job.to_json() if job else {"status": "missing"}
                case ["projects"] if m == "GET":
                    return {"projects": ws.projects()}
                case ["projects"] if m == "POST":
                    return {"slug": ws.create(self.jbody())}
                case ["projects", slug] if m == "GET":
                    p = ws.project(slug)
                    chapters = []
                    for cd in p.chapter_dirs():
                        c = Chapter(p, cd)
                        chapters.append({"number": c.data.get("number"), "title": c.data.get("title", ""),
                                         "kind": c.data.get("kind", "script"), "pages": len(c.pages())})
                    return {"slug": slug, "data": p.data, "chapters": chapters}
                case ["projects", slug] if m == "PUT":
                    p = ws.project(slug)
                    d = self.jbody()
                    d.pop("id", None) if not d.get("id") else None
                    p.data.update(d)
                    p.save()
                    return {"ok": True}
                case ["projects", slug] if m == "DELETE":
                    p = ws.project(slug)
                    trash = ws.root / ".trash"
                    trash.mkdir(exist_ok=True)
                    shutil.move(str(p.root), str(trash / f"{p.root.name}-{int(time.time())}"))
                    return {"ok": True, "trash": str(trash)}
                case ["projects", slug, "file"]:
                    p = ws.project(slug)
                    self.send_file(safe_path(p.root, q["path"]))
                    return None
                case ["projects", slug, "cover"] if m == "POST":
                    p = ws.project(slug)
                    dest = save_upload(p.root, "cover", self.body(), q.get("name", ""))
                    p.data["cover"] = dest.name
                    p.save()
                    return {"cover": dest.name}
                case ["projects", slug, "characters", cid] if m == "POST":
                    p = ws.project(slug)
                    if not re.fullmatch(r"[a-z0-9_-]+", cid):
                        raise Comic69Error("Character id: lowercase letters, numbers, - and _ only")
                    d = self.jbody()
                    chars = p.data.get("characters") or {}
                    c = chars.setdefault(cid, {"name": cid, "description": "", "refs": []})
                    for k in ("name", "description"):
                        if k in d:
                            c[k] = d[k]
                    p.data["characters"] = chars
                    p.save()
                    return {"ok": True}
                case ["projects", slug, "characters", cid] if m == "DELETE":
                    p = ws.project(slug)
                    (p.data.get("characters") or {}).pop(cid, None)
                    p.save()
                    return {"ok": True}
                case ["projects", slug, "characters", cid, "ref"] if m == "POST":
                    p = ws.project(slug)
                    c = (p.data.get("characters") or {}).get(cid)
                    if c is None:
                        raise Comic69Error("Save the character first")
                    dest = save_upload(p.root / "characters", cid, self.body(), q.get("name", ""))
                    c["refs"] = [str(dest.relative_to(p.root))]
                    p.save()
                    return {"ref": c["refs"][0]}
                case ["projects", slug, "characters", cid, "generate"] if m == "POST":
                    p = ws.project(slug)
                    prov = self.jbody().get("provider")

                    def fn(log):
                        from ..providers import image_provider
                        c = p.data["characters"][cid]
                        pr = image_provider(prov or p.data.get("image_provider"))
                        log(f"[{pr.name}] reference sheet for {cid}")
                        im = pr.generate(f"{p.data.get('style', '')}. Character reference sheet of {c.get('name', cid)}: {c.get('description', '')}. Full body front view, plain white background, no text.",
                                         width=1024, height=1536, negative=p.data.get("negative", ""))
                        (p.root / "characters").mkdir(exist_ok=True)
                        for old in (p.root / "characters").glob(f"{cid}.*"):
                            old.unlink()
                        im.convert("RGB").save(p.root / "characters" / f"{cid}.png")
                        fresh = Project(p.root)
                        fresh.data["characters"][cid]["refs"] = [f"characters/{cid}.png"]
                        fresh.save()
                        return f"characters/{cid}.png"
                    return {"job": run_job(f"Reference {cid}", fn).id}
                case ["projects", slug, "chapters"] if m == "POST":
                    p = ws.project(slug)
                    d = self.jbody()
                    num = d.get("number")
                    if num in (None, ""):
                        nums = [float(load_yaml(x / "chapter.yaml").get("number", 0) or 0) for x in p.chapter_dirs()]
                        num = int(max(nums, default=0)) + 1
                    ch = p.new_chapter(float(num), d.get("title", ""), int(d.get("pages", 1)))
                    if d.get("kind") == "images":
                        ch.data["kind"] = "images"
                        ch.data["pages"] = []
                        if d.get("language"):
                            ch.data["language"] = d["language"]
                        ch.save()
                    return {"number": ch.data["number"]}
                case ["projects", slug, "chapters", num] if m == "GET":
                    return chapter_json(ws.project(slug).chapter(float(num)))
                case ["projects", slug, "chapters", num] if m == "PUT":
                    ch = ws.project(slug).chapter(float(num))
                    d = self.jbody()
                    if not isinstance(d, dict):
                        raise Comic69Error("The chapter must be a JSON object")
                    with chapter_lock(ch):
                        d["number"] = ch.data.get("number")
                        ch.data = d
                        ch.ensure_ids()
                        for *_, pn in ch.panels():  # ids become file names, images are paths: both stay in the chapter
                            check_id(str(pn.get("id")), "panel id")
                            panel_file(ch, pn)
                        ch.save()
                    return chapter_json(ch)
                case ["projects", slug, "chapters", num] if m == "DELETE":
                    ch = ws.project(slug).chapter(float(num))
                    trash = ch.project.root / ".trash"
                    trash.mkdir(exist_ok=True)
                    shutil.move(str(ch.dir), str(trash / f"{ch.dir.name}-{int(time.time())}"))
                    return {"ok": True}
                case ["projects", slug, "chapters", num, "page-image"] if m == "POST":
                    # finished page for an image chapter: appended as a new one-panel page
                    # a .zip/.cbz adds every image inside it, in file-name order
                    ch = ws.project(slug).chapter(float(num))
                    ch.data["kind"] = "images"
                    body = self.body()
                    files = [(q.get("name", ""), body)]
                    if body[:2] == b"PK":
                        files = unzip_images(body)
                        if not files:
                            raise Comic69Error("No images found in that archive")
                    add_pages(ch, files)
                    return chapter_json(ch)
                case ["projects", slug, "chapters", num, "pages-from-links"] if m == "POST":
                    from ..fetch import fetch_pages
                    ch = ws.project(slug).chapter(float(num))
                    links = self.jbody().get("links", "")

                    def fn(log):
                        files = fetch_pages(links, log, public_only=not local_only)
                        fresh = ws.project(slug).chapter(float(num))
                        fresh.data["kind"] = "images"
                        add_pages(fresh, files)
                        return {"added": len(files)}
                    return {"job": run_job(f"Pages from link · Ch {ch.data.get('number')}", fn).id}
                case ["projects", slug, "chapters", num, "panels", pid, "image"] if m == "POST":
                    pid = check_id(pid, "panel id")
                    ch = ws.project(slug).chapter(float(num))
                    ctype = self.headers.get("Content-Type", "")
                    if ctype.startswith("application/json"):
                        url = self.jbody()["url"]
                        data, name, source = download(url, public_only=not local_only), url.split("?")[0], "url"
                    else:
                        url, (data, name, source) = None, (self.body(), q.get("name", ""), "file")
                    with chapter_lock(ch):
                        ch = reload_chapter(ch)
                        ch.ensure_ids()
                        panel = next((pn for *_, pn in ch.panels() if pn["id"] == pid), None)
                        if panel is None:
                            raise Comic69Error(f"No panel {pid}; save the script first")
                        dest = save_upload(ch.dir / "panels", pid, data, name)
                        panel["image"] = f"panels/{dest.name}"
                        panel["source"] = source
                        if url:
                            panel["origin"] = url
                        ch.save()
                    return chapter_json(ch)
                case ["projects", slug, "chapters", num, "panels", pid, "image"] if m == "DELETE":
                    ch = ws.project(slug).chapter(float(num))
                    with chapter_lock(ch):
                        ch = reload_chapter(ch)
                        for *_, pn in ch.panels():
                            if pn["id"] == pid and pn.get("image"):
                                panel_file(ch, pn).unlink(missing_ok=True)  # refuses paths outside the chapter
                                pn.pop("image")
                        ch.save()
                    return chapter_json(ch)
                case ["projects", slug, "chapters", num, "prompts"]:
                    from ..sources import build_prompt
                    ch = ws.project(slug).chapter(float(num))
                    return {pn["id"]: build_prompt(ch, pn)[0] for *_, pn in ch.panels()}
                case ["projects", slug, "chapters", num, "i18n", lang] if m == "GET":
                    ch = ws.project(slug).chapter(float(num))
                    f = ch.i18n_file(check_lang(lang))
                    return {"lang": lang, "items": load_yaml(f) if f.exists() else {}}
                case ["projects", slug, "chapters", num, "i18n", lang] if m == "PUT":
                    ch = ws.project(slug).chapter(float(num))
                    save_yaml(ch.i18n_file(check_lang(lang)), {k: v for k, v in self.jbody().items() if str(v).strip()})
                    return {"ok": True}
                case ["projects", slug, "chapters", num, "regions", lang] if m == "GET":
                    ch = ws.project(slug).chapter(float(num))
                    work = ch.work_dir(lang)
                    pages = []
                    if work.exists():
                        for f in sorted(work.glob("*.json")):
                            d = json.loads(f.read_text(encoding="utf-8"))
                            pages.append({"file": f.name, "image": Path(d["image"]).name, "regions": d["regions"]})
                    return {"pages": pages}
                case ["projects", slug, "chapters", num, "regions", lang] if m == "PUT":
                    ch = ws.project(slug).chapter(float(num))
                    work = ch.work_dir(lang)
                    for pg in self.jbody()["pages"]:
                        f = safe_path(work, pg["file"])
                        d = json.loads(f.read_text(encoding="utf-8"))
                        d["regions"] = pg["regions"]
                        f.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
                    return {"ok": True}
                case ["projects", slug, "chapters", num, "download"]:
                    ch = ws.project(slug).chapter(float(num))
                    path, name = build_download(ch, q.get("lang") or ch.language, q.get("as", "zip"))
                    self.send_download(path, name)
                    return None
                case ["projects", slug, "chapters", num, "run"] if m == "POST":
                    d = self.jbody()
                    prm = {k: v for k, v in (d.get("params") or {}).items() if not k.startswith("_")}
                    prm["_public_only"] = not local_only
                    return {"job": job_action(ws, slug, float(num), d["action"], prm).id}
            self.send_json({"error": "not found"}, 404)
            return None

        def do_GET(self):
            self.route("GET")

        def do_POST(self):
            self.route("POST")

        def do_PUT(self):
            self.route("PUT")

        def do_DELETE(self):
            self.route("DELETE")

    return H


def _already_running(port: int, open_browser: bool) -> bool:
    """If comic69 already runs on this port, open that one instead of starting a second copy."""
    import json as _json
    import urllib.request

    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/info", timeout=1.5) as r:
            running = _json.loads(r.read().decode()).get("version")
    except Exception:
        return False
    if not running:
        return False
    url = f"http://127.0.0.1:{port}/"
    print(f"comic69 {running} is already running at {url}")
    if open_browser:
        webbrowser.open(url)
    return True


def serve(directory: str | None = None, port: int = 6969, open_browser: bool = True, host: str = "127.0.0.1") -> None:
    """Run the UI. On a server: host 0.0.0.0 (behind HTTPS), and COMIC69_UI_PASSWORD must be set."""
    ws = Workspace(Path(directory or os.environ.get("COMIC69_HOME") or Path.home() / "comic69"))
    password = os.environ.get("COMIC69_UI_PASSWORD") or None
    local_only = host in ("127.0.0.1", "localhost")
    if not local_only and not password:
        raise Comic69Error("Set COMIC69_UI_PASSWORD before listening on a public address.")
    if local_only and _already_running(port, open_browser):
        return
    for p in range(port, port + 20 if local_only else port + 1):
        try:
            srv = ThreadingHTTPServer((host, p), make_handler(ws, p, local_only, password))
            break
        except OSError:
            continue
    else:
        raise Comic69Error(f"No free port from {port}")
    url = f"http://{'127.0.0.1' if local_only else host}:{srv.server_port}/"
    print(f"comic69 UI: {url}\nComics folder: {ws.root}\nPress Ctrl+C to stop.")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
