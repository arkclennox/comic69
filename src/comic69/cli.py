"""comic69 command line. Every step of making, translating and publishing a comic is a command,
so any agent (or person) can drive it. Run `comic69 <command> -h` for details."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from . import __version__
from .project import Project, init_project, save_yaml
from .util import Comic69Error, list_images, load_dotenv


def _proj(args) -> Project:
    return Project.find(args.project)


def _chapter(args):
    return _proj(args).chapter(args.chapter)


def _n(x) -> str:
    """Chapter number for messages: 1.0 -> 1, 10.5 -> 10.5"""
    return str(int(x)) if float(x).is_integer() else str(x)


def _print_json(data) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


# ---------------- project ----------------


def cmd_init(args):
    p = init_project(Path(args.folder), args.title or Path(args.folder).name, args.lang, args.format)
    print(f"Created {p.file}\nNext: edit comic.yaml (style, characters), then: comic69 chapter new 1")


def cmd_status(args):
    p = _proj(args)
    out = {"comic": p.id, "title": p.data.get("title"), "language": p.language, "chapters": []}
    for d in p.chapter_dirs():
        from .project import Chapter

        ch = Chapter(p, d)
        panels = list(ch.panels())
        with_img = sum(1 for *_, pn in panels if (pp := ch.panel_path(pn)) and pp.exists())
        langs = sorted(f.stem for f in (d / "i18n").glob("*.yaml")) if (d / "i18n").exists() else []
        rendered = sorted(x.name for x in (d / "out").iterdir()) if (d / "out").exists() else []
        out["chapters"].append({
            "number": ch.data.get("number"), "title": ch.data.get("title"), "kind": ch.data.get("kind", "script"),
            "pages": len(ch.pages()), "panels": len(panels), "panels_with_image": with_img,
            "translations": langs, "rendered": rendered,
        })
    if args.json:
        _print_json(out)
        return
    print(f"{out['title']} ({out['comic']}), language {out['language']}")
    for c in out["chapters"]:
        print(f"  ch {c['number']}: {c['pages']} page(s), {c['panels_with_image']}/{c['panels']} panels have images, "
              f"translations: {', '.join(c['translations']) or '-'}, rendered: {', '.join(c['rendered']) or '-'}")


def cmd_providers(args):
    from .providers import auto_image, auto_llm, available
    from .providers.agent_cli import detected
    from .targets import _TARGETS, get_target

    try:
        get_target("folder")
    except Comic69Error:
        pass
    _print_json({**available(), "targets": sorted(_TARGETS), "installed_ai_tools": detected(),
                 "default": {"image": auto_image(), "llm": auto_llm()}})


# ---------------- characters ----------------


def cmd_character(args):
    p = _proj(args)
    chars = p.data.setdefault("characters", {}) or {}
    p.data["characters"] = chars
    c = chars.setdefault(args.id, {})
    if args.name:
        c["name"] = args.name
    c.setdefault("name", args.id)
    if args.description:
        c["description"] = args.description
    refs = c.setdefault("refs", [])
    if args.ref:
        src = Path(args.ref).expanduser()
        if not src.exists():
            raise Comic69Error(f"File not found: {src}")
        dest = p.root / "characters" / f"{args.id}{src.suffix.lower()}"
        dest.parent.mkdir(exist_ok=True)
        if src.resolve() != dest.resolve():
            shutil.copy2(src, dest)
        rel = str(dest.relative_to(p.root))
        if rel not in refs:
            refs.append(rel)
    if args.generate:
        from .providers import image_provider

        prov = image_provider(args.provider or p.data.get("image_provider"))
        prompt = (f"{p.data.get('style', '')}. Character reference sheet of {c['name']}: {c.get('description', '')}. "
                  "Full body front view, plain white background, consistent design, no text.")
        im = prov.generate(prompt, width=1024, height=1536, negative=p.data.get("negative", ""))
        dest = p.root / "characters" / f"{args.id}.png"
        dest.parent.mkdir(exist_ok=True)
        im.convert("RGB").save(dest)
        rel = str(dest.relative_to(p.root))
        if rel not in refs:
            refs.append(rel)
        print(f"Generated reference: {dest}")
    p.save()
    print(f"Character '{args.id}' saved in comic.yaml")


# ---------------- chapters & script ----------------


def cmd_chapter_new(args):
    ch = _proj(args).new_chapter(args.number, args.title or "", args.pages)
    print(f"Created {ch.file}\nNext: write the script there, or: comic69 script write --chapter {_n(args.number)} --idea \"...\"")


def cmd_chapter_from_link(args):
    from .fetch import fetch_pages
    from .web.server import add_pages

    p = _proj(args)
    try:
        ch = p.chapter(args.number)
    except Comic69Error:
        ch = p.new_chapter(args.number, args.title or "", 0)
    if args.title:
        ch.data["title"] = args.title
    ch.data["kind"] = "images"
    if args.lang:
        ch.data["language"] = args.lang
    files = fetch_pages(args.links, log=lambda m: print(m, file=sys.stderr))
    add_pages(ch, files, origin="url")
    print(f"Added {len(files)} pages to chapter {_n(args.number)}")


def cmd_chapter_from_images(args):
    from .sources import chapter_from_images

    p = _proj(args)
    try:
        ch = p.chapter(args.number)
    except Comic69Error:
        ch = p.new_chapter(args.number, args.title or "", 0)
    if args.title:
        ch.data["title"] = args.title
    ch.data["kind"] = "images"
    if args.lang:
        ch.data["language"] = args.lang
    n = chapter_from_images(ch, Path(args.folder), per_page=1)
    print(f"Chapter {_n(args.number)}: imported {n} page image(s) into {ch.dir}")


def cmd_script_write(args):
    from .script import write_script

    ch = _chapter(args)
    idea = Path(args.idea_file).read_text(encoding="utf-8") if args.idea_file else args.idea
    if not idea:
        raise Comic69Error("Give --idea or --idea-file")
    write_script(ch, idea, args.pages, args.provider, args.panels)
    print(f"Script written to {ch.file} ({len(ch.pages())} page(s), {sum(1 for _ in ch.panels())} panels). Review and edit it before generating art.")


def cmd_script_check(args):
    ch = _chapter(args)
    changed = ch.ensure_ids()
    chars = ch.project.characters()
    problems = []
    for pi, ki, panel in ch.panels():
        if not (panel.get("description") or panel.get("prompt") or panel.get("image")):
            problems.append(f"{panel['id']}: empty panel: write a description (or add an image)")
        for cid in panel.get("characters", []) or []:
            if cid not in chars:
                problems.append(f"{panel['id']}: unknown character '{cid}' (add it: comic69 character add {cid} ...)")
        for b in panel.get("balloons", []) or []:
            if (b.get("type") or "speech") not in ("speech", "thought", "shout", "whisper", "caption", "narration", "sfx"):
                problems.append(f"{b['id']}: unknown balloon type '{b.get('type')}'")
            if len(str(b.get("text", ""))) > 160:
                problems.append(f"{b['id']}: long text ({len(b['text'])} chars) may not fit a balloon")
    if changed:
        ch.save()
    print("\n".join(problems) if problems else "Script looks fine.")
    if problems:
        sys.exit(1)


# ---------------- panels ----------------


def cmd_panels_generate(args):
    from .sources import generate_panels

    ch = _chapter(args)
    done = generate_panels(ch, args.provider, args.only, args.force, args.seed)
    print(f"Generated {len(done)} panel image(s).")


def cmd_panels_prompts(args):
    from .sources import export_prompts

    items = export_prompts(_chapter(args), args.only, args.force)
    _print_json(items)


def cmd_panels_import(args):
    from .sources import import_panel

    dest = import_panel(_chapter(args), args.panel, args.source)
    print(f"Saved {dest}")


def cmd_panels_sync(args):
    from .sources import sync_panel_files

    n = sync_panel_files(_chapter(args))
    print(f"Linked {n} panel image(s) found in panels/.")


# ---------------- render / export ----------------


def _rendered_pages(ch, lang: str, fmt: str, render: bool = True) -> list[Path]:
    from .layout import render_chapter

    if ch.data.get("kind") == "images":
        if lang == ch.language:
            return [ch.panel_path(pn) for *_, pn in ch.panels() if ch.panel_path(pn)]
        out = ch.out_dir(lang)
        pages = list_images(out) if out.exists() else []
        if not pages:
            raise Comic69Error(f"No translated pages for '{lang}'. Run: comic69 translate images --chapter {ch.data.get('number')} --to {lang}")
        return pages
    if not render:
        out = ch.out_dir(lang)
        pages = list_images(out) if out.exists() else []
        if pages:
            return pages
    return render_chapter(ch, lang, fmt)


def cmd_render(args):
    ch = _chapter(args)
    lang = args.lang or ch.language
    if ch.data.get("kind") == "images":
        raise Comic69Error("This chapter was imported from finished images; use 'translate images --chapter' to make other languages.")
    from .layout import render_chapter

    paths = render_chapter(ch, lang, args.format, Path(args.out) if args.out else None, letter=not args.no_letter)
    print(f"Rendered {len(paths)} page(s) to {paths[0].parent if paths else '-'}")


def cmd_export(args):
    from .targets import get_target

    ch = _chapter(args)
    lang = args.lang or ch.language
    pages = _rendered_pages(ch, lang, args.format)
    if args.as_ == "pdf":
        from PIL import Image

        dest = Path(args.out or ch.project.root / "publish" / f"{ch.project.id}-{lang}-ch{ch.dir.name}.pdf")
        dest.parent.mkdir(parents=True, exist_ok=True)
        ims = [Image.open(p).convert("RGB") for p in pages]
        ims[0].save(dest, save_all=True, append_images=ims[1:])
        print(f"Wrote {dest}")
        return
    where = get_target(args.as_).publish(project=ch.project, chapter=ch, lang=lang, pages=pages, options={"path": args.out})
    print(f"Wrote {where}")


def cmd_publish(args):
    from .targets import get_target

    ch = _chapter(args)
    p = ch.project
    lang = args.lang or ch.language
    pub = p.data.get("publish", {}) or {}
    target = args.target or pub.get("target") or "mangaters"
    pages = _rendered_pages(ch, lang, args.format or pub.get("format", "webp"), render=not args.no_render)
    opts = {**pub, "replace": args.replace, "draft": args.draft, "dry_run": args.dry_run, "cover": args.cover, "update_meta": args.update_meta}
    if args.comic_id:
        opts["comic_id"] = args.comic_id
    where = get_target(target).publish(project=p, chapter=ch, lang=lang, pages=pages, options=opts)
    print(f"Done: {where}")


# ---------------- translation ----------------


def cmd_translate_script(args):
    from .translate import export_script_job, import_script_job, translate_script

    ch = _chapter(args)
    if not args.to and not args.import_:
        raise Comic69Error("Give --to LANG")
    if args.import_:
        f = import_script_job(ch, Path(args.import_))
    elif args.export:
        f = export_script_job(ch, args.to)
        print(f"Job written to {f}. Fill each 'translation', then run with --import {f}")
        return
    else:
        f = translate_script(ch, args.to, args.provider)
    print(f"Translation saved to {f}. Render it with: comic69 render --chapter {_n(args.chapter)} --lang {f.stem}")


def cmd_translate_images(args):
    from .lettering import Style  # noqa: F401
    from .translate import detect, images_in, translate_regions, typeset, glossary_for

    proj = None
    if args.chapter is not None:
        proj = _proj(args)
        ch = proj.chapter(args.chapter)
        images = [ch.panel_path(pn) for *_, pn in ch.panels() if ch.panel_path(pn)]
        src = args.from_ or ch.language
        work = Path(args.work) if args.work else ch.dir / "work" / args.to
        out = Path(args.out) if args.out else ch.out_dir(args.to)
    else:
        if not args.input:
            raise Comic69Error("Give an image/folder, or --chapter N inside a project")
        images = images_in(Path(args.input))
        src = args.from_ or "auto"
        base = Path(args.input) if Path(args.input).is_dir() else Path(args.input).parent
        work = Path(args.work) if args.work else base / f"comic69-work-{args.to}"
        out = Path(args.out) if args.out else base / f"translated-{args.to}"
        try:
            proj = Project.find(base)
        except Comic69Error:
            proj = None
    steps = set((args.steps or "detect,translate,typeset").split(","))
    if "detect" in steps:
        detect(images, work, args.detector, args.provider, args.rtl, to=args.to if "translate" in steps else None,
               glossary=glossary_for(proj, args.to) if proj else None)
        if args.detector == "agent":
            print(f"Detection jobs written to {work}/*.json. Fill 'regions' (with 'translation'), then run again with --steps typeset")
            return
    if "translate" in steps:
        gl = glossary_for(proj, args.to) if proj else {}
        n = translate_regions(work, src, args.to, args.provider, gl)
        print(f"Translated {n} text region(s).")
    if "typeset" in steps:
        font = args.font
        if not font and proj:
            font = (proj.data.get("fonts", {}) or {}).get(args.to)
        typeset(work, out, font, args.to, args.uppercase)
        print(f"Translated pages in {out}")


def cmd_mcp(args):
    from .mcp_server import serve, serve_http

    if args.http:
        serve_http(args.dir, args.host, args.port)
    else:
        serve(args.dir)


def cmd_agents(args):
    from . import agents_connect as ac

    if args.connect:
        print(ac.connect(args.connect, args.dir))
    elif args.disconnect:
        print(ac.disconnect(args.disconnect, args.dir))
    else:
        _print_json(ac.status(args.dir))


def cmd_ui(args):
    from .web.server import serve

    serve(args.dir, args.port, not args.no_browser, args.host)


# ---------------- parser ----------------


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="comic69", description="Make, translate and publish comics. Works with any agent.")
    ap.add_argument("--version", action="version", version=f"comic69 {__version__}")
    ap.add_argument("-C", "--project", default=None, help="project folder (default: search upward from the current folder)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def chap(p, required=True):
        p.add_argument("--chapter", "-c", type=float, required=required, help="chapter number")

    s = sub.add_parser("init", help="create a comic project folder")
    s.add_argument("folder")
    s.add_argument("--title")
    s.add_argument("--lang", default="en", help="language the comic is written in (default en)")
    s.add_argument("--format", choices=["webtoon", "page"], default="webtoon")
    s.set_defaults(fn=cmd_init)

    s = sub.add_parser("status", help="show chapters and progress")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_status)

    s = sub.add_parser("providers", help="list image/LLM providers and publish targets")
    s.set_defaults(fn=cmd_providers)

    s = sub.add_parser("character", help="add or update a character (description and reference image)")
    s.add_argument("id")
    s.add_argument("--name")
    s.add_argument("--description")
    s.add_argument("--ref", help="your own reference picture of the character")
    s.add_argument("--generate", action="store_true", help="generate a reference sheet with the image provider")
    s.add_argument("--provider")
    s.set_defaults(fn=cmd_character)

    chp = sub.add_parser("chapter", help="create chapters").add_subparsers(dest="sub", required=True)
    s = chp.add_parser("new", help="new chapter with an empty script")
    s.add_argument("number", type=float)
    s.add_argument("--title")
    s.add_argument("--pages", type=int, default=1)
    s.set_defaults(fn=cmd_chapter_new)
    s = chp.add_parser("from-images", help="make a chapter from a folder of finished pages (to translate/publish)")
    s.add_argument("number", type=float)
    s.add_argument("folder")
    s.add_argument("--title")
    s.add_argument("--lang", help="language of the text in these images")
    s.set_defaults(fn=cmd_chapter_from_images)
    s = chp.add_parser("from-link", help="add finished pages from links: images, a ZIP/CBZ, Drive/Dropbox, or a web page")
    s.add_argument("number", type=float)
    s.add_argument("links", nargs="+")
    s.add_argument("--title")
    s.add_argument("--lang", help="language of the text in these images")
    s.set_defaults(fn=cmd_chapter_from_link)

    scp = sub.add_parser("script", help="write or check a chapter script").add_subparsers(dest="sub", required=True)
    s = scp.add_parser("write", help="draft the script from an idea with an LLM provider")
    chap(s)
    s.add_argument("--idea")
    s.add_argument("--idea-file")
    s.add_argument("--pages", type=int, default=3)
    s.add_argument("--panels", default="3-5", help="panels per page, e.g. 4 or 3-5")
    s.add_argument("--provider")
    s.set_defaults(fn=cmd_script_write)
    s = scp.add_parser("check", help="validate the script and assign ids")
    chap(s)
    s.set_defaults(fn=cmd_script_check)

    pnp = sub.add_parser("panels", help="panel images: generate, import, or hand off to your agent").add_subparsers(dest="sub", required=True)
    s = pnp.add_parser("generate", help="generate missing panel images with an image provider")
    chap(s)
    s.add_argument("--provider")
    s.add_argument("--only", nargs="*", help="panel ids")
    s.add_argument("--force", action="store_true", help="regenerate even if an image exists")
    s.add_argument("--seed", type=int)
    s.set_defaults(fn=cmd_panels_generate)
    s = pnp.add_parser("prompts", help="print the prompts as JSON so your agent can make the images itself")
    chap(s)
    s.add_argument("--only", nargs="*")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_panels_prompts)
    s = pnp.add_parser("import", help="use your own drawing (file) or an image URL for a panel")
    chap(s)
    s.add_argument("panel", help="panel id, e.g. p1-2")
    s.add_argument("source", help="file path or http(s) URL")
    s.set_defaults(fn=cmd_panels_import)
    s = pnp.add_parser("sync", help="link images dropped into panels/<id>.png")
    chap(s)
    s.set_defaults(fn=cmd_panels_sync)

    s = sub.add_parser("render", help="lay out pages and letter balloons")
    chap(s)
    s.add_argument("--lang", help="language to letter (needs a translation unless it is the comic's language)")
    s.add_argument("--format", default="png", choices=["png", "webp", "jpg"])
    s.add_argument("--out")
    s.add_argument("--no-letter", action="store_true", help="art only, no balloons")
    s.set_defaults(fn=cmd_render)

    s = sub.add_parser("export", help="export a chapter as cbz, pdf or a folder")
    chap(s)
    s.add_argument("--lang")
    s.add_argument("--as", dest="as_", choices=["cbz", "pdf", "folder"], default="cbz")
    s.add_argument("--format", default="png", choices=["png", "webp", "jpg"])
    s.add_argument("--out")
    s.set_defaults(fn=cmd_export)

    s = sub.add_parser("publish", help="publish a chapter to a target (default: mangaters)")
    chap(s)
    s.add_argument("--lang")
    s.add_argument("--target", help="mangaters | folder | cbz | your plugin")
    s.add_argument("--comic-id", help="override the comic id/slug on the target")
    s.add_argument("--format", choices=["png", "webp", "jpg"], help="page format (default webp)")
    s.add_argument("--replace", action="store_true", help="replace the chapter if it already exists")
    s.add_argument("--draft", action="store_true", help="upload but do not publish")
    s.add_argument("--cover", action="store_true", help="upload comic.yaml's cover too")
    s.add_argument("--update-meta", action="store_true", help="push title/synopsis/genres changes")
    s.add_argument("--no-render", action="store_true", help="use pages already in out/<lang>/")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_publish)

    s = sub.add_parser("ui", help="open the web interface in your browser")
    s.add_argument("--dir", help="folder where comics are kept (default ~/comic69 or $COMIC69_HOME)")
    s.add_argument("--port", type=int, default=6969)
    s.add_argument("--host", default="127.0.0.1", help="0.0.0.0 to serve other machines (needs COMIC69_UI_PASSWORD)")
    s.add_argument("--no-browser", action="store_true")
    s.set_defaults(fn=cmd_ui)

    s = sub.add_parser("mcp", help="run as an MCP server (stdio) so AI agents can use comic69 from their own chat")
    s.add_argument("--dir", help="folder where comics are kept (default ~/comic69 or $COMIC69_HOME)")
    s.add_argument("--http", action="store_true", help="serve Streamable HTTP at /mcp instead of stdio")
    s.add_argument("--host", default="127.0.0.1", help="with --http: 0.0.0.0 to serve other machines (needs COMIC69_MCP_TOKEN)")
    s.add_argument("--port", type=int, default=6970)
    s.set_defaults(fn=cmd_mcp)

    s = sub.add_parser("agents", help="connect comic69 to AI agents on this computer (Claude Code, Codex, Gemini CLI, OpenCode...)")
    s.add_argument("--connect", metavar="AGENT", help="add comic69 to that agent's MCP settings")
    s.add_argument("--disconnect", metavar="AGENT", help="remove comic69 from that agent's MCP settings")
    s.add_argument("--dir", help="comics folder the agent should use (default ~/comic69 or $COMIC69_HOME)")
    s.set_defaults(fn=cmd_agents)

    trp = sub.add_parser("translate", help="translate a script, or finished comic images").add_subparsers(dest="sub", required=True)
    s = trp.add_parser("script", help="translate balloon text of a chapter made with comic69")
    chap(s)
    s.add_argument("--to", help="target language code, e.g. en, id, ja (not needed with --import)")
    s.add_argument("--provider", help="openai | anthropic | gemini | command")
    s.add_argument("--export", action="store_true", help="write a JSON job for your agent to translate")
    s.add_argument("--import", dest="import_", help="read a filled-in JSON job")
    s.set_defaults(fn=cmd_translate_script)
    s = trp.add_parser("images", help="translate finished comic pages: detect text, translate, clean, re-letter")
    s.add_argument("input", nargs="?", help="image file or folder (or use --chapter in a project)")
    chap(s, required=False)
    s.add_argument("--to", required=True)
    s.add_argument("--from", dest="from_", help="source language (default: auto / chapter language)")
    s.add_argument("--provider", help="vision LLM for reading + translating: openai | anthropic | gemini | command")
    s.add_argument("--detector", choices=["llm", "local", "agent"], default="llm",
                   help="llm: vision model finds text; local: RT-DETR detector (pip install comic69[local]); agent: write jobs for your agent")
    s.add_argument("--steps", help="comma list of detect,translate,typeset (default all)")
    s.add_argument("--work", help="folder for the per-page JSON (default next to the input)")
    s.add_argument("--out")
    s.add_argument("--font", help="font file for the target language (needed for CJK/Thai/Arabic)")
    s.add_argument("--rtl", action="store_true", help="right-to-left reading order (manga)")
    s.add_argument("--uppercase", action="store_true")
    s.set_defaults(fn=cmd_translate_images)
    return ap


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    args = build_parser().parse_args(argv)
    try:
        args.fn(args)
    except Comic69Error as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
