# comic69 for AI agents

You are helping someone make, translate or publish a comic with **comic69**. Everything is a
`comic69` CLI command working on a plain folder of YAML and images, so you can drive it from any
agent (Claude Code, Codex, Gemini CLI, Cursor, Aider, OpenHands, your own scripts...).

Detailed, step-by-step instructions live in [`skills/`](skills/) in the Agent Skills format
(`SKILL.md` with `name`/`description` front matter). Load the one that matches the task:

| Task | Skill |
|---|---|
| Start a comic, define characters, write the script/storyboard | [`skills/comic-create`](skills/comic-create/SKILL.md) |
| Get panel art: AI providers, the user's own drawings, URLs, or images you make yourself | [`skills/comic-art`](skills/comic-art/SKILL.md) |
| Lay out pages and letter balloons, export cbz/pdf | [`skills/comic-render`](skills/comic-render/SKILL.md) |
| Translate a comic (its script, or finished image pages) | [`skills/comic-translate`](skills/comic-translate/SKILL.md) |
| Publish to Mangaters or another target | [`skills/comic-publish`](skills/comic-publish/SKILL.md) |

## Ground rules

- Install: `pip install "git+https://github.com/arkclennox/comic69"` (or `pip install -e .` in this repo). Check with `comic69 --version`.
- Run commands inside the comic folder (the one with `comic.yaml`), or pass `-C <folder>`.
- **MCP:** `comic69 mcp` is an MCP server with AI-free tools (the agent reads and translates; comic69 does
  images, lettering, export and publishing). Add it like any MCP server: command
  `uvx`, args `["--from", "git+https://github.com/arkclennox/comic69", "comic69", "mcp"]` (or `comic69 mcp` if
  installed). See [docs/mcp.md](docs/mcp.md).
- People who prefer clicking can use the web app (`comic69 ui`, or the start-* files); it works on
  the same folders, so you and they can take turns on one comic.
- `comic69 status` shows where a comic stands. `comic69 providers` lists providers and targets.
- **Secrets only come from environment variables** (or a git-ignored `.env`). Never write keys
  into `comic.yaml`, scripts, commits or chat. See `.env.example` for every variable.
- Text AI can also come from a tool the user already has signed in on their computer
  (`--provider claude-code|codex|gemini-cli|opencode`, found automatically) or their own model on an
  OpenAI-compatible server (`--provider custom`, `COMIC69_CUSTOM_BASE_URL` + `COMIC69_CUSTOM_MODEL`).
- **You can be the provider.** If no API key is set, do the creative step yourself:
  - write `chapters/NNN/chapter.yaml` directly instead of `script write`;
  - `panels prompts` gives JSON prompts + `save_to` paths; make the images with your own tools,
    save them there, then `panels sync`;
  - `translate script --export` / `--import` and `translate images --detector agent` give you
    JSON job files to fill in.
- Show the user the script before spending money on image generation, and show rendered pages
  before publishing. Publishing is visible to readers: ask first.
- Respect rights: only translate or republish other people's comics with their permission.

## Repo map

```
src/comic69/        cli.py (all commands) · project.py (folder format) · sources.py (panel art)
                    layout.py (pages) · lettering.py (balloons) · translate.py · script.py
                    providers/ (image + LLM providers) · targets/ (mangaters, folder, cbz)
src/comic69/web/    web app: server.py (JSON API over the same engine) + static/ (plain JS, no build)
skills/             agent skills (SKILL.md)
docs/               script format reference, design notes
examples/starter/   a small sample comic
tests/              pytest suite (no network needed)
```

Develop: `pip install -e ".[dev]" && pytest -q`.
