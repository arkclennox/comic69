"""Install optional Python packages on first use, with the app's own pip, so nobody needs a terminal.

Set COMIC69_NO_AUTO_INSTALL=1 to turn this off.
"""
from __future__ import annotations

import importlib
import importlib.util
import os
import shutil
import subprocess
import sys

from .util import Comic69Error


def missing(modules: list[str]) -> list[str]:
    importlib.invalidate_caches()
    out = []
    for mod in modules:
        try:
            importlib.import_module(mod)
        except ImportError:
            out.append(mod)
    return out


def ensure(packages: dict[str, str], what: str, log=print) -> None:
    """packages maps import name -> pip name. Installs the ones that can't be imported."""
    need = missing(list(packages))
    if not need:
        return
    pip_names = [packages[m] for m in need]
    if os.environ.get("COMIC69_NO_AUTO_INSTALL"):
        raise Comic69Error(f"{what} needs {', '.join(pip_names)} (pip install {' '.join(pip_names)})")
    log(f"Installing {what}, one time only ({', '.join(pip_names)})...")
    try:
        r = _install(pip_names, log)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Comic69Error(f"could not install {', '.join(pip_names)}: {e}")
    if r.returncode != 0 or missing(need):
        tail = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or [""]
        raise Comic69Error(f"could not install {', '.join(pip_names)}: {tail[0]}")
    log("Installed.")


def _run(args: list[str], timeout: float = 900) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)


def _has_pip() -> bool:
    importlib.invalidate_caches()
    return importlib.util.find_spec("pip") is not None


def _install(pip_names: list[str], log) -> subprocess.CompletedProcess:
    """pip into this Python; environments made by uv (uv tool install, uvx) have no pip: use uv, else ensurepip."""
    pip = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *pip_names]
    if _has_pip():
        return _run(pip)
    uv = shutil.which("uv")
    if uv:
        return _run([uv, "pip", "install", "--python", sys.executable, *pip_names])
    log("  this Python has no pip; setting it up first")
    r = _run([sys.executable, "-m", "ensurepip", "--upgrade"])
    if r.returncode != 0:
        return r
    return _run(pip)
