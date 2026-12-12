# Design notes (v0.1)

## Why

An open toolkit, shared publicly, that takes a comic from idea to published chapter, and
translates comics into other languages. Art can come from AI, from the artist's own drawings,
or from other sources. It must work with whatever agent or tool the user prefers.

## Goals

- Every step is a CLI command over a plain folder (YAML + images): readable and editable by
  people and by any agent.
- Pluggable at every point where users differ: image providers, LLM providers, text detectors,
  inpainting, publish targets.
- The agent itself can stand in for any provider (JSON hand-off files), so nothing requires an API key.
- Translation for both comics made here (script-level, clean) and finished image-only comics.
- Default publish target: the Mangaters agent API; others are plugins.
- Light to install: Pillow, PyYAML, requests. Heavy ML only as optional extras.

## Non-goals (v0.1)

- A graphical editor or web UI.
- Training or fine-tuning models.
- Bundling large OCR/inpainting models.

## Approaches considered

1. **Python CLI + Agent Skills + JSON hand-offs (chosen).** Works in any agent that can run shell
   commands; skills are plain Markdown that Claude Code, Codex, Gemini CLI and others can load.
2. **MCP server first.** Nice tool-calling ergonomics, but not every agent supports MCP and it
   still needs the same engine underneath. Planned as a thin layer over the CLI in a later version.
3. **Wrap comic-translate (GUI app).** Excellent pipeline for translating finished pages, but a
   heavy desktop app; we reuse its Apache-2.0 detector model as an optional backend instead.

## Web app

`comic69 ui` serves a plain-JS single page app and a JSON API from the standard library HTTP
server, calling the same functions as the CLI; long steps (AI images, translation, publishing)
run as background jobs the page polls. Locally it binds 127.0.0.1, checks the Host header and
requires a custom header on writes (blocks other sites and DNS rebinding). For a server deployment
it refuses to bind a public address unless `COMIC69_UI_PASSWORD` is set (HTTP Basic auth), and is
meant to sit behind an HTTPS reverse proxy. Multi-user accounts are not in scope yet.

## Image translation pipeline

detect (vision LLM, local RT-DETR detector, or the agent) → translate (LLM or agent) →
clean (balloon background fill, grown to the balloon interior; blur or external inpainting for
text on art) → typeset (font fitted to the area). Intermediate state is one JSON per page, so
every step can be inspected, corrected and rerun.

## Known limits

- Balloon cleaning is heuristic: complex or textured balloons may need a manual fix or an
  inpainting command.
- Vision-LLM boxes are approximate; the local detector is more precise.
- The local detector integration has not been tested against the live model yet.
- Bundled fonts cover Latin scripts; CJK/Thai/Arabic need a font path.
- Mangaters has no language field; translations publish as separate comics.
