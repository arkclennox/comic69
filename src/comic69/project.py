"""The comic project folder: comic.yaml, characters, chapters and their scripts.

Layout on disk:

    my-comic/
      comic.yaml                 # title, style, characters, glossary, publish target
      characters/<id>.png        # optional reference images for consistent characters
      chapters/001/chapter.yaml  # the script: pages -> panels -> balloons
      chapters/001/panels/       # panel images (generated, imported or drawn)
      chapters/001/i18n/en.yaml  # translated balloon text, keyed by balloon id
      chapters/001/out/<lang>/   # rendered pages
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterator

import yaml

from .util import Comic69Error, slugify

COMIC_FILE = "comic.yaml"
CHAPTER_FILE = "chapter.yaml"
LANG_RE = re.compile(r"^[A-Za-z]{2,3}([_-][A-Za-z0-9]{1,8})*$")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


def check_lang(lang: str) -> str:
    """A language code (en, id, zh-TW, pt_BR). It ends up in file names, so nothing else is allowed."""
    if not isinstance(lang, str) or not LANG_RE.match(lang):
        raise Comic69Error(f"'{lang}' is not a language code. Use a code like en, id, ja or zh-TW.")
    return lang


def check_id(value: str, what: str = "id") -> str:
    """An id that is safe to use in file names: letters, digits, '.', '_' and '-'."""
    v = str(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else value
    if not isinstance(v, str) or not ID_RE.match(v) or ".." in v:
        raise Comic69Error(f"Invalid {what} '{value}': use letters, digits, '.', '_' or '-' (max 100, no '..').")
    return v


def _num(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def load_yaml(path: Path) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        raise Comic69Error(f"Not found: {path}")
    except yaml.YAMLError as e:
        raise Comic69Error(f"Invalid YAML in {path}: {e}")


def save_yaml(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=100), encoding="utf-8"
    )


def chapter_dir_name(number: float | int | str) -> str:
    n = float(number)
    if n.is_integer():
        return f"{int(n):03d}"
    whole, frac = str(n).split(".")
    return f"{int(whole):03d}.{frac}"


class Chapter:
    def __init__(self, project: "Project", path: Path):
        self.project = project
        self.dir = path
        self.file = path / CHAPTER_FILE
        self.data: dict = load_yaml(self.file)

    @property
    def number(self) -> float:
        n = _num(self.data.get("number"))
        return n if n is not None else (_num(self.dir.name) or 0.0)

    @property
    def language(self) -> str:
        return self.data.get("language") or self.project.language

    @property
    def format(self) -> str:
        return self.data.get("format") or self.project.data.get("format", "webtoon")

    def save(self) -> None:
        self.check_ids()
        save_yaml(self.file, self.data)

    def pages(self) -> list[dict]:
        if not isinstance(self.data.get("pages"), list):
            self.data["pages"] = []
        return self.data["pages"]

    def panels(self) -> Iterator[tuple[int, int, dict]]:
        for pi, page in enumerate(self.pages()):
            for ki, panel in enumerate((page or {}).get("panels") or []):
                yield pi, ki, panel

    def balloons(self) -> Iterator[dict]:
        for _, _, panel in self.panels():
            yield from panel.get("balloons", []) or []

    def check_ids(self) -> None:
        for _, _, panel in self.panels():
            if panel.get("id"):
                check_id(panel["id"], "panel id")
            for b in panel.get("balloons") or []:
                if b.get("id"):
                    check_id(b["id"], "balloon id")

    def ensure_ids(self) -> bool:
        """Give every panel and balloon a stable, unique id (used for files and translations)."""
        self.check_ids()
        taken = {str(x["id"]) for _, _, pn in self.panels() for x in [pn, *(pn.get("balloons") or [])] if x.get("id")}

        def free(base: str) -> str:
            cand, i = base, 1
            while cand in taken:
                i += 1
                cand = f"{base}.{i}"
            taken.add(cand)
            return cand

        changed = False
        for pi, ki, panel in self.panels():
            if not panel.get("id"):
                panel["id"] = free(f"p{pi + 1}-{ki + 1}")
                changed = True
            for bi, b in enumerate(panel.get("balloons") or []):
                if not b.get("id"):
                    b["id"] = free(f"{panel['id']}-b{bi + 1}")
                    changed = True
        return changed

    def inside(self, rel: str | Path) -> Path:
        """rel resolved against the chapter folder; refuses anything that ends up outside it."""
        base = self.dir.resolve()
        p = (base / rel).resolve()
        if not p.is_relative_to(base):
            raise Comic69Error(f"Path '{rel}' is outside the chapter folder {base}")
        return p

    def panel_path(self, panel: dict) -> Path | None:
        img = panel.get("image")
        return self.inside(img) if img else None

    def work_dir(self, lang: str) -> Path:
        return self.dir / "work" / check_lang(lang)

    def i18n_file(self, lang: str) -> Path:
        return self.dir / "i18n" / f"{check_lang(lang)}.yaml"

    def translations(self, lang: str | None) -> dict[str, str]:
        if not lang or lang == self.language:
            return {}
        f = self.i18n_file(lang)
        if not f.exists():
            raise Comic69Error(
                f"No translation for '{lang}' in {self.dir}. Run: comic69 translate script ... --to {lang}"
            )
        return {str(k): v for k, v in (load_yaml(f) or {}).items()}

    def out_dir(self, lang: str | None = None) -> Path:
        return self.dir / "out" / (check_lang(lang) if lang else self.language)


class Project:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.file = self.root / COMIC_FILE
        self.data: dict = load_yaml(self.file)

    @classmethod
    def find(cls, start: Path | str | None = None) -> "Project":
        here = Path(start or ".").resolve()
        if here.is_file():
            here = here.parent
        for d in [here, *here.parents]:
            if (d / COMIC_FILE).is_file():
                return cls(d)
        raise Comic69Error(f"No {COMIC_FILE} found in {here} or its parents. Run: comic69 init <folder>")

    @property
    def id(self) -> str:
        if self.data.get("id"):
            return check_id(self.data["id"], "comic id")
        return slugify(self.data.get("title", self.root.name))

    @id.setter
    def id(self, value: str) -> None:
        self.data["id"] = check_id(value, "comic id")

    @property
    def language(self) -> str:
        return self.data.get("language", "en")

    def save(self) -> None:
        save_yaml(self.file, self.data)

    def characters(self) -> dict[str, dict]:
        return self.data.get("characters", {}) or {}

    def chapter_dirs(self) -> list[Path]:
        base = self.root / "chapters"
        if not base.exists():
            return []
        return sorted(
            (d for d in base.iterdir() if (d / CHAPTER_FILE).exists()),
            key=lambda d: (n if (n := _num(load_yaml(d / CHAPTER_FILE).get("number"))) is not None else float("inf")),
        )

    def chapter(self, number: float | str) -> Chapter:
        for d in self.chapter_dirs():  # a chapter with an empty or broken number is skipped
            if _num(load_yaml(d / CHAPTER_FILE).get("number")) == float(number):
                return Chapter(self, d)
        raise Comic69Error(f"Chapter {float(number):g} not found. Run: comic69 chapter new {float(number):g}")

    def new_chapter(self, number: float, title: str = "", pages: int = 1) -> Chapter:
        d = self.root / "chapters" / chapter_dir_name(number)
        if (d / CHAPTER_FILE).exists():
            raise Comic69Error(f"Chapter {number} already exists at {d}")
        n = int(number) if float(number).is_integer() else number
        data = {
            "number": n,
            "title": title,
            "pages": [
                {
                    "layout": [1, 2],
                    "panels": [
                        {
                            "description": "",
                            "characters": [],
                            "balloons": [{"type": "speech", "speaker": "", "text": ""}],
                        }
                        for _ in range(3)
                    ],
                }
                for _ in range(pages)
            ],
        }
        save_yaml(d / CHAPTER_FILE, data)
        (d / "panels").mkdir(exist_ok=True)
        ch = Chapter(self, d)
        ch.ensure_ids()
        ch.save()
        return ch

    def resolve(self, rel: str | None) -> Path | None:
        """A path from comic.yaml, relative to the comic folder; refuses anything outside it."""
        if not rel:
            return None
        p = (self.root / rel).resolve()
        if not p.is_relative_to(self.root):
            raise Comic69Error(f"Path '{rel}' is outside the comic folder {self.root}")
        return p


def init_project(folder: Path, title: str, language: str = "en", fmt: str = "webtoon") -> Project:
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / COMIC_FILE).exists():
        raise Comic69Error(f"{folder / COMIC_FILE} already exists")
    data = {
        "id": slugify(title),
        "title": title,
        "alt": "",
        "type": "Manhwa",
        "status": "Ongoing",
        "author": "",
        "artist": "",
        "genres": [],
        "synopsis": "",
        "language": language,
        "format": fmt,
        "webtoon_width": 800,
        "page_size": [1600, 2400],
        "cover": "",
        "style": "clean comic line art, cel shading, expressive faces, no text, no speech bubbles",
        "negative": "text, letters, watermark, speech bubble, signature",
        "image_provider": "",  # empty = automatic (first provider with an API key, else placeholder)
        "characters": {},
        "glossary": {},
        "publish": {"target": "mangaters", "id_suffix_per_language": True},
    }
    save_yaml(folder / COMIC_FILE, data)
    for sub in ("characters", "chapters"):
        (folder / sub).mkdir(exist_ok=True)
    return Project(folder)
