---
name: comic-create
description: Start a comic project with comic69, define characters, and write or draft the chapter script (storyboard of pages, panels and balloons). Use when someone wants to make a new comic, manga, manhwa or webtoon, or plan a chapter.
---

# Create a comic and write its script

## 1. Start the project

```bash
comic69 init my-comic --title "Pedang Bulan Merah" --lang id --format webtoon   # or --format page
cd my-comic
```

Then edit `comic.yaml`. The fields that matter most:

- `style`: the art style sentence added to every image prompt (keep "no text, no speech bubbles").
- `type` (Manhwa | Manga | Manhua), `status`, `genres`, `synopsis`, `author`, `artist`: metadata for publishing.
- `language`: the language the dialogue is written in.
- `format`: `webtoon` (vertical strips, full-width panels) or `page` (classic pages with a grid).
- `image_provider`: default image provider (see the comic-art skill).
- `glossary.<lang>`: fixed translations for names and terms. `translations.<lang>.title`: translated comic title.

## 2. Characters

Consistent characters need a precise description and, ideally, a reference picture:

```bash
comic69 character rina --name Rina --description "17 years old, short black bob, red scarf, school uniform"
comic69 character rina --ref ~/drawings/rina.png        # the user's own reference art
comic69 character rina --generate --provider gemini     # or make a reference sheet with AI
```

## 3. The chapter script

```bash
comic69 chapter new 1 --title "Awal" --pages 3
```

Write `chapters/001/chapter.yaml` yourself, or draft it with an LLM provider and then review it:

```bash
comic69 script write -c 1 --idea "Rina finds a talking sword in the night market" --pages 4 --provider anthropic
comic69 script check -c 1      # validates, assigns ids, warns about long balloons and unknown characters
```

The format (full reference: `docs/script-format.md`):

```yaml
number: 1
title: Awal
pages:
  - layout: [1, 2]               # page format only: panels per row
    panels:
      - description: Wide shot of a night market in the rain, neon reflections.   # what the artist/AI draws
        shot: wide               # optional camera hint
        characters: [rina]
        balloons:
          - type: caption        # speech | thought | shout | whisper | caption | sfx
            text: Jakarta, 2089.
          - type: speech
            speaker: rina
            text: Aku telat lagi!
            at: [0.3, 0.15]      # optional balloon centre (fractions of the panel)
            tail: [0.45, 0.6]    # optional point the tail aims at
```

Writing tips: 3 to 6 panels per page, at most ~3 balloons and ~20 words per balloon, describe only
what is visible in `description` (never the dialogue), and vary shots (wide, medium, close-up).
Show the script to the user before generating art.
