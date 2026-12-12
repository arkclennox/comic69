"""Pluggable providers.

Two kinds:
  * image providers turn a prompt (plus optional reference images) into a picture;
  * LLM providers answer a text prompt, optionally with images (used for writing
    scripts, translating, and reading text off finished comic pages).

Pick one with --provider NAME, an env var (COMIC69_IMAGE_PROVIDER / COMIC69_LLM_PROVIDER)
or comic.yaml (image_provider / llm_provider). Add your own by dropping a module that
calls register_image()/register_llm(), and listing it in COMIC69_PLUGINS (comma-separated
importable module names).
"""
from __future__ import annotations

import importlib
import os
from typing import Callable

from ..util import Comic69Error
from .base import ImageProvider, LLMProvider

_IMAGE: dict[str, Callable[[], ImageProvider]] = {}
_LLM: dict[str, Callable[[], LLMProvider]] = {}


def register_image(name: str, factory: Callable[[], ImageProvider]) -> None:
    _IMAGE[name] = factory


def register_llm(name: str, factory: Callable[[], LLMProvider]) -> None:
    _LLM[name] = factory


def _load_builtin() -> None:
    if _IMAGE:
        return
    from . import agent_cli, image_providers, llm_providers  # noqa: F401  (they register themselves)

    for mod in filter(None, (os.environ.get("COMIC69_PLUGINS") or "").split(",")):
        importlib.import_module(mod.strip())


IMAGE_KEYS = (("gemini", "GEMINI_API_KEY"), ("openai", "OPENAI_API_KEY"), ("replicate", "REPLICATE_API_TOKEN"))
LLM_KEYS = (("anthropic", "ANTHROPIC_API_KEY"), ("openai", "OPENAI_API_KEY"), ("gemini", "GEMINI_API_KEY"))


def auto_image() -> str:
    """Default image provider: the configured one, else the first with an API key, else placeholder."""
    if os.environ.get("COMIC69_IMAGE_PROVIDER"):
        return os.environ["COMIC69_IMAGE_PROVIDER"]
    return next((n for n, k in IMAGE_KEYS if os.environ.get(k)), "placeholder")


def auto_llm() -> str | None:
    if os.environ.get("COMIC69_LLM_PROVIDER"):
        return os.environ["COMIC69_LLM_PROVIDER"]
    found = next((n for n, k in LLM_KEYS if os.environ.get(k)), None)
    if found:
        return found
    if os.environ.get("COMIC69_CUSTOM_BASE_URL") and os.environ.get("COMIC69_CUSTOM_MODEL"):
        return "custom"
    from .agent_cli import AGENTS  # AI tools already installed on this computer

    return next((a.name for a in AGENTS if a.binary()), None)


def image_provider(name: str | None = None) -> ImageProvider:
    _load_builtin()
    name = name or auto_image()
    if name not in _IMAGE:
        raise Comic69Error(f"Unknown image provider '{name}'. Available: {', '.join(sorted(_IMAGE))}")
    return _IMAGE[name]()


def llm_provider(name: str | None = None) -> LLMProvider:
    _load_builtin()
    name = name or auto_llm()
    if not name:
        raise Comic69Error(
            "No AI text provider: set an API key (ANTHROPIC_API_KEY, OPENAI_API_KEY or GEMINI_API_KEY), "
            "install and sign in to Claude Code, Codex, Gemini CLI or OpenCode, or point "
            "COMIC69_CUSTOM_BASE_URL/COMIC69_CUSTOM_MODEL at a server (Ollama, OpenRouter...). Use --provider or set "
            "COMIC69_LLM_PROVIDER. Or skip the provider and let your agent do this step: see the "
            "'--export' / '--import' options."
        )
    if name not in _LLM:
        raise Comic69Error(f"Unknown LLM provider '{name}'. Available: {', '.join(sorted(_LLM))}")
    return _LLM[name]()


def available() -> dict[str, list[str]]:
    _load_builtin()
    return {"image": sorted(_IMAGE), "llm": sorted(_LLM)}
