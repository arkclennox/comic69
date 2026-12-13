"""Publish targets. Built in: mangaters (REST API), folder, cbz. Add your own with register_target()."""
from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import Callable, Protocol

from ..util import Comic69Error


class Target(Protocol):
    name: str

    def publish(self, *, project, chapter, lang: str, pages: list[Path], options: dict, log=print) -> str:
        """Publish rendered pages; return a URL or path describing where they went."""


_TARGETS: dict[str, Callable[[], Target]] = {}
_loaded = False


def register_target(name: str, factory: Callable[[], Target]) -> None:
    _TARGETS[name] = factory


def get_target(name: str) -> Target:
    global _loaded
    if not _loaded:  # also when a custom target was registered first: the built-in ones must still be there
        _loaded = True
        custom = dict(_TARGETS)
        from . import builtin  # noqa: F401

        _TARGETS.update(custom)  # a target registered before this keeps its name

        for mod in filter(None, (os.environ.get("COMIC69_PLUGINS") or "").split(",")):
            importlib.import_module(mod.strip())
    if name not in _TARGETS:
        raise Comic69Error(f"Unknown publish target '{name}'. Available: {', '.join(sorted(_TARGETS))}")
    return _TARGETS[name]()
