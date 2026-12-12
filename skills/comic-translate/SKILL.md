---
name: comic-translate
description: Translate comics with comic69, either comics made with comic69 (translate the script and re-letter cleanly) or finished comic pages that only exist as images (detect text, translate, clean the balloons, typeset). Use when someone wants a comic, chapter or page in another language.
---

# Translate a comic

Only translate and republish someone else's comic with the rights holder's permission.

## A. Comics made with comic69 (best quality)

The dialogue is in the script, so nothing has to be erased from the art.

```bash
comic69 translate script -c 1 --to en --provider anthropic    # or openai | gemini | command
comic69 render -c 1 --lang en
```

Translations land in `chapters/001/i18n/en.yaml` (balloon id -> text, plus `_title`). Edit that
file by hand to polish lines. Names and terms in `comic.yaml` `glossary.en` are always respected.

**Doing it yourself, without an API key:**

```bash
comic69 translate script -c 1 --to en --export     # writes chapters/001/i18n/en.job.json
# fill every "translation" field in that JSON
comic69 translate script -c 1 --import chapters/001/i18n/en.job.json
```

## B. Finished pages (images only)

```bash
comic69 chapter from-images 1 ./raw --lang ko          # inside a project, then:
# or from links (chapter web page, image URLs, ZIP/CBZ, Google Drive/Dropbox file):
# comic69 chapter from-link 1 https://example.com/chapter-1 --lang ko
# Sites that load pages with JavaScript are opened in a hidden browser automatically (Playwright, installed on first use).
comic69 translate images -c 1 --to id --provider gemini
# or without a project:
comic69 translate images ./raw --from ko --to id --provider openai --out ./translated
```

Steps (run them separately with `--steps detect`, `--steps translate`, `--steps typeset`):

1. **detect**: finds each text region and reads it. Writes one JSON per page in the work folder
   (`chapters/001/work/<lang>/` or `<input>/comic69-work-<lang>/`) with `box` (pixels,
   `[x0, y0, x1, y1]`), `kind` (`bubble` or `free`) and `text`.
   - `--detector llm` (default): a vision model reads the page. Tall webtoon strips are sliced.
   - `--detector local`: the RT-DETR comic text detector finds boxes precisely and the vision
     model only reads them (`pip install "comic69[local]"`, downloads a ~45 MB model once).
   - `--detector agent`: writes empty jobs for you: look at each page and fill `regions` yourself.
2. **translate**: fills `translation` for every region (same providers as above; or edit the JSON).
3. **typeset**: wipes the original text inside balloons, widens the area to the balloon interior,
   and letters the translation, shrinking the font to fit. Text on artwork (`free`) is hidden under
   a blur, or properly removed if you set `COMIC69_INPAINT_CMD` (e.g. a LaMa inpainting tool).

Check every output page. Fix bad boxes or translations in the JSON and rerun `--steps typeset`.
Use `--rtl` for right-to-left manga, `--font` for non-Latin target scripts.

Then publish with the comic-publish skill (`--lang id`).
