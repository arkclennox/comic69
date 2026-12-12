from __future__ import annotations

import json
import mimetypes
import shutil
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from ..util import Comic69Error, env, http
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
        base = (options.get("url") or env("MANGATERS_URL", required=True)).rstrip("/")
        key = options.get("api_key") or env("MANGATERS_API_KEY", required=True)
        return f"{base}/api/v1", {"Authorization": f"Bearer {key}"}

    def publish(self, *, project, chapter, lang, pages, options, log=print):
        cid = options.get("comic_id") or comic_id(project, lang)
        meta = comic_meta(project, lang)
        number = chapter.data.get("number")
        if options.get("dry_run"):
            log(f"[dry-run] comic {cid}: {json.dumps(meta, ensure_ascii=False)}")
            log(f"[dry-run] chapter {number} '{chapter_title(chapter, lang)}' with {len(pages)} page(s): {', '.join(p.name for p in pages)}")
            return f"(dry run) {cid} chapter {number}"
        api, auth = self._api(options)

        r = http("GET", f"{api}/comics?q={cid}", headers=auth).json()
        exists = any(c.get("id") == cid for c in r.get("comics", []))
        if not exists:
            log(f"creating comic {cid}")
            http("POST", f"{api}/comics", headers=auth, json={"id": cid, **meta})
            cover = project.resolve(project.data.get("cover"))
            if cover and cover.exists():
                options = {**options, "cover": True}
        elif options.get("update_meta"):
            http("PATCH", f"{api}/comics/{cid}", headers=auth, json=meta)
        if options.get("cover"):
            cover = project.resolve(project.data.get("cover"))
            if cover and cover.exists():
                log("uploading cover")
                self._put_image(f"{api}/comics/{cid}/cover", auth, cover)

        body = {"number": number, "title": chapter_title(chapter, lang)}
        if options.get("replace"):
            body["replace"] = True
        try:
            http("POST", f"{api}/comics/{cid}/chapters", headers=auth, json=body)
        except Comic69Error as e:
            if "409" in str(e):
                raise Comic69Error(f"Chapter {number} already exists on {cid}. Use --replace to overwrite it.")
            raise
        for i, p in enumerate(pages):
            log(f"page {i + 1}/{len(pages)}")
            self._put_image(f"{api}/comics/{cid}/chapters/{number}/pages/{i}", auth, p)
        if options.get("draft"):
            return f"{api}/comics/{cid}/chapters/{number} (draft)"
        res = http("POST", f"{api}/comics/{cid}/chapters/{number}/publish", headers=auth, json={"pages": len(pages)}).json()
        log(f"published: {res}")
        comic = http("GET", f"{api}/comics/{cid}", headers=auth).json()
        return comic.get("url") or f"{api}/comics/{cid}"

    @staticmethod
    def _put_image(url, auth, path: Path):
        ctype = mimetypes.guess_type(str(path))[0] or "image/png"
        if path.stat().st_size > 20 * 1024 * 1024:
            raise Comic69Error(f"{path} is over 20 MB; export as webp or jpg instead.")
        http("PUT", url, headers={**auth, "Content-Type": ctype}, data=path.read_bytes())


class Folder:
    """Copy pages + metadata.json into a folder (default: ./publish/<comic>/<chapter>)."""

    name = "folder"

    def publish(self, *, project, chapter, lang, pages, options, log=print):
        cid = comic_id(project, lang)
        base = Path(options.get("path") or project.root / "publish")
        dest = base / cid / f"chapter-{chapter.dir.name}"
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        for p in pages:
            shutil.copy2(p, dest / p.name)
        meta = {**comic_meta(project, lang), "id": cid, "chapter": chapter.data.get("number"), "chapter_title": chapter_title(chapter, lang), "language": lang, "pages": [p.name for p in pages]}
        (dest / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(dest)


class CBZ:
    """A .cbz comic archive with ComicInfo.xml, readable by most comic reader apps."""

    name = "cbz"

    def publish(self, *, project, chapter, lang, pages, options, log=print):
        cid = comic_id(project, lang)
        base = Path(options.get("path") or project.root / "publish")
        base.mkdir(parents=True, exist_ok=True)
        dest = base / f"{cid}-ch{chapter.dir.name}.cbz"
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
