"""Small shared helpers: environment, files, images, HTTP."""
from __future__ import annotations

import base64
import io
import json
import mimetypes
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

import requests
from PIL import Image

ASSETS = Path(__file__).parent / "assets"
FONTS = ASSETS / "fonts"
USER_AGENT = "comic69/0.2 (+https://github.com/arkclennox/comic69)"


class Comic69Error(Exception):
    """An error the CLI reports as a plain message, without a traceback."""


def load_dotenv(start: Path | None = None) -> None:
    """Read KEY=VALUE lines from the nearest .env into os.environ (never overrides existing vars)."""
    here = (start or Path.cwd()).resolve()
    for d in [here, *here.parents]:
        f = d / ".env"
        if f.is_file():
            for line in f.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip().removeprefix("export ").strip()
                v = v.strip().strip('"').strip("'")
                os.environ.setdefault(k, v)
            return


def env(name: str, default: str | None = None, required: bool = False) -> str | None:
    v = os.environ.get(name, default)
    if required and not v:
        raise Comic69Error(f"Environment variable {name} is not set (see .env.example).")
    return v


def slugify(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower()
    return t or "comic"


def http(method: str, url: str, *, timeout: float = 300, **kw: Any) -> requests.Response:
    headers = {"User-Agent": USER_AGENT, **kw.pop("headers", {})}
    try:
        r = requests.request(method, url, headers=headers, timeout=timeout, **kw)
    except requests.RequestException as e:
        raise Comic69Error(f"{method} {url} failed: {e}") from e
    if r.status_code >= 400:
        body = r.text[:500]
        raise Comic69Error(f"{method} {url} -> HTTP {r.status_code}: {body}")
    return r


def download(url: str) -> bytes:
    return http("GET", url, timeout=120).content


def image_from_bytes(data: bytes) -> Image.Image:
    im = Image.open(io.BytesIO(data))
    im.load()
    return im


def image_to_bytes(im: Image.Image, fmt: str = "PNG", quality: int = 90) -> bytes:
    buf = io.BytesIO()
    fmt = fmt.upper().replace("JPG", "JPEG")
    if fmt == "JPEG" and im.mode not in ("RGB", "L"):
        im = im.convert("RGB")
    kw: dict[str, Any] = {}
    if fmt in ("JPEG", "WEBP"):
        kw["quality"] = quality
    im.save(buf, fmt, **kw)
    return buf.getvalue()


def b64_image(path: Path) -> tuple[str, str]:
    """Return (mime, base64) for an image file."""
    mime = mimetypes.guess_type(str(path))[0] or "image/png"
    return mime, base64.b64encode(path.read_bytes()).decode()


def b64_pil(im: Image.Image, fmt: str = "PNG") -> tuple[str, str]:
    return f"image/{fmt.lower()}", base64.b64encode(image_to_bytes(im, fmt)).decode()


def extract_json(text: str) -> Any:
    """Parse JSON from a model reply that may wrap it in prose or ``` fences."""
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    for opener, closer in (("[", "]"), ("{", "}")):
        i, j = text.find(opener), text.rfind(closer)
        if i != -1 and j > i:
            try:
                return json.loads(text[i : j + 1])
            except json.JSONDecodeError:
                continue
    return json.loads(text)


def font_path(name: str | None) -> str:
    """Resolve a font: bundled name (comic, comic-regular, sfx), a file path, or a system font name."""
    bundled = {
        None: "ComicNeue-Bold.ttf",
        "": "ComicNeue-Bold.ttf",
        "comic": "ComicNeue-Bold.ttf",
        "comic-regular": "ComicNeue-Regular.ttf",
        "sfx": "Bangers-Regular.ttf",
    }
    if name in bundled:
        return str(FONTS / bundled[name])
    p = Path(name).expanduser()
    if p.is_file():
        return str(p)
    return name  # let Pillow try a system font name


IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


def list_images(folder: Path) -> list[Path]:
    def key(p: Path):
        return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]

    return sorted((p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXTS), key=key)
