# comic69

**An open, agent-agnostic toolkit for making, translating and publishing comics.**
Manga, manhwa, manhua, webtoons, western comics: from idea to script, panel art, lettering,
translation and a published chapter, with any AI agent or none at all.

[Bahasa Indonesia](README.id.md) · MIT licensed

- **Script & storyboard**: pages, panels, camera shots, characters and balloons in plain YAML;
  draft it with an LLM or write it yourself.
- **Panel art from anywhere**: AI image providers (OpenAI, Gemini, Replicate, local Stable
  Diffusion, any command), your own drawings, image URLs, or images your agent makes itself.
  Character reference images keep faces consistent.
- **Layout**: vertical webtoon strips or classic page grids.
- **Lettering**: speech, thought, shout, whisper, captions and sound effects, auto-wrapped and placed.
- **Translation**: translate the script and re-letter cleanly, or translate **finished image
  pages** (detect text, translate, clean balloons, typeset).
- **Publish**: to the [Mangaters](https://github.com/arkclennox/mangaters) reader through its agent
  API, or export CBZ / PDF / folders. Targets are plugins.
- **Works with any agent**: everything is a CLI command over a folder of YAML and images, plus
  [Agent Skills](skills/) (`SKILL.md`) and an [`AGENTS.md`](AGENTS.md). No API key? The agent can
  do each creative step itself through JSON hand-off files.

## Easiest: the web app (no terminal)

1. Install [Python](https://www.python.org/downloads/) (on Windows tick "Add python.exe to PATH").
2. Put the comic69 launcher on your Desktop, once:
   - **macOS**: open Terminal and paste
     `curl -fsSL https://raw.githubusercontent.com/arkclennox/comic69/main/start-mac.command -o ~/Desktop/comic69.command && chmod +x ~/Desktop/comic69.command`
   - **Windows**: open PowerShell and paste
     `iwr https://raw.githubusercontent.com/arkclennox/comic69/main/start-windows.bat -OutFile "$env:USERPROFILE\Desktop\comic69.bat"`
   - Or download this repo as ZIP (green **Code** button) and use `start-mac.command` / `start-windows.bat` from it.
3. Double-click **comic69** on your Desktop. The first start installs comic69 (1-3 minutes), then
   your browser opens it.

**Updates are automatic:** every start fetches the newest comic69 from GitHub, and
**Settings → Updates** updates a running app with one click. Your comics and settings live in
`~/comic69/` (Windows: `%USERPROFILE%\comic69`) and are never touched by updates; the app itself is
installed in `~/comic69/.app`.

**macOS says "Apple could not verify start-mac.command..."?** That happens to launchers downloaded
in a browser. Use the Terminal command above instead, or click **Done**, open **System Settings →
Privacy & Security** and click **Open Anyway**.

In the web app you create comics and characters, write the script with forms (or let AI draft it),
upload your own drawings or generate panels with AI, preview pages, translate (scripts or finished
pages) and publish to Mangaters. Connect an AI on the **Connect AI** page (subscription tools, your own model, or API keys); keys are stored in `~/comic69/.env`
on your computer.

**No API key? Use a plan you already pay for.** If Claude Code, Codex (ChatGPT), Gemini CLI or
OpenCode is installed and signed in on your computer, comic69 finds it and uses it for the text work
(script, translation, reading text on pages), read-only, in an empty temporary folder. Usage counts
against your own plan, under that tool's terms; on a shared server use API keys instead. You can also
point it at your own model on any OpenAI-compatible server (Ollama, LM Studio, OpenRouter...).
These are text only: AI pictures still need an image API key, Stable Diffusion on your computer, or
your own art. Comics are kept in `~/comic69/` (change with `comic69 ui --dir`).

The app listens only on your own computer. To run it on a server later: set `COMIC69_UI_PASSWORD`,
run `comic69 ui --host 0.0.0.0 --no-browser --dir /data/comics`, and put it behind HTTPS
(a reverse proxy such as Caddy or nginx).

## Install (command line)

Python 3.10+.

```bash
pip install "git+https://github.com/arkclennox/comic69"
# optional precise text detector for translating finished pages:
pip install "comic69[local] @ git+https://github.com/arkclennox/comic69"
```

Copy [`.env.example`](.env.example) to `.env` and fill in only the keys you use. Keys are read
from the environment only; comic69 never writes them anywhere.

## Quick start

```bash
comic69 init my-comic --title "The Lantern Cat" --lang en --format webtoon
cd my-comic
comic69 character momo --name Momo --description "small black cat with amber eyes, carries a paper lantern"
comic69 chapter new 1 --title "The Night Market"
comic69 script write -c 1 --idea "A lost girl meets a cat that guides people home" --pages 3 --provider anthropic
comic69 script check -c 1
comic69 panels generate -c 1 --provider gemini       # or: panels import / panels prompts
comic69 render -c 1                                  # -> chapters/001/out/en/page-001.png
comic69 translate script -c 1 --to id --provider openai
comic69 render -c 1 --lang id
comic69 publish -c 1 --lang id --dry-run
```

Try it offline with the sample: `cd examples/starter && comic69 panels generate -c 1 && comic69 render -c 1 --lang id`
(the default `placeholder` provider draws grey cards, so no key is needed).

Translate finished pages from another source (with the rights holder's permission):

```bash
comic69 translate images ./raw-chapter --from ko --to id --provider gemini --out ./translated
```

## Commands

| Command | What it does |
|---|---|
| `init`, `status`, `providers` | create a project, show progress, list providers/targets |
| `character ID` | add a character: `--description`, `--ref file`, `--generate` |
| `chapter new N`, `chapter from-images N DIR`, `chapter from-link N URL...` | new script, or a chapter made of finished pages (from a folder, or from links: a chapter web page, images, ZIP/CBZ, Drive/Dropbox; pages built with JavaScript are read in a hidden browser, installed on first use) |
| `script write`, `script check` | draft a script with an LLM; validate it |
| `panels generate / prompts / import / sync` | AI art, prompts for your agent, your own files or URLs |
| `render` | layout + lettering, any language |
| `translate script`, `translate images` | script translation; image-page translation |
| `export --as cbz/pdf/folder` | package a chapter |
| `publish` | send a chapter to Mangaters (or another target) |
| `ui` | open the web app (`--dir`, `--port`, `--host`, `--no-browser`) |

`comic69 <command> -h` shows every option. The folder and YAML format is in
[docs/script-format.md](docs/script-format.md); design notes in [docs/design.md](docs/design.md).

## Providers

| Kind | Built in | Choose with |
|---|---|---|
| Image | `placeholder`, `openai`, `gemini`, `replicate`, `a1111`, `command` | `--provider`, `COMIC69_IMAGE_PROVIDER`, `image_provider:` in comic.yaml |
| LLM (script, translation, reading pages) | `anthropic`, `openai`, `gemini`; `custom` (any OpenAI-compatible server: Ollama, LM Studio, OpenRouter...); installed subscription tools `claude-code`, `codex`, `gemini-cli`, `opencode`; `command` (pipe to any CLI) | `--provider`, `COMIC69_LLM_PROVIDER` |
| Text detection | vision LLM, local RT-DETR detector, your agent | `--detector llm/local/agent` |
| Inpainting | blur (built in), any command | `COMIC69_INPAINT_CMD` |
| Publish | `mangaters`, `folder`, `cbz` | `--target`, `publish.target` |

Model names are defaults that can be changed by environment variable (see `.env.example`).

### Your own provider or target

```python
# my_plugin.py  ->  export COMIC69_PLUGINS=my_plugin
from comic69.providers import register_image
from comic69.providers.base import ImageProvider

class MyModel(ImageProvider):
    name = "mymodel"
    def generate(self, prompt, *, width, height, negative="", refs=None, seed=None):
        ...  # return a PIL.Image

register_image("mymodel", MyModel)
```

`register_llm` and `comic69.targets.register_target` work the same way.

## Using it from an agent

Point your agent at [`AGENTS.md`](AGENTS.md). The skills in [`skills/`](skills/) follow the
Agent Skills format; copy them into your agent's skills folder (e.g. `.claude/skills/`) or just
let the agent read them.

**MCP:** comic69 is also an MCP server, so you can use it from your agent's own chat (Claude Code,
Codex, Gemini CLI, OpenCode, Claude Desktop, Cursor). The agent is the AI: no API key needed. Add it in your
agent's MCP settings like any other server:

```json
{ "mcpServers": { "comic69": { "command": "uvx", "args": ["--from", "git+https://github.com/arkclennox/comic69", "comic69", "mcp"] } } }
```

Per-agent commands and the tool list are in [docs/mcp.md](docs/mcp.md).

## Status

v0.1, early. Tested offline with the test suite (`pip install -e ".[dev]" && pytest -q`), with
network APIs stubbed. The local detector backend has not been run against the live model yet.
Contributions welcome.

## License

MIT, see [LICENSE](LICENSE). Bundled fonts are under the SIL Open Font License; see [NOTICE](NOTICE).
Make sure you have the rights to the comics you translate or publish.
