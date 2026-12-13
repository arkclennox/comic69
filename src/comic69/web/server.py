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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .. import __version__
from ..project import Chapter, Project, init_project, load_yaml, save_yaml
from ..util import Comic69Error, IMAGE_EXTS, download, image_from_bytes, list_images, slugify

STATIC = Path(__file__).parent / "static"
UPDATE_SOURCE = "https://github.com/arkclennox/comic69/archive/refs/heads/main.zip"
LATEST_PYPROJECT = "https://raw.githubusercontent.com/arkclennox/comic69/main/pyproject.toml"
LATEST_PYPROJECT_API = "https://api.github.com/repos/arkclennox/comic69/contents/pyproject.toml?ref=main"
RESTART: dict = {}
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

    def write(self, msg) -> None:
        self.log.append(str(msg))

    def to_json(self):
        return {"id": self.id, "title": self.title, "status": self.status, "log": self.log[-200:], "result": self.result, "error": self.error}


JOBS: dict[str, Job] = {}


def run_job(title: str, fn) -> Job:
    job = Job(title)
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
            if k not in SETTINGS:
                continue
            v = (v or "").strip().replace("\n", " ")
            if v:
                cur[k] = v
                os.environ[k] = v
            else:
                cur.pop(k, None)
                os.environ.pop(k, None)
        lines = ["# comic69 settings (written by the web UI). Keep this file private."]
        lines += [f"{k}={v}" for k, v in cur.items()]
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
                path = ch.panel_path(pn)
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
        p = ch.panel_path(pn)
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
        names = [n for n in z.namelist() if Path(n).suffix.lower() in IMAGE_EXTS and not Path(n).name.startswith(".")
                 and "__MACOSX" not in n]
        return [(Path(n).name, z.read(n)) for n in sorted(names, key=key)]


def add_pages(ch: Chapter, files: list[tuple[str, bytes]], origin: str = "file") -> None:
    """Append finished pages to an image chapter, one full-page panel each."""
    for name, data in files:
        pid = f"p{len(ch.pages()) + 1}-1"
        dest = save_upload(ch.dir / "panels", pid, data, name)
        ch.pages().append({"layout": [1], "panels": [{"id": pid, "image": f"panels/{dest.name}", "source": origin, "balloons": []}]})
    ch.save()


def save_upload(dest_dir: Path, stem: str, body: bytes, filename: str = "") -> Path:
    ext = Path(filename).suffix.lower()
    if ext not in IMAGE_EXTS:
        im = image_from_bytes(body)  # validates it is an image
        ext = "." + (im.format or "png").lower().replace("jpeg", "jpg")
    else:
        image_from_bytes(body)
    dest_dir.mkdir(parents=True, exist_ok=True)
    for old in dest_dir.glob(f"{stem}.*"):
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

    fmt = "jpg" if kind == "zip-jpg" else "webp" if kind == "zip-webp" else "png"
    pages = _rendered_pages(ch, lang, fmt)
    if not pages:
        raise Comic69Error("No pages to download yet")
    proj = ch.project
    base = f"{proj.id}{'-' + lang if lang != proj.language else ''}-ch{ch.dir.name}"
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


def _vtuple(v: str) -> tuple:
    return tuple(int(x) if x.isdigit() else 0 for x in re.split(r"[.+-]", v)[:3])


def check_update() -> dict:
    try:
        try:  # the API is never stale; raw.githubusercontent.com can lag a few minutes behind a release
            from ..util import http
            text = http("GET", LATEST_PYPROJECT_API, timeout=15, headers={"Accept": "application/vnd.github.raw"}).text
        except Exception:
            text = requests_get(LATEST_PYPROJECT)
        m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
        latest = m.group(1) if m else None
    except Exception as e:
        return {"current": __version__, "latest": None, "error": str(e)}
    return {"current": __version__, "latest": latest, "newer": bool(latest and _vtuple(latest) > _vtuple(__version__))}


def requests_get(url: str) -> str:
    from ..util import http

    return http("GET", url, timeout=15).text


def update_self(log) -> str:
    import subprocess
    import sys

    src = os.environ.get("COMIC69_SOURCE") or UPDATE_SOURCE
    for args in (["--force-reinstall", "--no-deps"], []):
        log("pip install " + " ".join(args) + " comic69")
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--no-cache-dir", "--disable-pip-version-check", "-q", *args, f"comic69 @ {src}"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise Comic69Error("Update failed: " + (r.stderr or r.stdout)[-600:])
    return "updated"


def restart_self() -> None:
    """Start the updated program in place of this one, with the same options."""
    import sys

    a = RESTART
    argv = [sys.executable, "-m", "comic69", "ui", "--dir", a["dir"], "--port", str(a["port"]), "--host", a["host"], "--no-browser"]
    if a.get("server"):
        a["server"].server_close()
    os.execv(sys.executable, argv)


# ---------------- actions run as jobs ----------------


def job_action(ws: Workspace, slug: str, number: float, action: str, prm: dict) -> Job:
    from ..cli import _rendered_pages
    from ..layout import render_chapter
    from ..script import write_script
    from ..sources import generate_panels
    from ..targets import get_target
    from ..translate import detect, glossary_for, translate_regions, translate_script, typeset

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
        lang = prm.get("lang") or ch.language
        def fn(log):
            if ch.data.get("kind") == "images":
                return [str(p.relative_to(proj.root)) for p in _rendered_pages(ch, lang, "png")]
            paths = render_chapter(ch, lang, "png")
            log(f"Rendered {len(paths)} page(s)")
            return [str(p.relative_to(proj.root)) for p in paths]
        return run_job(f"Render ch {number:g} ({lang})", fn)
    if action == "translate_script":
        to = prm["to"]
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
        to = prm["to"]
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
            fresh.data["pages"] = []
            add_pages(fresh, files, origin="url")
            images = [fresh.panel_path(pn) for *_, pn in fresh.panels() if fresh.panel_path(pn)]
            work, out = fresh.dir / "work" / to, fresh.out_dir(to)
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
            typeset(work, out, (proj.data.get("fonts", {}) or {}).get(to), to, bool(proj.data.get("uppercase")), log=log)
            return to
        return run_job(f"Translate from link · ch {number:g} -> {to}", fn)
    if action == "translate_images":
        to = prm["to"]
        def fn(log):
            images = [ch.panel_path(pn) for *_, pn in ch.panels() if ch.panel_path(pn)]
            work, out = ch.dir / "work" / to, ch.out_dir(to)
            if not prm.get("typeset_only"):
                detect(images, work, prm.get("detector") or "llm", prov, bool(prm.get("rtl")), log=log,
                       to=to, glossary=glossary_for(proj, to))
                n = translate_regions(work, prm.get("from") or ch.language, to, prov, glossary_for(proj, to))
                log(f"Translated {n} text region(s)")
            if out.exists():
                shutil.rmtree(out)
            typeset(work, out, (proj.data.get("fonts", {}) or {}).get(to), to, bool(proj.data.get("uppercase")), log=log)
            return to
        return run_job(f"Translate images ch {number:g} -> {to}", fn)
    if action == "publish":
        lang = prm.get("lang") or ch.language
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
            self.send_header("Content-Disposition", f'attachment; filename="{name}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def body(self) -> bytes:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 500 * 1024 * 1024:
                raise Comic69Error("Upload too large (max 500 MB)")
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
                        given = base64.b64decode(auth[6:]).decode().split(":", 1)[-1]
                        ok = hmac.compare_digest(given, password)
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
                case ["update"] if m == "GET":
                    return check_update()
                case ["update"] if m == "POST":
                    return {"job": run_job("Update comic69", update_self).id}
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
                case ["agents"] if m == "GET":
                    from .. import agents_connect
                    out = agents_connect.status(str(ws.root))
                    out["local"] = local_only
                    out["mangaters_url"] = os.environ.get("MANGATERS_URL", "")
                    return out
                case ["agents", name, action] if m == "POST" and action in ("connect", "disconnect"):
                    from .. import agents_connect
                    if not local_only:
                        raise Comic69Error("Connecting agents only works when comic69 runs on your own computer.")
                    fn = agents_connect.connect if action == "connect" else agents_connect.disconnect
                    return {"ok": True, "where": fn(name, str(ws.root))}
                case ["restart"] if m == "POST":
                    threading.Timer(0.5, restart_self).start()
                    return {"ok": True}
                case ["settings"] if m == "GET":
                    env = ws.read_env()
                    return {k: ({"set": bool(os.environ.get(k))} if secret else {"value": env.get(k, "")}) for k, secret in SETTINGS.items()}
                case ["settings"] if m == "PUT":
                    ws.write_env({k: v for k, v in self.jbody().items() if isinstance(v, str)})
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
                    d["number"] = ch.data.get("number")
                    ch.data = d
                    ch.ensure_ids()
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
                    ch = ws.project(slug).chapter(float(num))
                    ch.ensure_ids()
                    panel = next((pn for *_, pn in ch.panels() if pn["id"] == pid), None)
                    if panel is None:
                        raise Comic69Error(f"No panel {pid}; save the script first")
                    ctype = self.headers.get("Content-Type", "")
                    if ctype.startswith("application/json"):
                        url = self.jbody()["url"]
                        data, name, source = download(url), url.split("?")[0], "url"
                        panel["origin"] = url
                    else:
                        data, name, source = self.body(), q.get("name", ""), "file"
                    dest = save_upload(ch.dir / "panels", pid, data, name)
                    panel["image"] = f"panels/{dest.name}"
                    panel["source"] = source
                    ch.save()
                    return chapter_json(ch)
                case ["projects", slug, "chapters", num, "panels", pid, "image"] if m == "DELETE":
                    ch = ws.project(slug).chapter(float(num))
                    for *_, pn in ch.panels():
                        if pn["id"] == pid and pn.get("image"):
                            (ch.dir / pn["image"]).unlink(missing_ok=True)
                            pn.pop("image")
                    ch.save()
                    return chapter_json(ch)
                case ["projects", slug, "chapters", num, "prompts"]:
                    from ..sources import build_prompt
                    ch = ws.project(slug).chapter(float(num))
                    return {pn["id"]: build_prompt(ch, pn)[0] for *_, pn in ch.panels()}
                case ["projects", slug, "chapters", num, "i18n", lang] if m == "GET":
                    ch = ws.project(slug).chapter(float(num))
                    f = ch.i18n_file(lang)
                    return {"lang": lang, "items": load_yaml(f) if f.exists() else {}}
                case ["projects", slug, "chapters", num, "i18n", lang] if m == "PUT":
                    ch = ws.project(slug).chapter(float(num))
                    if not re.fullmatch(r"[A-Za-z-]{2,8}", lang):
                        raise Comic69Error("Bad language code")
                    save_yaml(ch.i18n_file(lang), {k: v for k, v in self.jbody().items() if str(v).strip()})
                    return {"ok": True}
                case ["projects", slug, "chapters", num, "regions", lang] if m == "GET":
                    ch = ws.project(slug).chapter(float(num))
                    work = ch.dir / "work" / lang
                    pages = []
                    if work.exists():
                        for f in sorted(work.glob("*.json")):
                            d = json.loads(f.read_text(encoding="utf-8"))
                            pages.append({"file": f.name, "image": Path(d["image"]).name, "regions": d["regions"]})
                    return {"pages": pages}
                case ["projects", slug, "chapters", num, "regions", lang] if m == "PUT":
                    ch = ws.project(slug).chapter(float(num))
                    work = ch.dir / "work" / lang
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


def _take_over(port: int, open_browser: bool) -> bool:
    """If comic69 already runs on this port (often an older version left open in another window),
    restart it on the newly installed code instead of starting a second copy on another port."""
    import json as _json
    import urllib.request

    base = f"http://127.0.0.1:{port}/api/"

    def get_version():
        try:
            with urllib.request.urlopen(base + "info", timeout=1.5) as r:
                return _json.loads(r.read().decode()).get("version")
        except Exception:
            return None

    running = get_version()
    if not running:
        return False
    if running != __version__:
        print(f"comic69 {running} is already open; switching it to {__version__}...")
        try:
            req = urllib.request.Request(base + "restart", data=b"{}", method="POST",
                                         headers={"X-Comic69": "1", "Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=3).read()
        except Exception:
            return False
        for _ in range(40):
            time.sleep(0.5)
            if get_version() == __version__:
                break
        else:
            return False
    url = f"http://127.0.0.1:{port}/"
    print(f"comic69 {__version__} is running at {url}\nYou can close this window; the app keeps running in the other one.")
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
    if local_only and _take_over(port, open_browser):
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
    RESTART.update(dir=str(ws.root), port=srv.server_port, host=host, server=srv)
    print(f"comic69 UI: {url}\nComics folder: {ws.root}\nPress Ctrl+C to stop.")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
