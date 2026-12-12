---
name: comic-render
description: Lay out comic69 pages (webtoon strips or classic page grids), letter speech balloons, captions and sound effects, and export chapters as PNG/WebP, CBZ or PDF. Use when panels have images and the user wants to see or export finished pages.
---

# Render, letter and export

```bash
comic69 render -c 1                    # -> chapters/001/out/<lang>/page-001.png ...
comic69 render -c 1 --lang en          # lettered in a translation (see comic-translate)
comic69 render -c 1 --format webp      # png | webp | jpg
comic69 render -c 1 --no-letter        # art only
```

Look at the rendered pages (open the images) and fix problems in `chapter.yaml`, then render again.

## Layout

- `format: webtoon` (in comic.yaml or chapter.yaml): each script page becomes one vertical strip,
  panels full width (`webtoon_width`, default 800), panel height from the image, or `height` (px),
  or `aspect` (height/width) on the panel. `gutter` is the space between panels.
- `format: page`: `page_size: [1600, 2400]`, `margin`, `gutter`, `border`. Each page sets
  `layout: [1, 2, 1]` (panels per row), optional `heights: [2, 1, 1]` and `widths: [[1], [2, 1], [1]]`.

## Lettering

Balloon types: `speech`, `thought` (cloud), `shout` (spiky), `whisper` (dashed), `caption`
(narration box), `sfx` (big coloured sound effect; `angle`, `color`, `size`).

- Without `at`, balloons stack down the panel, alternating left and right. Set `at: [x, y]`
  (balloon centre, fractions of the panel) to place one, and `tail: [x, y]` to aim the tail at the speaker.
  `tail: none` removes it.
- `width` (fraction of the panel) controls line wrapping; `size` sets the font size in px.
- `comic.yaml`: `font_size`, `uppercase: true`, and `fonts:` per language, e.g.
  `fonts: {default: comic, ja: /path/NotoSansJP-Bold.ttf, sfx: sfx}`. The bundled fonts (Comic Neue,
  Bangers) cover Latin scripts only: Japanese, Chinese, Korean, Thai, Arabic need a font file.

## Export

```bash
comic69 export -c 1 --as cbz           # publish/<id>-ch001.cbz with ComicInfo.xml
comic69 export -c 1 --as pdf --lang en
comic69 export -c 1 --as folder        # pages + metadata.json
```
