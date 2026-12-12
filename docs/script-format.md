# Script format reference

A comic69 project is a folder:

```
my-comic/
  comic.yaml                  comic metadata, style, characters, glossary, publish settings
  characters/<id>.png         reference pictures (optional)
  chapters/001/chapter.yaml   the script of chapter 1
  chapters/001/panels/        panel images (p1-1.png ...)
  chapters/001/i18n/en.yaml   translated balloon text, by balloon id
  chapters/001/out/<lang>/    rendered pages (generated)
  .env                        your API keys (git-ignored, never committed)
```

## comic.yaml

| Key | Meaning |
|---|---|
| `id` | slug used for publishing (e.g. `pedang-bulan-merah`) |
| `title`, `alt`, `author`, `artist`, `synopsis`, `rating` | metadata |
| `type` | `Manhwa`, `Manga` or `Manhua` |
| `status` | `Ongoing` or `Completed` |
| `genres` | list, e.g. `[Action, Fantasy]` |
| `language` | language of the original dialogue (`id`, `en`, `ja`...) |
| `reading` | `ltr` (default) or `rtl` (manga), used for CBZ metadata |
| `format` | `webtoon` or `page` |
| `webtoon_width` | strip width in px (default 800) |
| `page_size` | `[width, height]` for page format (default `[1600, 2400]`) |
| `margin`, `gutter`, `border`, `background` | layout spacing in px, panel border width, page colour |
| `cover` | path to the cover image (uploaded when the comic is first published) |
| `style` | art style text added to every image prompt |
| `negative` | things to avoid in images |
| `style_refs` | list of reference images for the art style |
| `image_provider` | default image provider |
| `font_size`, `uppercase`, `fonts` | lettering defaults; `fonts: {default: comic, ja: path/to/font.ttf, sfx: sfx}` |
| `characters` | `<id>: {name, description, refs: [paths]}` |
| `glossary` | `<lang>: {source term: translation}` |
| `translations` | `<lang>: {title, synopsis}` for translated editions |
| `publish` | `{target: mangaters, format: webp, id_suffix_per_language: true}` |

## chapter.yaml

```yaml
number: 1                 # may be decimal, e.g. 10.5
title: Awal
language: id              # optional, defaults to comic.yaml
format: webtoon           # optional override
kind: script              # "images" for chapters imported with `chapter from-images`
pages:
  - layout: [1, 2]        # page format: panels per row
    heights: [3, 2]       # optional row weights
    widths: [[1], [2, 1]] # optional panel weights per row
    panels:
      - id: p1-1          # assigned automatically; used for file names and translations
        description: what is visible in the panel (for the artist / image model)
        prompt: optional full prompt that replaces the description
        shot: wide | medium | close-up | extreme close-up | over-the-shoulder | ...
        characters: [rina, dimas]
        image: panels/p1-1.png       # set by generate / import / sync
        source: ai | file | url
        focus: [0.5, 0.3]            # which part stays visible when cropping
        height: 1100                 # webtoon: fixed height in px
        aspect: 1.25                 # webtoon: height / width when there is no image yet
        seed: 42                     # passed to providers that support it
        balloons:
          - id: p1-1-b1
            type: speech | thought | shout | whisper | caption | sfx
            speaker: rina
            text: Halo!
            at: [0.3, 0.2]           # balloon centre, fractions of the panel
            tail: [0.4, 0.7]         # tail tip; `none` for no tail
            width: 0.45              # max width as a fraction of the panel
            size: 30                 # font size px
            font: path/to/font.ttf
            angle: -10               # sfx rotation
            color: "#ff3b30"         # sfx colour
```

## i18n/<lang>.yaml

```yaml
p1-1-b1: Hello!
p1-2-b1: Which way is home...?
_title: The Beginning
```

## Image translation job (one JSON per page)

```json
{
  "image": "/abs/path/page-001.png",
  "regions": [
    {"box": [120, 80, 430, 190], "kind": "bubble", "text": "안녕!", "translation": "Halo!"},
    {"box": [600, 900, 760, 980], "kind": "free", "text": "쾅", "translation": "BRAK", "sfx": true}
  ]
}
```

`box` is in pixels and should tightly surround the original letters. `kind: bubble` means plain
balloon background (wiped with its colour); `free` means text on artwork (blurred or inpainted).
