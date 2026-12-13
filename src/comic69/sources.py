"""Where panel pictures come from: AI generation, your own files, URLs, or a whole folder."""
from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image

from .layout import panel_size
from .project import Chapter
from .providers import image_provider
from .util import Comic69Error, download, image_from_bytes, list_images


def build_prompt(ch: Chapter, panel: dict) -> tuple[str, str, list[Path]]:
    """Compose the full image prompt for a panel: style + scene + character descriptions."""
    proj = ch.project
    chars = proj.characters()
    parts = []
    if style := (ch.data.get("style") or proj.data.get("style")):
        parts.append(style.strip().rstrip("."))
    if shot := panel.get("shot"):
        parts.append(f"{shot} shot")
    parts.append((panel.get("prompt") or panel.get("description") or "").strip().rstrip("."))
    refs: list[Path] = []
    who = []
    for cid in panel.get("characters", []) or []:
        c = chars.get(cid)
        if not c:
            continue
        who.append(f"{c.get('name', cid)}: {c.get('description', '').strip()}")
        for r in c.get("refs", []) or []:
            p = proj.resolve(r)
            if p and p.exists():
                refs.append(p)
    if who:
        parts.append("Characters - " + "; ".join(who))
    for r in proj.data.get("style_refs", []) or []:
        p = proj.resolve(r)
        if p and p.exists():
            refs.append(p)
    parts.append("single comic panel, no text, no speech bubbles, no captions")
    negative = ch.data.get("negative") or proj.data.get("negative") or ""
    return ". ".join(p for p in parts if p), negative, refs


def _store(ch: Chapter, panel: dict, im: Image.Image) -> Path:
    rel = f"panels/{panel['id']}.png"
    dest = ch.dir / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(dest)
    panel["image"] = rel
    return dest


def select_panels(ch: Chapter, ids: list[str] | None, missing_only: bool):
    ch.ensure_ids()
    for pi, ki, panel in ch.panels():
        if ids and panel["id"] not in ids:
            continue
        if missing_only and (p := ch.panel_path(panel)) and p.exists():
            continue
        yield pi, ki, panel


def generate_panels(
    ch: Chapter,
    provider: str | None = None,
    ids: list[str] | None = None,
    force: bool = False,
    seed: int | None = None,
    log=print,
) -> list[Path]:
    prov_name = provider or ch.project.data.get("image_provider")
    prov = image_provider(prov_name)
    done = []
    for pi, ki, panel in list(select_panels(ch, ids, missing_only=not force)):
        if panel.get("source") in ("file", "url") and not force:
            continue
        w, h = panel_size(ch, pi, ki)
        prompt, negative, refs = build_prompt(ch, panel)
        log(f"[{prov.name}] {panel['id']} ({w}x{h}) ...")
        im = prov.generate(prompt, width=w, height=h, negative=negative, refs=refs, seed=panel.get("seed", seed))
        panel["source"] = "ai"
        panel["provider"] = prov.name
        done.append(_store(ch, panel, im))
        ch.save()  # save after each panel so an interrupted run keeps its progress
    return done


def export_prompts(ch: Chapter, ids: list[str] | None = None, force: bool = False) -> list[dict]:
    """Prompts for an agent that makes images with its own tools; it saves each to `save_to`."""
    out = []
    for pi, ki, panel in select_panels(ch, ids, missing_only=not force):
        w, h = panel_size(ch, pi, ki)
        prompt, negative, refs = build_prompt(ch, panel)
        out.append(
            {
                "panel": panel["id"],
                "width": w,
                "height": h,
                "prompt": prompt,
                "negative": negative,
                "references": [str(r) for r in refs],
                "save_to": str(ch.dir / "panels" / f"{panel['id']}.png"),
            }
        )
    ch.save()
    return out


def import_panel(ch: Chapter, panel_id: str, src: str, public_only: bool | None = None) -> Path:
    ch.ensure_ids()
    for _, _, panel in ch.panels():
        if panel["id"] == panel_id:
            if src.startswith(("http://", "https://")):
                im = image_from_bytes(download(src, public_only=public_only))
                panel["source"] = "url"
                panel["origin"] = src
            else:
                p = Path(src).expanduser()
                if not p.exists():
                    raise Comic69Error(f"File not found: {p}")
                im = Image.open(p)
                im.load()
                panel["source"] = "file"
            dest = _store(ch, panel, im)
            ch.save()
            return dest
    raise Comic69Error(f"No panel '{panel_id}' in chapter {ch.number}")


def sync_panel_files(ch: Chapter) -> int:
    """Link panels to images an agent or artist dropped into panels/<id>.png (or .jpg/.webp)."""
    ch.ensure_ids()
    n = 0
    for _, _, panel in ch.panels():
        if panel.get("image") and (ch.dir / panel["image"]).exists():
            continue
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            f = ch.dir / "panels" / f"{panel['id']}{ext}"
            if f.exists():
                panel["image"] = f"panels/{f.name}"
                panel.setdefault("source", "file")
                n += 1
                break
    ch.save()
    return n


def chapter_from_images(ch: Chapter, folder: Path, per_page: int = 1, copy: bool = True) -> int:
    """Turn a folder of finished pages (or drawings) into the chapter's script, one panel each."""
    imgs = list_images(folder)
    if not imgs:
        raise Comic69Error(f"No images in {folder}")
    pages = []
    (ch.dir / "panels").mkdir(exist_ok=True)
    for i in range(0, len(imgs), per_page):
        panels = []
        for k, src in enumerate(imgs[i : i + per_page]):
            pid = f"p{i // per_page + 1}-{k + 1}"
            rel = f"panels/{pid}{src.suffix.lower()}"
            if copy:
                shutil.copy2(src, ch.dir / rel)
            panels.append({"id": pid, "image": rel, "source": "file", "balloons": []})
        pages.append({"layout": [1] * len(panels), "panels": panels})
    ch.data["pages"] = pages
    ch.save()
    return len(imgs)
