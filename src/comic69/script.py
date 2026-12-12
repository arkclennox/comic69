"""Writing a chapter script (storyboard) from an idea, with an LLM provider or by your agent."""
from __future__ import annotations

import yaml

from .project import Chapter
from .providers import llm_provider
from .translate import lang_name
from .util import Comic69Error, extract_json

SCRIPT_FORMAT = """pages:                      # one entry per page (webtoon: one vertical segment)
  - layout: [1, 2]          # page format only: panels per row, top to bottom
    panels:
      - description: "Wide shot. Rina runs through the rainy market at night, neon signs reflecting in puddles."
        shot: wide          # optional: wide | medium | close-up | extreme close-up | over-the-shoulder
        characters: [rina]  # ids from comic.yaml
        balloons:
          - type: caption   # speech | thought | shout | whisper | caption | sfx
            text: "Neo-Jakarta, 2089."
          - type: speech
            speaker: rina
            text: "I'm late again!"
          - type: sfx
            text: "SPLASH"
"""

WRITER_SYSTEM = (
    "You are a comic writer and storyboard artist. You break a story into pages and panels with "
    "strong visual storytelling: establishing shots, varied camera angles, clear action, and short "
    "punchy dialogue (max ~20 words per balloon, max 3 balloons per panel). Panel descriptions are "
    "written for an illustrator or image model: describe what is visible, never the dialogue."
)


def write_script(ch: Chapter, idea: str, pages: int, provider: str | None, panels_per_page: str = "3-5") -> Chapter:
    proj = ch.project
    chars = "\n".join(f"- {cid}: {c.get('name', cid)}, {c.get('description', '')}" for cid, c in proj.characters().items()) or "(none defined yet; invent ids in lowercase)"
    fmt = ch.format
    prompt = f"""Write chapter {ch.data.get('number')} of the comic "{proj.data.get('title')}".
Synopsis: {proj.data.get('synopsis') or '-'}
Format: {fmt} ({'vertical scrolling, full-width panels; use about ' + panels_per_page + ' panels per segment' if fmt == 'webtoon' else panels_per_page + ' panels per page; set layout to the number of panels in each row'})
Language of all dialogue: {lang_name(ch.language)}
Characters:
{chars}

Idea for this chapter:
{idea}

Write exactly {pages} page(s). Reply with ONLY YAML in this format:
{SCRIPT_FORMAT}"""
    raw = llm_provider(provider).complete(prompt, system=WRITER_SYSTEM)
    text = raw
    if "```" in raw:
        text = raw.split("```")[1]
        text = text.split("\n", 1)[1] if text.lstrip().startswith(("yaml", "yml")) else text
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        data = extract_json(raw)
    if isinstance(data, list):
        data = {"pages": data}
    if not isinstance(data, dict) or not data.get("pages"):
        raise Comic69Error(f"The model did not return a usable script:\n{raw[:600]}")
    ch.data["pages"] = data["pages"]
    if data.get("title") and not ch.data.get("title"):
        ch.data["title"] = data["title"]
    for page in ch.pages():
        for panel in page.get("panels", []):
            panel.pop("id", None)
            for b in panel.get("balloons", []) or []:
                b.pop("id", None)
    ch.ensure_ids()
    ch.save()
    return ch
