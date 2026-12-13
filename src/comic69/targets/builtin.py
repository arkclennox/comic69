from __future__ import annotations

import json
import mimetypes
import re
import shutil
import warnings
import zipfile
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

from ..util import Comic69Error, env, http, slugify
from . import register_target


def comic_meta(project, lang: str) -> dict:
    d = project.data
    base_lang = project.language
    meta = {k: d[k] for k in ("title", "alt", "type", "status", "author", "artist", "genres", "synopsis", "rating") if d.get(k) not in (None, "", [])}
    if lang != base_lang:
        tr = (d.get("translations", {}) or {}).get(lang, {}) or {}
        meta["title"] = tr.get("title") or f"{d.get('title')} ({lang.upper()})"
        if tr.get("synopsis"):
            meta["synopsis"] = tr["synopsis"]
    return meta


def comic_id(project, lang: str) -> str:
    pub = project.data.get("publish", {}) or {}
    if lang != project.language and pub.get("id_suffix_per_language", True):
        return f"{project.id}-{lang.lower()}"
    return project.id


def chapter_title(chapter, lang: str) -> str:
    if lang != chapter.language:
        try:
            t = chapter.translations(lang).get("_title")
            if t:
                return t
        except Comic69Error:
            pass
    return chapter.data.get("title") or ""


class Mangaters:
    """Mangaters agent API (/api/v1). Env: MANGATERS_URL (site origin), MANGATERS_API_KEY (its AGENT_API_KEY).

    Works with any server that implements the same API; read its OpenAPI at <url>/api/v1/openapi.json.
    """

    name = "mangaters"

    def _api(self, options):
        # Only from the environment: comic.yaml can come from someone else, and a url there would
        # send the key to their server.
        if options.get("url") or options.get("api_key"):
            warnings.warn("publish.url / publish.api_key in comic.yaml are ignored; set MANGATERS_URL and "
                          "MANGATERS_API_KEY in the environment instead.", stacklevel=2)
        base = env("MANGATERS_URL", required=True).rstrip("/")
        key = env("MANGATERS_API_KEY", required=True)
        return f"{base}/api/v1", {"Authorization": f"Bearer {key}"}

    def publish(self, *, project, chapter, lang, pages, options, log=print):
        cid = str(options.get("comic_id") or comic_id(project, lang))
        meta = comic_meta(project, lang)
        number = chapter.data.get("number")
        if options.get("dry_run"):
            log(f"[dry-run] comic {cid}: {json.dumps(meta, ensure_ascii=False)}")
            log(f"[dry-run] chapter {number} '{chapter_title(chapter, lang)}' with {len(pages)} page(s): {', '.join(p.name for p in pages)}")
            return f"(dry run) {cid} chapter {number}"
        api, auth = self._api(options)
        c, n = quote(cid, safe=""), quote(str(number), safe="")

        r = http("GET", f"{api}/comics", params={"q": cid}, headers=auth).json()
        exists = any(x.get("id") == cid for x in r.get("comics", []))
        if not exists:
            log(f"creating comic {cid}")
            http("POST", f"{api}/comics", headers=auth, json={"id": cid, **meta})
            cover = project.resolve(project.data.get("cover"))
            if cover and cover.exists():
                options = {**options, "cover": True}
        elif options.get("update_meta"):
            http("PATCH", f"{api}/comics/{c}", headers=auth, json=meta)
        if options.get("cover"):
            cover = project.resolve(project.data.get("cover"))
            if cover and cover.exists():
                log("uploading cover")
                self._put_image(f"{api}/comics/{c}/cover", auth, cover)

        body = {"number": number, "title": chapter_title(chapter, lang)}
        if options.get("replace"):
            body["replace"] = True
        try:
            http("POST", f"{api}/comics/{c}/chapters", headers=auth, json=body)
        except Comic69Error as e:
            if "409" in str(e):
                raise Comic69Error(f"Chapter {number} already exists on {cid}. Use --replace to overwrite it.")
            raise
        for i, p in enumerate(pages):
            log(f"page {i + 1}/{len(pages)}")
            self._put_image(f"{api}/comics/{c}/chapters/{n}/pages/{i}", auth, p)
        if options.get("draft"):
            return f"{api}/comics/{c}/chapters/{n} (draft)"
        res = http("POST", f"{api}/comics/{c}/chapters/{n}/publish", headers=auth, json={"pages": len(pages)}).json()
        log(f"published: {res}")
        comic = http("GET", f"{api}/comics/{c}", headers=auth).json()
        return comic.get("url") or f"{api}/comics/{c}"

    @staticmethod
    def _put_image(url, auth, path: Path):
        ctype = mimetypes.guess_type(str(path))[0] or "image/png"
        if path.stat().st_size > 20 * 1024 * 1024:
            raise Comic69Error(f"{path} is over 20 MB; export as webp or jpg instead.")
        http("PUT", url, headers={**auth, "Content-Type": ctype}, data=path.read_bytes())


MARKER = ".comic69-publish"


def _safe(name: str) -> str:
    """One path segment: letters, digits, '.', '_', '-' only, never '.' or '..'."""
    t = re.sub(r"[^\w.-]+", "-", str(name), flags=re.ASCII).strip(".-")
    return t or slugify(str(name))


def _old_publish(dest: Path, cid: str) -> bool:
    """A folder an older comic69 published (before the marker file): its metadata.json names this comic."""
    try:
        meta = json.loads((dest / "metadata.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(meta, dict) and meta.get("id") == cid and all(f.is_file() for f in dest.iterdir())


def _base_dir(project, options) -> Path:
    """publish.path (or --out); a relative one is inside the comic folder. Default: <comic>/publish."""
    raw = options.get("path")
    if not raw:
        return project.root / "publish"
    p = Path(str(raw)).expanduser()
    return (p if p.is_absolute() else project.root / p).resolve()


class Folder:
    """Copy pages + metadata.json into a folder (default: ./publish/<comic>/<chapter>)."""

    name = "folder"

    def publish(self, *, project, chapter, lang, pages, options, log=print):
        cid = _safe(comic_id(project, lang))
        base = _base_dir(project, options)
        dest = base / cid / f"chapter-{_safe(chapter.dir.name)}"
        if dest.exists():
            # only ever replace a folder this target made itself
            if not ((dest / MARKER).is_file() or _old_publish(dest, cid)):
                raise Comic69Error(f"{dest} already exists and was not made by comic69; move it away or choose another publish path.")
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        (dest / MARKER).write_text("made by comic69 publish --target folder; replaced on the next publish\n", encoding="utf-8")
        for p in pages:
            shutil.copy2(p, dest / p.name)
        meta = {**comic_meta(project, lang), "id": cid, "chapter": chapter.data.get("number"), "chapter_title": chapter_title(chapter, lang), "language": lang, "pages": [p.name for p in pages]}
        (dest / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(dest)


class CBZ:
    """A .cbz comic archive with ComicInfo.xml, readable by most comic reader apps."""

    name = "cbz"

    def publish(self, *, project, chapter, lang, pages, options, log=print):
        cid = _safe(comic_id(project, lang))
        base = _base_dir(project, options)
        base.mkdir(parents=True, exist_ok=True)
        dest = base / f"{cid}-ch{_safe(chapter.dir.name)}.cbz"
        meta = comic_meta(project, lang)
        info = (
            '<?xml version="1.0" encoding="utf-8"?>\n<ComicInfo>\n'
            f"  <Series>{escape(meta.get('title', ''))}</Series>\n"
            f"  <Number>{chapter.data.get('number')}</Number>\n"
            f"  <Title>{escape(chapter_title(chapter, lang))}</Title>\n"
            f"  <Writer>{escape(meta.get('author', ''))}</Writer>\n"
            f"  <Penciller>{escape(meta.get('artist', ''))}</Penciller>\n"
            f"  <Summary>{escape(meta.get('synopsis', ''))}</Summary>\n"
            f"  <Genre>{escape(', '.join(meta.get('genres', [])))}</Genre>\n"
            f"  <LanguageISO>{lang}</LanguageISO>\n"
            f"  <PageCount>{len(pages)}</PageCount>\n"
            f"  <Manga>{'YesAndRightToLeft' if project.data.get('reading') == 'rtl' else 'No'}</Manga>\n"
            "</ComicInfo>\n"
        )
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_STORED) as z:
            z.writestr("ComicInfo.xml", info)
            for p in pages:
                z.write(p, p.name)
        return str(dest)


for _cls in (Mangaters, Folder, CBZ):
    register_target(_cls.name, _cls)
