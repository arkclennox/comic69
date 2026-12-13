"""Connect comic69 to the AI agents on this computer, so the person can ask their agent to make,
translate or publish comics from the agent's own window.

Each agent keeps its MCP servers in its own settings file. `connect(name)` adds comic69 there
(keeping everything else, with a .bak copy of the file first); `snippet(name)` gives the same
settings as text to copy by hand.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .util import Comic69Error

NAME = "comic69"
AGENTS = ("claude-code", "codex", "gemini-cli", "opencode", "claude-desktop", "cursor")
LABEL = {"claude-code": "Claude Code", "codex": "Codex", "gemini-cli": "Gemini CLI", "opencode": "OpenCode",
         "claude-desktop": "Claude Desktop", "cursor": "Cursor"}


def home_dir(directory: str | None = None) -> Path:
    return Path(directory or os.environ.get("COMIC69_HOME") or Path.home() / "comic69").expanduser().resolve()


def command(directory: str | None = None) -> list[str]:
    """How an agent starts comic69's MCP server: this very Python, so it always finds comic69."""
    return [sys.executable, "-m", "comic69", "mcp", "--dir", str(home_dir(directory))]


# ---------------- where each agent keeps its settings ----------------

def _appdata() -> Path:
    return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")


def config_path(name: str) -> Path | None:
    h = Path.home()
    if name == "codex":
        return Path(os.environ.get("CODEX_HOME") or h / ".codex") / "config.toml"
    if name == "gemini-cli":
        return h / ".gemini" / "settings.json"
    if name == "opencode":
        base = Path(os.environ.get("XDG_CONFIG_HOME") or h / ".config") / "opencode"
        for n in ("opencode.json", "opencode.jsonc"):
            if (base / n).exists():
                return base / n
        return base / "opencode.json"
    if name == "claude-desktop":
        if sys.platform == "darwin":
            return h / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
        if os.name == "nt":
            return _appdata() / "Claude" / "claude_desktop_config.json"
        return h / ".config" / "Claude" / "claude_desktop_config.json"
    if name == "cursor":
        return h / ".cursor" / "mcp.json"
    if name == "claude-code":
        return h / ".claude.json"
    return None


def _binary(name: str) -> str | None:
    from .providers.agent_cli import AGENTS as CLIS

    for a in CLIS:
        if a.name == name:
            return a.binary()
    return None


def installed(name: str) -> bool:
    if name in ("claude-code", "codex", "gemini-cli", "opencode"):
        return bool(_binary(name)) or bool(config_path(name) and config_path(name).parent.exists() and name != "claude-code")
    p = config_path(name)
    return bool(p and p.parent.exists())


# ---------------- reading and writing settings files ----------------

def _strip_jsonc(text: str) -> str:
    """Remove // and /* */ comments and trailing commas (JSONC), leaving strings alone."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            continue
        else:
            out.append(c)
        i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def _read_json(p: Path) -> dict:
    if not p.exists() or not p.read_text(encoding="utf-8").strip():
        return {}
    text = p.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        try:
            data = json.loads(_strip_jsonc(text))
        except json.JSONDecodeError as e:
            raise Comic69Error(f"SETTINGS_UNREADABLE: {p} could not be read ({e}). Add comic69 by hand with the text shown.") from None
    if not isinstance(data, dict):
        raise Comic69Error(f"SETTINGS_UNREADABLE: {p} is not a settings object")
    return data


def _backup(p: Path) -> None:
    if p.exists():
        shutil.copy2(p, p.with_name(p.name + ".comic69.bak"))


def _write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    _backup(p)
    tmp = p.with_name(p.name + ".comic69.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)


def _toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)  # a JSON string is a valid TOML basic string


def _codex_block(cmd: list[str]) -> str:
    return (f"[mcp_servers.{NAME}]\n"
            f"command = {_toml_str(cmd[0])}\n"
            f"args = [{', '.join(_toml_str(a) for a in cmd[1:])}]\n"
            "startup_timeout_sec = 60\n"
            "tool_timeout_sec = 300\n")


_CODEX_HEAD = re.compile(r"^\s*\[\s*mcp_servers\s*\.\s*(?:\"comic69\"|'comic69'|comic69)\s*(?:\.[^\]]*)?\]\s*$")


def _codex_remove(text: str) -> str:
    """Drop [mcp_servers.comic69] and its sub-tables from a config.toml, keep the rest as written."""
    out, skip = [], False
    for line in text.splitlines(keepends=True):
        s = line.strip()
        if s.startswith("[") and not s.startswith("[["):
            skip = bool(_CODEX_HEAD.match(s))
        elif s.startswith("[["):
            skip = False
        if not skip:
            out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "".join(out))


# ---------------- per agent ----------------

def entry(name: str, directory: str | None = None) -> dict:
    cmd = command(directory)
    if name == "opencode":
        return {"type": "local", "command": cmd, "enabled": True, "timeout": 300000}
    if name == "gemini-cli":
        return {"command": cmd[0], "args": cmd[1:], "timeout": 300000}
    return {"command": cmd[0], "args": cmd[1:]}


def snippet(name: str, directory: str | None = None) -> dict:
    """{'file': where it goes, 'text': what to paste, 'command': a terminal command if the agent has one}."""
    cmd = command(directory)
    p = config_path(name)
    if name == "codex":
        return {"file": str(p), "text": _codex_block(cmd), "command": " ".join(_q(x) for x in ["codex", "mcp", "add", NAME, "--", *cmd])}
    if name == "claude-code":
        return {"file": str(p), "text": json.dumps({"mcpServers": {NAME: {"type": "stdio", **entry(name, directory)}}}, indent=2, ensure_ascii=False),
                "command": " ".join(_q(x) for x in ["claude", "mcp", "add", "--scope", "user", NAME, "--", *cmd])}
    key = "mcp" if name == "opencode" else "mcpServers"
    out = {"file": str(p), "text": json.dumps({key: {NAME: entry(name, directory)}}, indent=2, ensure_ascii=False)}
    return out


def _q(s: str) -> str:
    return s if re.fullmatch(r"[A-Za-z0-9_./:=@-]+", s) else ('"' + s.replace('"', '\\"') + '"')


def connected(name: str, directory: str | None = None) -> bool:
    try:
        if name == "claude-code":
            data = _read_json(config_path(name))
            servers = dict(data.get("mcpServers") or {})
            return NAME in servers
        p = config_path(name)
        if not p or not p.exists():
            return False
        if name == "codex":
            return any(_CODEX_HEAD.match(ln.strip()) for ln in p.read_text(encoding="utf-8").splitlines())
        data = _read_json(p)
        if name == "opencode":
            mcp = data.get("mcp") or {}
            return NAME in mcp or NAME in (mcp.get("servers") or {})
        return NAME in (data.get("mcpServers") or {})
    except (Comic69Error, OSError):
        return False


def connect(name: str, directory: str | None = None) -> str:
    if name not in AGENTS:
        raise Comic69Error(f"Unknown agent '{name}'. Choose one of: {', '.join(AGENTS)}")
    cmd = command(directory)
    if name == "claude-code":
        exe = _binary(name)
        if not exe:
            raise Comic69Error("NOT_INSTALLED: Claude Code is not installed on this computer.")
        subprocess.run([exe, "mcp", "remove", "--scope", "user", NAME], capture_output=True, text=True, timeout=60)
        r = subprocess.run([exe, "mcp", "add", "--scope", "user", NAME, "--", *cmd], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise Comic69Error(f"Claude Code refused: {(r.stderr or r.stdout).strip()[-400:]}")
        return "Added to Claude Code (all folders). Restart Claude Code to see it."
    p = config_path(name)
    if name == "codex":
        text = p.read_text(encoding="utf-8") if p.exists() else ""
        text = _codex_remove(text).rstrip()
        _write(p, (text + "\n\n" if text else "") + _codex_block(cmd))
        return str(p)
    data = _read_json(p)
    if name == "opencode":
        data.setdefault("$schema", "https://opencode.ai/config.json")
        mcp = data.setdefault("mcp", {})
        if isinstance(mcp.get("servers"), dict):  # OpenCode 2 layout
            mcp["servers"][NAME] = {"type": "local", "command": cmd, "disabled": False}
        else:
            mcp[NAME] = entry(name, directory)
    else:
        data.setdefault("mcpServers", {})[NAME] = entry(name, directory)
    _write(p, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return str(p)


def disconnect(name: str, directory: str | None = None) -> str:
    if name == "claude-code":
        exe = _binary(name)
        if not exe:
            raise Comic69Error("NOT_INSTALLED: Claude Code is not installed on this computer.")
        subprocess.run([exe, "mcp", "remove", "--scope", "user", NAME], capture_output=True, text=True, timeout=60)
        return "removed"
    p = config_path(name)
    if not p or not p.exists():
        return "nothing to remove"
    if name == "codex":
        _write(p, _codex_remove(p.read_text(encoding="utf-8")))
        return str(p)
    data = _read_json(p)
    if name == "opencode":
        mcp = data.get("mcp") or {}
        mcp.pop(NAME, None)
        (mcp.get("servers") or {}).pop(NAME, None)
    else:
        (data.get("mcpServers") or {}).pop(NAME, None)
    _write(p, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return str(p)


def status(directory: str | None = None) -> dict:
    return {
        "command": command(directory),
        "agents": [{"name": n, "label": LABEL[n], "installed": installed(n), "connected": connected(n, directory),
                    "auto": n != "claude-code" or bool(_binary(n)), **snippet(n, directory)} for n in AGENTS],
    }
