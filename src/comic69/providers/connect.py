"""Connecting an AI from the web app: status, install, sign-in, model list, connection test.

Everything here runs on the user's own computer, for tools and keys the user chose.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import time
from pathlib import Path

from ..util import Comic69Error, env, http
from . import llm_provider
from .agent_cli import AGENTS, clean_output

WINDOWS = platform.system() == "Windows"
MAC = platform.system() == "Darwin"

# How to install each tool. Native installers where the vendor offers one, else npm (needs Node.js).
INSTALL = {
    "claude-code": {"unix": "curl -fsSL https://claude.ai/install.sh | bash",
                    "windows": "powershell -NoProfile -ExecutionPolicy Bypass -Command \"irm https://claude.ai/install.ps1 | iex\"",
                    "url": "https://code.claude.com/docs/en/setup"},
    "opencode": {"unix": "curl -fsSL https://opencode.ai/install | bash", "npm": "opencode-ai", "url": "https://opencode.ai/docs"},
    "codex": {"npm": "@openai/codex", "url": "https://developers.openai.com/codex"},
    "gemini-cli": {"npm": "@google/gemini-cli", "url": "https://geminicli.com"},
}
# The command that signs the user in (opened in a Terminal window so they can follow the prompts).
LOGIN = {"claude-code": ["auth", "login"], "codex": ["login"], "gemini-cli": [], "opencode": ["auth", "login"]}
# Model hints when the tool can't list its models.
SUGGEST = {
    "claude-code": ["sonnet", "opus", "haiku", "fable"],
    "codex": [],
    "gemini-cli": ["auto", "gemini-2.5-pro", "gemini-2.5-flash"],
    "opencode": [],
    "anthropic": ["claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5"],
    "openai": ["gpt-5-mini", "gpt-5"],
    "gemini": ["gemini-2.5-flash", "gemini-2.5-pro"],
}
MODEL_ENV = {"claude-code": "COMIC69_CLAUDE_CODE_MODEL", "codex": "COMIC69_CODEX_MODEL", "gemini-cli": "COMIC69_GEMINI_CLI_MODEL",
             "opencode": "COMIC69_OPENCODE_MODEL", "anthropic": "COMIC69_ANTHROPIC_MODEL", "openai": "COMIC69_OPENAI_MODEL",
             "gemini": "COMIC69_GEMINI_MODEL", "custom": "COMIC69_CUSTOM_MODEL"}
KEY_ENV = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY"}
AGENT = {a.name: a for a in AGENTS}


def _run(args: list[str], timeout: float = 20) -> subprocess.CompletedProcess | None:
    exe = Path(args[0])
    run_env = dict(os.environ)
    run_env["PATH"] = str(exe.parent) + os.pathsep + run_env.get("PATH", "")
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout, env=run_env,
                              stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return None


def signed_in(name: str, exe: str) -> bool | None:
    """True / False when the tool can tell us, None when we can't know without trying."""
    if name == "claude-code":
        r = _run([exe, "auth", "status"])
        if r and r.stdout.strip().startswith("{"):
            try:
                return bool(json.loads(r.stdout).get("loggedIn"))
            except ValueError:
                return None
        return None
    if name == "codex":
        r = _run([exe, "login", "status"])
        return None if r is None else r.returncode == 0 and "not logged in" not in (r.stdout + r.stderr).lower()
    if name == "gemini-cli":
        home = Path.home() / ".gemini"
        if (home / "oauth_creds.json").exists():  # (comic69 does not pass its GEMINI_API_KEY to the CLI)
            return True
        return False if not (home / "settings.json").exists() else None
    if name == "opencode":
        return True  # OpenCode has free models that need no sign-in
    return None


def status() -> dict:
    out = {}
    for name, cls in AGENT.items():
        exe = cls.binary()
        old = name == "opencode" and bool(exe) and opencode_major(exe) == 1
        if old:
            exe = None  # OpenCode 1.x: show the Install step again, which puts OpenCode 2 in its place
        out[name] = {"installed": bool(exe), "outdated": old, "path": exe, "signed_in": signed_in(name, exe) if exe else False,
                     "model": os.environ.get(MODEL_ENV[name], ""), "install_url": INSTALL[name]["url"]}
    for name, k in KEY_ENV.items():
        out[name] = {"key": bool(os.environ.get(k)), "model": os.environ.get(MODEL_ENV[name], "")}
    out["custom"] = {"url": os.environ.get("COMIC69_CUSTOM_BASE_URL", ""), "model": os.environ.get("COMIC69_CUSTOM_MODEL", "")}
    out["npm"] = bool(shutil.which("npm") or _npm_path())
    return out


def opencode_major(exe: str) -> int | None:
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"(\d+)\.\d+", r.stdout + r.stderr)
    return int(m.group(1)) if m else None


def _npm_path() -> str | None:
    from .agent_cli import _extra_dirs

    return shutil.which("npm", path=os.pathsep.join(str(d) for d in _extra_dirs()))


NICE = {"claude-code": "Claude Code", "codex": "Codex", "gemini-cli": "Gemini CLI", "opencode": "OpenCode"}


def _opencode_target() -> str:
    os_name = "darwin" if MAC else "windows" if WINDOWS else "linux"
    m = platform.machine().lower()
    arch = "arm64" if m in ("arm64", "aarch64") else "x64"
    target = f"{os_name}-{arch}"
    if MAC and arch == "x64":
        try:
            r = subprocess.run(["sysctl", "-n", "hw.optional.avx2_0"], capture_output=True, text=True, timeout=10,
                               stdin=subprocess.DEVNULL)
            avx2 = r.stdout.strip() == "1"
        except (OSError, subprocess.TimeoutExpired):
            avx2 = False
        if not avx2:
            target += "-baseline"
    if os_name == "linux" and Path("/etc/alpine-release").exists():
        target += "-musl"
    return target


def check_integrity(data: bytes, integrity: str | None, what: str) -> None:
    """Compare a download with the registry's Subresource Integrity string ("sha512-<base64>")."""
    import base64
    import hashlib

    for item in (integrity or "").split():
        algo, _, want = item.partition("-")
        if algo == "sha512":
            if base64.b64encode(hashlib.sha512(data).digest()).decode() != want:
                raise Comic69Error(f"the {what} download does not match the registry's checksum; not installing it")
            return
    raise Comic69Error(f"the registry gave no sha512 checksum for {what}; not installing it")


def install_opencode_direct(log) -> Path:
    """Get OpenCode's program straight from the npm registry: no Node.js, no shell script, works offline
    from opencode.ai (its installer stops with 'Failed to fetch version information' when that site is down)."""
    import io
    import tarfile

    # OpenCode 2 lives in @opencode/cli. Never install the old 1.x "opencode-ai" package: it can't open
    # the data folder once OpenCode 2 has used it ("Database is not empty and has no session table").
    meta = http("GET", "https://registry.npmjs.org/@opencode%2fcli/latest", timeout=60).json()
    pkg = f"@opencode/cli-{_opencode_target()}"
    version = (meta.get("optionalDependencies") or {}).get(pkg) or meta["version"]
    info = http("GET", f"https://registry.npmjs.org/{pkg.replace('/', '%2f')}/{version}", timeout=60).json()
    log(f"Downloading OpenCode {version} ({pkg})...")
    data = http("GET", info["dist"]["tarball"], timeout=900, max_bytes=600 * 1024 * 1024).content
    check_integrity(data, (info.get("dist") or {}).get("integrity"), pkg)
    exe = "opencode.exe" if WINDOWS else "opencode"
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        member = next((m for m in tar.getmembers() if m.isfile() and m.name.endswith("/bin/" + exe)), None)
        if member is None:
            raise Comic69Error(f"the OpenCode package for {pkg} has no program in it")
        binary = tar.extractfile(member).read()
    dest = Path.home() / ".opencode" / "bin" / exe
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    tmp.write_bytes(binary)
    tmp.chmod(0o755)
    tmp.replace(dest)
    log(f"Installed {dest}")
    return dest


def install(name: str, log) -> str:
    try:
        return _install(name, log)
    except Comic69Error as e:
        msg = str(e)
        if msg.startswith(("NODE_MISSING", "INSTALL_FAILED", "Unknown tool")):
            raise
        raise Comic69Error(f"INSTALL_FAILED: {NICE.get(name, name)} could not be installed. {msg}") from None


def _install(name: str, log) -> str:
    spec = INSTALL.get(name) or {}
    if name == "opencode":
        try:
            install_opencode_direct(log)
            return _found(name)
        except Exception as e:  # registry unreachable: fall back to the vendor's installer below
            log(f"Direct download did not work ({e}); trying OpenCode's own installer")
    if WINDOWS and spec.get("windows"):
        cmd = spec["windows"]
    elif not WINDOWS and spec.get("unix"):
        cmd = spec["unix"]
    elif spec.get("npm"):
        npm = shutil.which("npm") or _npm_path()
        if not npm:
            raise Comic69Error("NODE_MISSING: install Node.js first from https://nodejs.org (the LTS button), then try again.")
        cmd = f'"{npm}" install -g {spec["npm"]}' if WINDOWS else f"{shlex.quote(npm)} install -g {spec['npm']}"
    else:
        raise Comic69Error(f"Unknown tool {name}")
    log("$ " + cmd)
    # bash -c, not a login shell (which runs the person's profile scripts); PATH gets the folders where
    # node/npm usually live instead, because comic69 started from the desktop has a short PATH.
    from .agent_cli import _extra_dirs

    run_env = dict(os.environ)
    run_env["PATH"] = os.pathsep.join([*(str(d) for d in _extra_dirs()), run_env.get("PATH", "") or "/usr/bin:/bin"])
    shell = ["cmd", "/c", cmd] if WINDOWS else ["/bin/bash", "-c", cmd]
    r = subprocess.run(shell, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=900, encoding="utf-8",
                       errors="replace", env=run_env)
    tail = clean_output((r.stdout or "") + "\n" + (r.stderr or ""))[-1500:]
    if tail.strip():
        log(tail)
    if r.returncode != 0:
        last = [ln for ln in tail.splitlines() if ln.strip()][-1:] or [f"exit code {r.returncode}"]
        raise Comic69Error(f"INSTALL_FAILED: {NICE.get(name, name)} could not be installed. {last[0]}")
    return _found(name)


def _found(name: str) -> str:
    from . import agent_cli

    agent_cli._NPM_BIN = None  # look again now that something was installed
    if not AGENT[name].binary():
        raise Comic69Error("Installed, but comic69 can't find the program yet. Close comic69 and start it again.")
    return "installed"


def open_login(name: str) -> str:
    """Open a Terminal window running the tool's sign-in, so the user can follow its prompts."""
    exe = AGENT[name].binary()
    if not exe:
        raise Comic69Error("Install it first.")
    args = [exe, *LOGIN[name]]
    line = " ".join(shlex.quote(a) for a in args)
    if MAC:
        script = f'tell application "Terminal" to do script "{line.replace(chr(92), chr(92) * 2).replace(chr(34), chr(92) + chr(34))}"'
        subprocess.Popen(["osascript", "-e", script, "-e", 'tell application "Terminal" to activate'])
    elif WINDOWS:
        subprocess.Popen(["cmd", "/c", "start", "cmd", "/k", subprocess.list2cmdline(args)])
    else:
        term = next((t for t in ("x-terminal-emulator", "gnome-terminal", "konsole", "xterm") if shutil.which(t)), None)
        if not term:
            raise Comic69Error(f"Open a terminal and run: {line}")
        subprocess.Popen([term, "-e", line] if term != "gnome-terminal" else [term, "--", *args])
    return line


def models(name: str) -> list[str]:
    """Models the user can pick for this AI; an empty list means 'type a name' (or keep the default)."""
    found: list[str] = []
    try:
        if name == "opencode":
            exe = AGENT[name].binary()
            r = exe and _run([exe, "models"], timeout=40)
            if r and r.returncode == 0:
                found = [ln.strip() for ln in clean_output(r.stdout).splitlines() if re.fullmatch(r"[\w.-]+/[\w.:/-]+", ln.strip())]
        elif name == "gemini-cli":
            exe = AGENT[name].binary()
            r = exe and _run([exe, "--list-models"], timeout=40)
            if r and r.returncode == 0:
                found = re.findall(r"^([\w.-]+) \(", clean_output(r.stdout), re.M)
        elif name == "openai" and os.environ.get("OPENAI_API_KEY"):
            base = (env("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
            data = http("GET", f"{base}/models", timeout=20, headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}).json()
            found = sorted(m["id"] for m in data.get("data", []) if re.match(r"(gpt|o\d|chatgpt)", m["id"]))
        elif name == "anthropic" and os.environ.get("ANTHROPIC_API_KEY"):
            data = http("GET", "https://api.anthropic.com/v1/models?limit=100", timeout=20,
                        headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"}).json()
            found = [m["id"] for m in data.get("data", [])]
        elif name == "gemini" and os.environ.get("GEMINI_API_KEY"):
            data = http("GET", "https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", timeout=20,
                        headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}).json()
            found = [m["name"].split("/", 1)[-1] for m in data.get("models", [])
                     if "generateContent" in m.get("supportedGenerationMethods", []) and "gemini" in m["name"]]
        elif name == "custom" and os.environ.get("COMIC69_CUSTOM_BASE_URL"):
            base = os.environ["COMIC69_CUSTOM_BASE_URL"].rstrip("/")
            key = os.environ.get("COMIC69_CUSTOM_API_KEY") or "none"
            data = http("GET", f"{base}/models", timeout=20, headers={"Authorization": f"Bearer {key}"}).json()
            found = sorted(m["id"] for m in data.get("data", []))
    except Exception:  # a list is a convenience: fall back to suggestions
        found = []
    return found or SUGGEST.get(name, [])


def test(name: str) -> dict:
    """Send a tiny prompt and report what came back, and how long it took."""
    t0 = time.time()
    answer = llm_provider(name).complete("Reply with exactly the word OK and nothing else.")
    return {"ok": "ok" in answer.lower(), "answer": answer.strip()[:200], "seconds": round(time.time() - t0, 1)}
