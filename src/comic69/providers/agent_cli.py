"""Use AI tools the user already has on this computer (their subscription / coding plan).

Each provider runs the tool's own non-interactive mode, read-only, in an empty temporary
folder, with the prompt on stdin (or as an argument) and any images copied in beside it.
Only text tasks (script, translation, reading text off pages) go through these tools;
picture generation still needs an image provider.

Usage counts against the user's own plan with that tool, under that tool's terms. These are
meant for running on your own computer; on a shared server use API keys instead.

Env per tool (all optional): COMIC69_<TOOL>_BIN (path to the program), COMIC69_<TOOL>_MODEL.
TOOL is CLAUDE_CODE, CODEX, GEMINI_CLI or OPENCODE.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..util import Comic69Error, env
from . import register_llm
from .base import LLMProvider, record_usage

TIMEOUT = 900


class AgentCLI(LLMProvider):
    name = ""
    program = ""
    env_prefix = ""
    install_hint = ""

    @classmethod
    def binary(cls) -> str | None:
        custom = os.environ.get(f"COMIC69_{cls.env_prefix}_BIN")
        if custom:
            return custom if (Path(custom).exists() or shutil.which(custom)) else None
        found = shutil.which(cls.program)
        if found:
            return found
        # Launchers started from Finder/Explorer often miss the shell's PATH (nvm, npm -g, ~/.local/bin).
        extra = os.pathsep.join(str(d) for d in _extra_dirs())
        return shutil.which(cls.program, path=extra) if extra else None

    def model(self) -> str | None:
        return env(f"COMIC69_{self.env_prefix}_MODEL") or None

    def argv(self, exe: str, prompt: str, images: list[str], out: Path) -> tuple[list[str], str | None]:
        """Return (arguments, stdin text)."""
        raise NotImplementedError

    def complete(self, prompt, *, system="", images=None):
        exe = self.binary()
        if not exe:
            raise Comic69Error(f"{self.program} is not installed on this computer. {self.install_hint}")
        text = (system + "\n\n" if system else "") + prompt
        with tempfile.TemporaryDirectory(prefix="comic69-ai-") as tmp:
            names = []
            for i, p in enumerate(images or [], 1):
                dst = Path(tmp) / f"image{i}{Path(p).suffix.lower() or '.png'}"
                shutil.copyfile(p, dst)
                names.append(dst.name)
            out = Path(tmp) / "answer.txt"
            args, stdin = self.argv(exe, text, names, out)
            try:
                run_env = dict(os.environ)  # node-based tools need `node`, which sits beside them
                run_env["PATH"] = str(Path(exe).parent) + os.pathsep + run_env.get("PATH", "")
                res = subprocess.run(args, input=stdin, capture_output=True, text=True, cwd=tmp, env=run_env,
                                     timeout=TIMEOUT, encoding="utf-8", errors="replace")
            except subprocess.TimeoutExpired:
                raise Comic69Error(f"{self.program} took longer than {TIMEOUT // 60} minutes") from None
            if res.returncode != 0:
                raise Comic69Error(failure_message(self.program, res.returncode, (res.stderr or "") + "\n" + (res.stdout or "")))
            record_usage()
            if out.exists() and out.read_text(encoding="utf-8").strip():
                return out.read_text(encoding="utf-8")
            return clean_output(res.stdout)


ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
# warnings about the person's own settings for other projects: not the reason a call failed
_NOISE = re.compile(r"^(Permission (allow|deny|ask) rule|Settings? (file|warning)|Warning:)", re.I)
_LOGIN = re.compile(r"not (logged|signed) in|please (run )?/?login|log ?in again|authenticat|invalid api key|unauthori[sz]ed|oauth token", re.I)
_LIMIT = re.compile(r"usage limit|rate limit|quota|limit reached|too many requests|credit balance", re.I)


def failure_message(program: str, code: int, text: str) -> str:
    lines = [ln for ln in ANSI.sub("", text).splitlines() if ln.strip() and not _NOISE.match(ln.strip())]
    msg = "\n".join(lines).strip()[-600:] or "it stopped without saying why"
    if _LOGIN.search(msg):
        return f"AI_LOGIN: {program} is not signed in ({msg})"
    if _LIMIT.search(msg):
        return f"AI_LIMIT: {program} hit its plan's usage limit ({msg})"
    return f"AI_FAILED: {program} failed ({code}): {msg}"


def clean_output(text: str) -> str:
    """Drop colour codes and the status line some tools print before the answer."""
    lines = ANSI.sub("", text).splitlines()
    while lines and (not lines[0].strip() or lines[0].lstrip().startswith(">")):
        lines.pop(0)
    return "\n".join(lines)


def _extra_dirs() -> list[Path]:
    home = Path.home()
    dirs = [home / ".local/bin", home / ".claude/local", home / ".opencode/bin", home / ".npm-global/bin",
            home / ".bun/bin", home / ".volta/bin", Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
    dirs += sorted((home / ".nvm/versions/node").glob("*/bin"), reverse=True)
    if os.environ.get("APPDATA"):
        dirs.append(Path(os.environ["APPDATA"]) / "npm")
    dirs += _npm_global_bin()
    return [d for d in dirs if d.is_dir()]


_NPM_BIN: list[Path] | None = None


def _npm_global_bin() -> list[Path]:
    """Where `npm install -g` puts programs (it differs between Node installs)."""
    global _NPM_BIN
    if _NPM_BIN is None:
        _NPM_BIN = []
        home = Path.home()
        cands = [shutil.which("npm"), *(str(d / "npm") for d in (Path("/opt/homebrew/bin"), Path("/usr/local/bin"), home / ".volta/bin"))]
        cands += [str(d / "npm") for d in sorted((home / ".nvm/versions/node").glob("*/bin"), reverse=True)]
        npm = next((c for c in cands if c and Path(c).exists()), None)
        if npm:
            try:
                env = dict(os.environ, PATH=str(Path(npm).parent) + os.pathsep + os.environ.get("PATH", ""))
                r = subprocess.run([npm, "prefix", "-g"], capture_output=True, text=True, timeout=15, env=env, stdin=subprocess.DEVNULL)
                prefix = Path(r.stdout.strip())
                if r.returncode == 0 and str(prefix):
                    _NPM_BIN = [prefix if os.name == "nt" else prefix / "bin"]
            except (OSError, subprocess.TimeoutExpired):
                pass
    return _NPM_BIN


class ClaudeCode(AgentCLI):
    """Claude Code (`claude -p`), with a Claude Pro/Max plan or Anthropic account.

    Called lean, so a call costs about what the same request to the API would: the images go in
    directly with the prompt (one turn, no Read tool round trips), no tools, no MCP servers, no
    skills, the person's own settings ignored, and a one-line system prompt instead of Claude Code's
    long coding prompt. Default model: sonnet (set COMIC69_CLAUDE_CODE_MODEL to change).
    """
    name, program, env_prefix = "claude-code", "claude", "CLAUDE_CODE"
    install_hint = "Install Claude Code and sign in once: https://claude.com/claude-code"
    SYSTEM = "You are a precise assistant inside a comic tool. Follow the instructions exactly and reply with only what is asked."

    def model(self) -> str | None:
        return env("COMIC69_CLAUDE_CODE_MODEL") or "sonnet"

    def lean_args(self, exe, system):
        return [exe, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
                "--tools", "", "--strict-mcp-config", "--setting-sources", "project", "--no-session-persistence",
                "--disable-slash-commands", "--system-prompt", system or self.SYSTEM, "--model", self.model()]

    def complete(self, prompt, *, system="", images=None):
        import json as _json

        from ..util import b64_image

        exe = self.binary()
        if not exe:
            raise Comic69Error(f"{self.program} is not installed on this computer. {self.install_hint}")
        content = [{"type": "text", "text": prompt}]
        for p in images or []:
            mime, data = b64_image(Path(p))
            content.append({"type": "image", "source": {"type": "base64", "media_type": mime, "data": data}})
        msg = _json.dumps({"type": "user", "message": {"role": "user", "content": content}})
        with tempfile.TemporaryDirectory(prefix="comic69-ai-") as tmp:
            run_env = dict(os.environ)
            run_env["PATH"] = str(Path(exe).parent) + os.pathsep + run_env.get("PATH", "")
            try:
                res = subprocess.run(self.lean_args(exe, system), input=msg + "\n", capture_output=True, text=True,
                                     cwd=tmp, env=run_env, timeout=TIMEOUT, encoding="utf-8", errors="replace")
            except subprocess.TimeoutExpired:
                raise Comic69Error(f"{self.program} took longer than {TIMEOUT // 60} minutes") from None
        if res.returncode != 0 and re.search(r"unknown option|unexpected argument|requires", res.stderr or "", re.I):
            return super().complete(prompt, system=system, images=images)  # an older Claude Code: plain mode
        result = None
        for line in (res.stdout or "").splitlines():
            if line.startswith("{") and '"type":"result"' in line.replace(" ", ""):
                try:
                    result = _json.loads(line)
                except ValueError:
                    pass
        if result is None or res.returncode != 0 or result.get("is_error"):
            detail = (result or {}).get("result") or ""
            raise Comic69Error(failure_message(self.program, res.returncode or 1, f"{res.stderr or ''}\n{detail}"))
        u = result.get("usage") or {}
        record_usage((u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)
                     + (u.get("cache_creation_input_tokens") or 0), u.get("output_tokens"))
        return result.get("result") or ""

    def argv(self, exe, prompt, images, out):
        # plain mode, for Claude Code versions without the lean flags
        if images:
            prompt += "\n\nThe images are these files in the current folder (open them with the Read tool): " + ", ".join(images)
        # --setting-sources project: ignore the person's own ~/.claude settings (rules made for other
        # projects can stop the call); the empty work folder has no project settings.
        args = [exe, "-p", "--setting-sources", "project", "--output-format", "text", "--allowedTools", "Read",
                "--disallowedTools", "Bash", "Edit", "Write", "WebFetch", "WebSearch", "--model", self.model()]
        return args, prompt


class Codex(AgentCLI):
    """OpenAI Codex CLI (`codex exec`), with a ChatGPT plan or OpenAI account."""
    name, program, env_prefix = "codex", "codex", "CODEX"
    install_hint = "Install the Codex CLI and sign in once: https://developers.openai.com/codex"

    def argv(self, exe, prompt, images, out):
        args = [exe, "exec", "--skip-git-repo-check", "--ephemeral", "-s", "read-only", "-o", str(out)]
        for n in images:
            args += ["-i", n]
        if self.model():
            args += ["-m", self.model()]
        return args + ["-"], prompt


class GeminiCLI(AgentCLI):
    """Google Gemini CLI (`gemini -p`), with a Google account or Gemini plan."""
    name, program, env_prefix = "gemini-cli", "gemini", "GEMINI_CLI"
    install_hint = "Install Gemini CLI and sign in once: https://geminicli.com"

    def argv(self, exe, prompt, images, out):
        tail = " ".join("@" + n for n in images) if images else ""
        args = [exe, "--approval-mode", "plan", "-o", "text", "-p", tail or " "]
        if self.model():
            args += ["-m", self.model()]
        return args, prompt


class OpenCode(AgentCLI):
    """OpenCode (`opencode run`), with whatever provider/plan you set up in OpenCode."""
    name, program, env_prefix = "opencode", "opencode", "OPENCODE"
    install_hint = "Install OpenCode and connect a provider once: https://opencode.ai"

    def argv(self, exe, prompt, images, out):
        # The prompt goes in as a file, so long scripts are fine on every OS.
        (out.parent / "prompt.md").write_text(prompt, encoding="utf-8")
        args = [exe, "run", "-f", "prompt.md"]
        for n in images:
            args += ["-f", n]
        if self.model():
            args += ["-m", self.model()]
        return args + ["--", "Follow the instructions in the attached prompt.md exactly and reply with only the answer."], None


AGENTS = (ClaudeCode, Codex, GeminiCLI, OpenCode)


def detected() -> dict[str, bool]:
    return {a.name: bool(a.binary()) for a in AGENTS}


for _cls in AGENTS:
    register_llm(_cls.name, _cls)
