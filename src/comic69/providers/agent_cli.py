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
from .base import LLMProvider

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
                msg = (res.stderr or res.stdout or "").strip()[-800:]
                raise Comic69Error(f"{self.program} failed ({res.returncode}): {msg}")
            if out.exists() and out.read_text(encoding="utf-8").strip():
                return out.read_text(encoding="utf-8")
            return clean_output(res.stdout)


ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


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
    """Claude Code (`claude -p`), with a Claude Pro/Max plan or Anthropic account."""
    name, program, env_prefix = "claude-code", "claude", "CLAUDE_CODE"
    install_hint = "Install Claude Code and sign in once: https://claude.com/claude-code"

    def argv(self, exe, prompt, images, out):
        if images:
            prompt += "\n\nThe images are these files in the current folder (open them with the Read tool): " + ", ".join(images)
        args = [exe, "-p", "--output-format", "text", "--allowedTools", "Read",
                "--disallowedTools", "Bash", "Edit", "Write", "WebFetch", "WebSearch"]
        if self.model():
            args += ["--model", self.model()]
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
