# Use comic69 from your AI agent (MCP)

comic69 runs as an [MCP](https://modelcontextprotocol.io) server, so you can ask your own agent
(Claude Code, Codex, Gemini CLI, OpenCode, Claude Desktop, Cursor...) to translate, make and publish
comics from its chat window.

**Your agent is the AI.** Through MCP, comic69 never calls another AI and needs no API key. The agent
looks at each page, reads and translates the text itself (on the plan you already have with that agent)
and hands the result back. comic69 does the rest: getting pages from links, finding balloons with a small
local detector, wiping the old text, lettering, layout, export and publishing.

There are two servers:

| Server | Runs | What it does |
|---|---|---|
| **comic69** | on your computer (the agent starts it by itself, nothing to keep open) | translate and make comics, export, publish to Mangaters |
| **Mangaters** | on your Mangaters site (`<site>/api/mcp`) | manage the site from anywhere: comics, covers, chapters from image links, publish |

## Easiest: one click

Open the comic69 app, go to **Hubungkan agent / Connect agents**, and click **Connect** on your agent.
Then close and reopen the agent. Or from a terminal: `comic69 agents --connect codex` (also `claude-code`,
`gemini-cli`, `opencode`, `claude-desktop`, `cursor`).

## By hand

Use the Python that has comic69 installed. With the start-mac / start-windows launchers that is
`~/comic69/.app/bin/python` (Windows: `%USERPROFILE%\comic69\.app\Scripts\python.exe`). The comic69 app's
Connect agents page shows these snippets with the right paths filled in.

**Claude Code**

```bash
claude mcp add --scope user comic69 -- ~/comic69/.app/bin/python -m comic69 mcp
```

**Codex** (`~/.codex/config.toml`)

```toml
[mcp_servers.comic69]
command = "/Users/YOU/comic69/.app/bin/python"
args = ["-m", "comic69", "mcp"]
startup_timeout_sec = 60
tool_timeout_sec = 300
```

**Gemini CLI** (`~/.gemini/settings.json`), **Claude Desktop** (`claude_desktop_config.json`), **Cursor** (`~/.cursor/mcp.json`)

```json
{ "mcpServers": { "comic69": { "command": "/Users/YOU/comic69/.app/bin/python", "args": ["-m", "comic69", "mcp"] } } }
```

**OpenCode** (`~/.config/opencode/opencode.json`)

```json
{ "mcp": { "comic69": { "type": "local", "command": ["/Users/YOU/comic69/.app/bin/python", "-m", "comic69", "mcp"], "enabled": true } } }
```

`--dir <folder>` picks another comics folder (default `~/comic69`, the one the app uses).

### Mangaters (remote)

Address `https://<your-site>/api/mcp`, header `Authorization: Bearer <AGENT_API_KEY>`.

```bash
claude mcp add --scope user --transport http mangaters https://<your-site>/api/mcp --header "Authorization: Bearer <AGENT_API_KEY>"
```

Codex: `url = "https://<your-site>/api/mcp"` and `bearer_token_env_var = "MANGATERS_API_KEY"` under
`[mcp_servers.mangaters]`. Gemini CLI: `"httpUrl"` plus `"headers"`. OpenCode: `"type": "remote"`, `"url"`,
`"headers"`, `"oauth": false`.

## What to ask

- "Use comic69: translate the comic at this link into Indonesian, then show me page 1." (`create_comic` →
  `add_pages(links)` → `read_page` / `letter_page` for each page → `export` or `publish`)
- "Translate the pages in ~/Downloads/chapter5 into English and make a CBZ."
- "Write a 4-page comic about ... with comic69. Show me the script first."
- "Publish chapter 1 of that comic to Mangaters." (the agent runs a dry run and asks first)

## Tools

| Tool | |
|---|---|
| `list_comics`, `get_comic`, `create_comic`, `update_comic` | comics, settings, glossary |
| `add_pages` | finished pages from files or links (web page, image URLs, ZIP/CBZ, Drive, Dropbox) |
| `get_chapter`, `read_page` | look at a page or a part of a tall strip, with numbered text boxes and a pixel ruler |
| `letter_page` | your translation into the boxes: wipes the old text, letters the new, returns the result |
| `set_script`, `get_script_format`, `set_translation`, `panel_prompts`, `set_panel_image`, `render` | comics written in comic69 |
| `export`, `publish`, `job_status` | CBZ/PDF/ZIP, publishing, background jobs |
| `mangaters_comics`, `mangaters_update_comic` | the Mangaters site (needs `MANGATERS_URL` + `MANGATERS_API_KEY` in comic69's settings) |

On a server, `comic69 mcp --http --host 0.0.0.0 --port 6970` serves Streamable HTTP at `/mcp`
(set `COMIC69_MCP_TOKEN`; agents send it as `Authorization: Bearer ...`). There, give links instead of file paths.
