"""Get finished comic pages from links: image URLs, .zip/.cbz URLs, Google Drive / Dropbox share
links, or a web page that shows the chapter (its images are collected in reading order).

Only fetch comics you have the right to translate or republish.
"""
from __future__ import annotations

import io
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

from PIL import Image

from .util import Comic69Error, check_public_url, download_deadline, fetch_url

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36 comic69"
MAX_PAGES = 400
MIN_W, MIN_H = 300, 300  # smaller pictures on a page are icons, avatars, banners


def split_links(text: str) -> list[str]:
    return [u for u in re.findall(r"https?://[^\s<>\"']+", text or "")]


def normalize(url: str) -> str:
    """Turn share links into direct downloads."""
    m = re.match(r"https://drive\.google\.com/(?:file/d/|open\?id=|uc\?(?:export=download&)?id=)([\w-]+)", url)
    if m:
        return f"https://drive.usercontent.google.com/download?id={m.group(1)}&export=download&confirm=t"
    if "drive.google.com/drive/folders/" in url:
        raise Comic69Error("FOLDER_LINK: Google Drive folder links can't be read. Share a ZIP file, or the link to each image.")
    if re.match(r"https://(www\.)?dropbox\.com/", url):
        url = re.sub(r"([?&])dl=0", r"\1dl=1", url)
        if "dl=1" not in url:
            url += ("&" if "?" in url else "?") + "dl=1"
    return url


def _check_public(url: str) -> None:
    check_public_url(url)


def max_total_bytes() -> int:
    """All pages of one link together (COMIC69_MAX_FETCH_TOTAL_MB, default 1024 MB)."""
    try:
        mb = float(os.environ.get("COMIC69_MAX_FETCH_TOTAL_MB") or 1024)
    except ValueError:
        mb = 1024
    return int(mb * 1024 * 1024)


def _get(url: str, referer: str | None, public_only: bool, deadline: float | None = None):
    """Download one link (size and time capped; with public_only every redirect hop is checked too)."""
    headers = {"User-Agent": UA, "Accept": "text/html,image/avif,image/webp,image/*,*/*;q=0.8"}
    if referer:
        headers["Referer"] = referer
    try:
        r = fetch_url(url, public_only=public_only, headers=headers, timeout=60, deadline=deadline)
    except Comic69Error as e:
        if str(e).startswith(("BLOCKED_ADDRESS", "TOO_LARGE", "TIMEOUT", "TOO_MANY_REDIRECTS", "Can't reach")):
            raise
        raise Comic69Error(f"Couldn't open {url}: {e}") from e
    if r.status_code in (401, 403):
        raise Comic69Error(f"BLOCKED: {urlparse(url).hostname} refused the download ({r.status_code}).")
    if r.status_code in (404, 410):
        raise Comic69Error(f"NOT_FOUND: {url} does not exist ({r.status_code}).")
    if r.status_code >= 400:
        raise Comic69Error(f"{url} answered {r.status_code}")
    return r


class _Images(HTMLParser):
    ATTRS = ("data-src", "data-lazy-src", "data-original", "data-url", "data-lazy", "data-echo", "src")

    def __init__(self):
        super().__init__()
        self.urls: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("header", "footer", "nav", "aside"):
            self._skip += 1
        if tag not in ("img", "source") or self._skip:
            return
        url = next((a[k] for k in self.ATTRS if a.get(k) and not a[k].startswith("data:")), None)
        if not url and (a.get("srcset") or a.get("data-srcset")):
            parts = [p.strip().split(" ")[0] for p in (a.get("data-srcset") or a.get("srcset") or "").split(",") if p.strip()]
            url = parts[-1] if parts else None
        if url:
            self.urls.append(url.strip())

    def handle_endtag(self, tag):
        if tag in ("header", "footer", "nav", "aside") and self._skip:
            self._skip -= 1


def images_in_page(html: str, base: str) -> list[str]:
    p = _Images()
    p.feed(html)
    out, seen = [], set()
    for u in p.urls:
        full = urljoin(base, u)
        if full in seen or urlparse(full).scheme not in ("http", "https") or re.search(r"\.svg(\?|$)", full, re.I):
            continue
        seen.add(full)
        out.append(full)
    return out


def _is_image(data: bytes) -> tuple[int, int] | None:
    try:
        with Image.open(io.BytesIO(data)) as im:
            return im.size
    except Exception:
        return None


def _name(url: str, i: int) -> str:
    stem = Path(urlparse(url).path).name or f"page{i}"
    return f"{i:03d}-{stem}"[:80]


def _with_browser(url: str, start: int, log, public_only: bool, meta: dict | None = None) -> list[tuple[str, bytes]]:
    """Fallback for sites that build the page with JavaScript: read it in a hidden browser."""
    no = Comic69Error("NO_IMAGES: no comic pages found on that web page. The site may load them with "
                      "JavaScript or block downloads.")
    if public_only:  # server mode: no browser, it could be pointed at private addresses
        raise no
    log("  no pictures in the page source; reading it in a hidden browser (the site may use JavaScript)")
    from .browser import render_images

    try:
        found = render_images(url, log, MIN_W, MIN_H, MAX_PAGES, meta=meta)
    except Comic69Error as e:
        log(f"  hidden browser not available: {e}")
        raise Comic69Error(f"BROWSER_UNAVAILABLE: Could not start the hidden browser: {e}") from None
    except Exception as e:
        log(f"  hidden browser failed: {e}")
        raise Comic69Error(f"BROWSER_UNAVAILABLE: The hidden browser failed: {e}") from None
    if not found:
        raise no
    return [(_name(u, start + i + 1), d) for i, (u, d) in enumerate(found)]


def page_title(raw: str) -> str:
    """'Chapter 12 - My Comic | SomeSite' -> 'Chapter 12 - My Comic' (drops the site name)."""
    import html

    t = re.sub(r"\s+", " ", html.unescape(raw or "")).strip()
    parts = re.split(r"\s[|–—]\s", t)
    return (parts[0] if len(parts) > 1 and len(parts[0]) >= 4 else t)[:90]


def fetch_pages(links: str | list[str], log=print, public_only: bool = False, meta: dict | None = None) -> list[tuple[str, bytes]]:
    """Every page found behind the links, in order, as (file name, bytes). meta gets the first web page's title."""
    meta = {} if meta is None else meta
    from .web.server import unzip_images

    urls = split_links(links) if isinstance(links, str) else links
    if not urls:
        raise Comic69Error("NO_LINK: paste at least one link that starts with http:// or https://")
    pages: list[tuple[str, bytes]] = []
    for url in urls:
        url = normalize(url)
        log(f"Opening {url}")
        try:
            r = _get(url, None, public_only)
        except Comic69Error as e:
            if not str(e).startswith("BLOCKED") or public_only:
                raise
            log("  the site refused a plain download; trying a hidden browser")
            pages += _with_browser(url, len(pages), log, public_only, meta)
            continue
        data, ctype = r.content, r.headers.get("Content-Type", "").lower()
        if data[:2] == b"PK":
            found = unzip_images(data)
            log(f"  archive: {len(found)} images")
            pages += found
        elif _is_image(data):
            pages.append((_name(url, len(pages) + 1), data))
        elif "html" in ctype or data.lstrip()[:1] == b"<":
            m = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.S | re.I)
            if m and not meta.get("title"):
                meta["title"] = page_title(m.group(1))
            cands = images_in_page(r.text, r.url)[: MAX_PAGES * 2]
            log(f"  web page: {len(cands)} pictures, downloading...")

            # the whole page of pictures shares one deadline and one size budget
            until = time.monotonic() + max(download_deadline(), 60) * 4
            budget = {"left": max_total_bytes()}

            def grab(u):
                if budget["left"] <= 0:
                    return u, None, "the chapter is over the total size limit"
                try:
                    d = _get(u, r.url, public_only, deadline=until).content
                except Comic69Error as e:
                    return u, None, str(e)
                budget["left"] -= len(d)
                return u, d, None

            with ThreadPoolExecutor(8) as pool:
                got = list(pool.map(grab, cands))
            if budget["left"] < 0:
                raise Comic69Error(f"TOO_LARGE: the pictures on {url} are over {max_total_bytes() // (1024 * 1024)} MB in all")
            kept, failed = 0, []
            for u, d, err in got:
                if err:
                    failed.append((u, err))
                    continue
                size = d and _is_image(d)
                if size and size[0] >= MIN_W and size[1] >= MIN_H:
                    pages.append((_name(u, len(pages) + 1), d))
                    kept += 1
            log(f"  kept {kept} comic pages (skipped small pictures such as icons)")
            if failed:
                log(f"  WARNING: {len(failed)} picture(s) could not be downloaded, so the chapter may have gaps:")
                for u, err in failed[:20]:
                    log(f"    {u} ({err})")
                if len(failed) > 20:
                    log(f"    ... and {len(failed) - 20} more")
            if not kept:
                pages += _with_browser(url, len(pages), log, public_only, meta)
        else:
            raise Comic69Error(f"NOT_COMIC: {url} is not an image, a ZIP/CBZ, or a web page with images.")
        if len(pages) > MAX_PAGES:
            raise Comic69Error(f"More than {MAX_PAGES} pages; split it into chapters.")
    return pages
