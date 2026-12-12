---
name: comic-art
description: Fill a comic69 chapter's panels with pictures from AI image providers (OpenAI, Gemini, Replicate, local Stable Diffusion, any command), the user's own drawings, image URLs, or images the agent makes itself. Use after the script exists and before rendering.
---

# Panel art

Every panel needs one image. Mix sources freely inside one chapter. Check progress with `comic69 status`.

## AI image providers

```bash
comic69 panels generate -c 1                       # all panels without an image, default provider
comic69 panels generate -c 1 --provider gemini --only p1-2 p2-1
comic69 panels generate -c 1 --only p1-2 --force   # redo one panel
```

| Provider | Needs (env) | Notes |
|---|---|---|
| `placeholder` | nothing | grey cards with the prompt; free, for testing layouts |
| `openai` | `OPENAI_API_KEY` | uses character refs via the edits endpoint; `COMIC69_OPENAI_IMAGE_MODEL` |
| `gemini` | `GEMINI_API_KEY` | good character consistency from refs; `COMIC69_GEMINI_IMAGE_MODEL` |
| `replicate` | `REPLICATE_API_TOKEN` | any model, `COMIC69_REPLICATE_MODEL` (default flux-schnell) |
| `a1111` | local WebUI/Forge with `--api` | free, runs on the user's GPU; `COMIC69_A1111_URL` |
| `command` | `COMIC69_IMAGE_CMD` | any program: ComfyUI scripts, local models, other CLIs |

The prompt is built from `comic.yaml` `style` + the panel's `shot` and `description` (or `prompt`
to override) + descriptions of the panel's `characters`; character `refs` and `style_refs` are
sent as reference images where the provider supports it. The image size follows the panel's shape.
Image generation costs money: confirm with the user before generating many panels.

## The user's own artwork, or a URL

```bash
comic69 panels import -c 1 p1-1 ~/drawings/page1-panel1.png
comic69 panels import -c 1 p1-2 https://example.com/art.png
```

Or drop files named after panel ids into `chapters/001/panels/` (`p1-1.png`, `p2-3.jpg`...) and run
`comic69 panels sync -c 1`. Use `focus: [0.5, 0.2]` on a panel to choose which part stays visible
when the picture is cropped to the panel shape.

## When you (the agent) make the images

```bash
comic69 panels prompts -c 1 > prompts.json
```

Each item has `panel`, `width`, `height`, `prompt`, `negative`, `references` and `save_to`.
Generate each image with your own tools, save it to `save_to`, then run `comic69 panels sync -c 1`.

## A whole folder of finished pages

To translate or publish an existing comic (pages already drawn and lettered):

```bash
comic69 chapter from-images 5 ./raw/chapter5 --lang ko --title "..."
```

Continue with the comic-translate or comic-publish skill.
