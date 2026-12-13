"""Small shared helpers: environment, files, images, HTTP."""
from __future__ import annotations

import base64
import io
import ipaddress
import json
import mimetypes
import os
import re
import socket
import time
import unicodedata
import warnings
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

import requests
import urllib3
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


def max_download_bytes() -> int:
    """Largest single download (COMIC69_MAX_DOWNLOAD_MB, default 100 MB)."""
    try:
        mb = float(os.environ.get("COMIC69_MAX_DOWNLOAD_MB") or 100)
    except ValueError:
        mb = 100
    return int(mb * 1024 * 1024)


def download_deadline() -> float:
    """Seconds one download may take in all (COMIC69_DOWNLOAD_TIMEOUT, default 300)."""
    try:
        return float(os.environ.get("COMIC69_DOWNLOAD_TIMEOUT") or 300)
    except ValueError:
        return 300.0


def command_timeout() -> float:
    """Seconds a COMIC69_*_CMD command may run (COMIC69_CMD_TIMEOUT, default 900)."""
    try:
        return float(os.environ.get("COMIC69_CMD_TIMEOUT") or 900)
    except ValueError:
        return 900.0


def allow_private_urls() -> bool:
    """COMIC69_ALLOW_PRIVATE_URLS=1: links may point at this computer or the local network."""
    return (os.environ.get("COMIC69_ALLOW_PRIVATE_URLS") or "").strip().lower() in ("1", "true", "yes", "on")


_CGNAT = ipaddress.ip_network("100.64.0.0/10")  # carrier-grade NAT, also Tailscale


def _blocked_ip(addr: str) -> bool:
    try:
        ip = ipaddress.ip_address(addr.split("%", 1)[0])
    except ValueError:
        return True
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        elif ip.sixtofour:
            ip = ip.sixtofour
    return (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
            or ip.is_unspecified or (ip.version == 4 and ip in _CGNAT))


def check_public_url(url: str) -> None:
    """Refuse a link unless it is http(s) and every address its host resolves to is public."""
    u = urlparse(url)
    if u.scheme not in ("http", "https"):
        raise Comic69Error(f"BLOCKED_ADDRESS: only http:// and https:// links can be opened ({u.scheme or 'no scheme'})")
    host = u.hostname or ""
    if not host:
        raise Comic69Error("BLOCKED_ADDRESS: the link has no host name")
    try:
        infos = socket.getaddrinfo(host, u.port or (443 if u.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as e:
        raise Comic69Error(f"Can't reach {host}") from e
    if not infos or any(_blocked_ip(info[4][0]) for info in infos):
        raise Comic69Error(f"BLOCKED_ADDRESS: {host} is a private or local address")


def _check_peer(sock, host: str) -> None:
    """Check the address actually connected to (a host can resolve differently a second time)."""
    try:
        peer = sock.getpeername()[0]
    except (OSError, IndexError):
        return
    if _blocked_ip(peer):
        sock.close()
        raise urllib3.exceptions.NewConnectionError(None, f"BLOCKED_ADDRESS: {host} connected to a private or local address")


class _PublicHTTPConnection(urllib3.connection.HTTPConnection):
    def _new_conn(self):
        sock = super()._new_conn()
        _check_peer(sock, self.host)
        return sock


class _PublicHTTPSConnection(urllib3.connection.HTTPSConnection):
    def _new_conn(self):
        sock = super()._new_conn()
        _check_peer(sock, self.host)
        return sock


class _PublicHTTPPool(urllib3.HTTPConnectionPool):
    ConnectionCls = _PublicHTTPConnection


class _PublicHTTPSPool(urllib3.HTTPSConnectionPool):
    ConnectionCls = _PublicHTTPSConnection


class _PublicAdapter(requests.adapters.HTTPAdapter):
    def init_poolmanager(self, *a, **kw):
        super().init_poolmanager(*a, **kw)
        self.poolmanager.pool_classes_by_scheme = {"http": _PublicHTTPPool, "https": _PublicHTTPSPool}


def _get_stream(url: str, public_only: bool, **kw: Any) -> requests.Response:
    # Through a proxy the socket's peer is the proxy, so only the host check before connecting applies.
    if not public_only or requests.utils.get_environ_proxies(url):
        return requests.request("GET", url, stream=True, allow_redirects=False, **kw)
    with requests.Session() as s:
        s.mount("http://", _PublicAdapter())
        s.mount("https://", _PublicAdapter())
        return s.get(url, stream=True, allow_redirects=False, **kw)


def _read_capped(r: requests.Response, url: str, max_bytes: int, deadline: float | None) -> bytes:
    size = r.headers.get("Content-Length", "")
    if size.isdigit() and int(size) > max_bytes:
        r.close()
        raise Comic69Error(f"TOO_LARGE: {url} is over {max_bytes // (1024 * 1024)} MB")
    buf = bytearray()
    try:
        for chunk in r.iter_content(64 * 1024):
            buf += chunk
            if len(buf) > max_bytes:
                raise Comic69Error(f"TOO_LARGE: {url} is over {max_bytes // (1024 * 1024)} MB")
            if deadline is not None and time.monotonic() > deadline:
                raise Comic69Error(f"TIMEOUT: {url} took too long to download")
    except requests.RequestException as e:
        raise Comic69Error(f"GET {url} failed: {e}") from e
    finally:
        r.close()
    return bytes(buf)


_REDIRECTS = (301, 302, 303, 307, 308)


def fetch_url(url: str, *, public_only: bool, headers: dict | None = None, timeout: float = 60,
              max_bytes: int | None = None, deadline: float | None = None, max_redirects: int = 5) -> requests.Response:
    """GET a link someone gave us, read in full but at most max_bytes and until deadline (time.monotonic()).

    public_only: every hop (redirects are followed one by one) must be a public address. The response
    comes back whatever its status; its body is in .content. Errors never include the body.
    """
    max_bytes = max_download_bytes() if max_bytes is None else max_bytes
    deadline = time.monotonic() + download_deadline() if deadline is None else deadline
    hdrs = {"User-Agent": USER_AGENT, **(headers or {})}
    for _ in range(max_redirects + 1):
        if public_only:
            check_public_url(url)
        left = deadline - time.monotonic()
        if left <= 0:
            raise Comic69Error(f"TIMEOUT: {url} took too long to download")
        try:
            r = _get_stream(url, public_only, headers=hdrs, timeout=min(timeout, left))
        except requests.RequestException as e:
            if "BLOCKED_ADDRESS" in str(e):
                raise Comic69Error(f"BLOCKED_ADDRESS: {urlparse(url).hostname} is a private or local address") from None
            raise Comic69Error(f"GET {url} failed: {e}") from e
        location = (getattr(r, "headers", None) or {}).get("Location")
        if r.status_code in _REDIRECTS and location:
            r.close()
            url = urljoin(url, location)
            continue
        if isinstance(r, requests.Response):
            r._content = _read_capped(r, url, max_bytes, deadline)
        return r
    raise Comic69Error(f"TOO_MANY_REDIRECTS: {url}")


def http(method: str, url: str, *, timeout: float = 300, max_bytes: int | None = None, **kw: Any) -> requests.Response:
    """Call an API we chose (provider, Mangaters...). Answers are capped at max_bytes (default: max_download_bytes)."""
    headers = {"User-Agent": USER_AGENT, **kw.pop("headers", {})}
    try:
        r = requests.request(method, url, headers=headers, timeout=timeout, stream=True, **kw)
    except requests.RequestException as e:
        raise Comic69Error(f"{method} {url} failed: {e}") from e
    if isinstance(r, requests.Response):  # (tests stub requests.request with simpler objects)
        r._content = _read_capped(r, url, max_download_bytes() if max_bytes is None else max_bytes, None)
    if r.status_code >= 400:
        body = r.text[:500]
        raise Comic69Error(f"{method} {url} -> HTTP {r.status_code}: {body}")
    return r


def download(url: str, public_only: bool | None = None) -> bytes:
    """Bytes behind a link someone gave us (size and time capped).

    Private and local addresses are refused unless public_only=False, or when public_only is not
    given, COMIC69_ALLOW_PRIVATE_URLS=1 is set.
    """
    guard = (not allow_private_urls()) if public_only is None else public_only
    r = fetch_url(url, public_only=guard, timeout=120)
    if r.status_code >= 400:
        raise Comic69Error(f"GET {url} -> HTTP {r.status_code}")
    return r.content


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
    try:  # a system font name Pillow can find?
        from PIL import ImageFont

        ImageFont.truetype(name, 12)
        return name
    except OSError:
        if name not in _FONT_WARNED:
            _FONT_WARNED.add(name)
            warnings.warn(f"Font '{name}' could not be loaded; using the bundled comic font instead.", stacklevel=2)
        return str(FONTS / bundled[None])


_FONT_WARNED: set[str] = set()


IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


def list_images(folder: Path) -> list[Path]:
    def key(p: Path):
        return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]

    return sorted((p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXTS), key=key)
