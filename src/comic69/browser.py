"""Open a web page in a real (hidden) browser to find comic pages that a site loads with JavaScript.

Used automatically when a plain download of the page finds no comic images. Needs the Playwright
package and a browser: Google Chrome or Microsoft Edge if installed, otherwise Playwright's own
Chromium (downloaded once, ~150 MB). Both are installed on first use without a terminal.
"""
from __future__ import annotations

import subprocess
import sys
import time

from .util import Comic69Error, max_download_bytes

# every <img> in reading order with its real source and size, skipping site chrome
_JS_IMAGES = """() => {
  const out = [];
  for (const img of document.querySelectorAll('img')) {
    if (img.closest('header,footer,nav,aside')) continue;
    const src = img.currentSrc || img.src;
    if (!src || src.startsWith('data:')) continue;
    const r = img.getBoundingClientRect();
    out.push({src, w: img.naturalWidth, h: img.naturalHeight, top: r.top + window.scrollY, left: r.left});
  }
  return out;
}"""


def _launch(p, log, headless=True):
    for channel in ("chrome", "msedge"):
        try:
            return p.chromium.launch(channel=channel, headless=headless)
        except Exception:
            pass
    try:
        return p.chromium.launch(headless=headless)
    except Exception:
        pass
    log("Downloading a browser to read the page, one time only (about 150 MB)...")
    r = subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"],
                       capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or [""]
        raise Comic69Error(f"could not download a browser: {tail[0]}")
    return p.chromium.launch(headless=headless)


def render_images(url: str, log=print, min_w: int = 300, min_h: int = 300, max_pages: int = 400,
                  timeout: float = 120, meta: dict | None = None) -> list[tuple[str, bytes]]:
    """(url, bytes) of the large pictures a page shows once scrolled to the end, in reading order."""
    from .autoinstall import ensure

    ensure({"playwright": "playwright"}, "the page reader", log)
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        out, challenged = _read(p, url, log, min_w, min_h, max_pages, timeout, headless=True, meta=meta)
        if not out and challenged:
            # anti-bot check pages ("Just a moment...") often pass in a normal, visible window
            log("  the site showed a security check; opening a browser window for a moment (you may need to tick a box)")
            out, _ = _read(p, url, log, min_w, min_h, max_pages, timeout, headless=False, meta=meta)
        return out


def _read(p, url, log, min_w, min_h, max_pages, timeout, headless, meta=None):
    seen: dict[str, object] = {}
    browser = _launch(p, log, headless)
    try:
        ctx = browser.new_context(viewport={"width": 1280, "height": 1600}, user_agent=None)
        page = ctx.new_page()
        page.on("response", lambda resp: seen.setdefault(resp.url, resp) if resp.request.resource_type == "image" else None)
        log("Opening the page in a hidden browser...")
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        challenged = _is_challenge(page)
        if challenged:
            # many checks pass on their own after a few seconds; in a visible window the person can help
            for _ in range(15 if headless else 90):
                page.wait_for_timeout(1000)
                if not _is_challenge(page):
                    challenged = False
                    page.wait_for_timeout(3000)
                    break
        # scroll to the end, slowly, so lazy-loaded pages appear; pictures are collected on the way too,
        # because some readers remove pictures that scrolled out of view
        found: dict[str, dict] = {}

        def collect():
            try:
                now = page.evaluate(_JS_IMAGES)
            except Exception:
                return
            for i in now:
                old = found.get(i["src"])
                if old is None:
                    found[i["src"]] = dict(i)
                else:  # keep the first position, the largest size seen
                    old["w"], old["h"] = max(old["w"], i["w"]), max(old["h"], i["h"])

        end = time.time() + timeout
        last_h, still, n = 0, 0, 0
        while time.time() < end:
            page.mouse.wheel(0, 1500)
            page.wait_for_timeout(200)
            n += 1
            if n % 3 == 0:
                collect()
            h = page.evaluate("() => document.documentElement.scrollHeight")
            at_end = page.evaluate("() => window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 5")
            if at_end:
                still = still + 1 if h == last_h else 0
                if still >= 3:
                    break
            last_h = h
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            pass
        collect()
        imgs = [i for i in found.values() if i["w"] >= min_w and i["h"] >= min_h]
        imgs.sort(key=lambda i: (round(i["top"]), i["left"]))
        out, done, failed = [], set(), []
        cap = max_download_bytes()
        for i in imgs:
            src = i["src"]
            if src in done:
                continue
            done.add(src)
            data = None
            resp = seen.get(src)
            if resp is not None:
                try:
                    data = resp.body()
                except Exception:
                    data = None
            if not data:
                try:
                    r = ctx.request.get(src, headers={"Referer": page.url}, timeout=60000)
                    data = r.body() if r.ok else None
                except Exception:
                    data = None
            if data and len(data) > cap:
                data = None
            if data:
                out.append((src, data))
            else:
                failed.append(src)
            if len(out) > max_pages:
                break
        log(f"  browser found {len(out)} comic pages")
        if failed:
            log(f"  WARNING: {len(failed)} picture(s) could not be downloaded, so the chapter may have gaps:")
            for src in failed[:20]:
                log(f"    {src}")
            if len(failed) > 20:
                log(f"    ... and {len(failed) - 20} more")
        return out, challenged
    finally:
        browser.close()


def _is_challenge(page) -> bool:
    try:
        title = (page.title() or "").lower()
        body = page.evaluate("() => (document.body && document.body.innerText || '').slice(0, 2000).toLowerCase()")
    except Exception:
        return False
    marks = ("just a moment", "checking your browser", "verify you are human", "attention required", "ddos-guard")
    return any(m in title or m in body for m in marks)
