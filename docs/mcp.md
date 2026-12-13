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

## In the cloud (nothing to install)

comic69 can run on Cloudflare as its own Worker (folder [`cloud/`](../cloud)): a Worker in front of a
Container running comic69, with the comics kept in an R2 bucket. Agents add one address; `COMIC69_KEY` is
the password:

- Claude Code: `claude mcp add --scope user --transport http comic69 https://comic69.<you>.workers.dev/mcp --header "Authorization: Bearer <COMIC69_KEY>"`
- Apps that only take an address (claude.ai and Claude Desktop custom connectors, ChatGPT): `https://comic69.<you>.workers.dev/mcp/<COMIC69_KEY>`
- Others: an HTTP (streamable) MCP server at `https://comic69.<you>.workers.dev/mcp` with the header `Authorization: Bearer <COMIC69_KEY>`.

There the agent gives links or the images themselves (`uploads`) instead of file paths, and `export`
returns a download link. To publish, set `MANGATERS_URL` and the `MANGATERS_API_KEY` secret on the Worker.

Set it up once (needs the Workers Paid plan, for Containers): create an R2 bucket named `comic69`, then in
Workers & Pages import this repository with **Path** `cloud` and deploy command `npx wrangler deploy`, and add
the secret `COMIC69_KEY` (16+ characters). Every push to main redeploys it.

## Add it to your agent

You add comic69 from your agent's own MCP settings, the same way as any other MCP server. comic69 does
not touch your agent's settings. The server is started with this command:

```
uvx --from git+https://github.com/arkclennox/comic69 comic69 mcp
```

[`uvx`](https://docs.astral.sh/uv/) downloads comic69 the first time and keeps it up to date, so nothing
else has to be installed. If comic69 is already installed (`pip install`, or the start-mac / start-windows
launchers), use the command `comic69 mcp` instead. With the launchers that is
`~/comic69/.app/bin/comic69 mcp` (Windows: `%USERPROFILE%\comic69\.app\Scripts\comic69.exe mcp`).

The standard entry, for any agent that uses `mcpServers` JSON (Claude Desktop, Cursor, Gemini CLI, Windsurf...):

```json
{
  "mcpServers": {
    "comic69": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/arkclennox/comic69", "comic69", "mcp"]
    }
  }
}
```

Agents with their own command or format:

```bash
claude mcp add --scope user comic69 -- uvx --from git+https://github.com/arkclennox/comic69 comic69 mcp
codex mcp add comic69 -- uvx --from git+https://github.com/arkclennox/comic69 comic69 mcp
```

OpenCode (`opencode.json`):

```json
{ "mcp": { "comic69": { "type": "local", "command": ["uvx", "--from", "git+https://github.com/arkclennox/comic69", "comic69", "mcp"] } } }
```

Long jobs (fetching a whole chapter) can take a few minutes: in Codex, set `tool_timeout_sec = 300` under
`[mcp_servers.comic69]`. `--dir <folder>` picks another comics folder (default `~/comic69`, the one the
app uses, so comics show up in both).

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
