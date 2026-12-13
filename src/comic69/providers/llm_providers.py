"""Built-in LLM providers (text + vision). Model names are defaults only; override them by env."""
from __future__ import annotations

import os
import shlex
import subprocess

from ..util import Comic69Error, b64_image, command_timeout, env, http
from . import register_llm
from .base import LLMProvider, record_usage


class OpenAIChat(LLMProvider):
    """OpenAI Chat Completions, or any compatible server (OpenRouter, Ollama, LM Studio, vLLM, Groq...).

    Env: OPENAI_API_KEY, OPENAI_BASE_URL (default https://api.openai.com/v1),
    COMIC69_OPENAI_MODEL (default gpt-5-mini).
    """

    name = "openai"

    def complete(self, prompt, *, system="", images=None):
        base = (env("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        key = env("OPENAI_API_KEY", required="api.openai.com" in base) or "none"
        model = env("COMIC69_OPENAI_MODEL", "gpt-5-mini")
        content: list[dict] = [{"type": "text", "text": prompt}]
        for p in images or []:
            mime, data = b64_image(p)
            content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}})
        messages = ([{"role": "system", "content": system}] if system else []) + [
            {"role": "user", "content": content}
        ]
        r = http(
            "POST",
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "messages": messages},
        )
        return _openai_answer(r.json())


def _openai_answer(j: dict) -> str:
    u = j.get("usage") or {}
    record_usage(u.get("prompt_tokens"), u.get("completion_tokens"))
    return j["choices"][0]["message"]["content"] or ""


class Custom(OpenAIChat):
    """Any OpenAI-compatible server: Ollama, LM Studio, OpenRouter, Groq, vLLM, DeepSeek...

    Env: COMIC69_CUSTOM_BASE_URL (e.g. http://localhost:11434/v1), COMIC69_CUSTOM_MODEL,
    COMIC69_CUSTOM_API_KEY (if the server needs one).
    """

    name = "custom"

    def complete(self, prompt, *, system="", images=None):
        base = env("COMIC69_CUSTOM_BASE_URL", required=True).rstrip("/")
        model = env("COMIC69_CUSTOM_MODEL", required=True)
        key = env("COMIC69_CUSTOM_API_KEY") or "none"
        content: list[dict] = [{"type": "text", "text": prompt}]
        for p in images or []:
            mime, data = b64_image(p)
            content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}})
        messages = ([{"role": "system", "content": system}] if system else []) + [
            {"role": "user", "content": content}
        ]
        r = http("POST", f"{base}/chat/completions", headers={"Authorization": f"Bearer {key}"},
                 json={"model": model, "messages": messages})
        return _openai_answer(r.json())


class Anthropic(LLMProvider):
    """Anthropic Messages API. Env: ANTHROPIC_API_KEY, COMIC69_ANTHROPIC_MODEL (default claude-sonnet-5-5)."""

    name = "anthropic"

    def complete(self, prompt, *, system="", images=None):
        key = env("ANTHROPIC_API_KEY", required=True)
        base = (env("ANTHROPIC_BASE_URL") or "https://api.anthropic.com").rstrip("/")
        model = env("COMIC69_ANTHROPIC_MODEL", "claude-sonnet-5-5")
        content: list[dict] = []
        for p in images or []:
            mime, data = b64_image(p)
            content.append({"type": "image", "source": {"type": "base64", "media_type": mime, "data": data}})
        content.append({"type": "text", "text": prompt})
        body = {"model": model, "max_tokens": 8000, "messages": [{"role": "user", "content": content}]}
        if system:
            body["system"] = system
        r = http(
            "POST",
            f"{base}/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
            json=body,
        )
        j = r.json()
        u = j.get("usage") or {}
        record_usage((u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0), u.get("output_tokens"))
        return "".join(b.get("text", "") for b in j.get("content", []) if b.get("type") == "text")


class Gemini(LLMProvider):
    """Google Gemini. Env: GEMINI_API_KEY, COMIC69_GEMINI_MODEL (default gemini-2.5-flash)."""

    name = "gemini"

    def complete(self, prompt, *, system="", images=None):
        key = env("GEMINI_API_KEY", required=True)
        base = (env("GEMINI_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        model = env("COMIC69_GEMINI_MODEL", "gemini-2.5-flash")
        parts: list[dict] = [{"text": prompt}]
        for p in images or []:
            mime, data = b64_image(p)
            parts.append({"inline_data": {"mime_type": mime, "data": data}})
        body: dict = {"contents": [{"parts": parts}]}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        r = http("POST", f"{base}/models/{model}:generateContent", headers={"x-goog-api-key": key}, json=body)
        out, j = [], r.json()
        u = j.get("usageMetadata") or {}
        record_usage(u.get("promptTokenCount"), u.get("candidatesTokenCount"))
        for cand in j.get("candidates", []):
            for part in cand.get("content", {}).get("parts", []):
                if "text" in part and not part.get("thought"):
                    out.append(part["text"])
        return "".join(out)


class Command(LLMProvider):
    """Pipe the prompt into any CLI and read its answer from stdout.

    Env: COMIC69_LLM_CMD. The prompt (system + user) goes to stdin. {images} expands to the
    image paths. Examples:
      COMIC69_LLM_CMD='ollama run llama3.2'
      COMIC69_LLM_CMD='claude -p'          COMIC69_LLM_CMD='gemini -p ""'
    """

    name = "command"

    def complete(self, prompt, *, system="", images=None):
        tmpl = env("COMIC69_LLM_CMD", required=True)
        args = []
        for tok in shlex.split(tmpl):
            if tok == "{images}":
                args += [str(p) for p in images or []]
            else:
                args.append(tok)
        text = (system + "\n\n" if system else "") + prompt
        if images and "{images}" not in tmpl:
            text += "\n\nImages: " + " ".join(str(p) for p in images)
        limit = command_timeout()
        try:
            res = subprocess.run(args, input=text, capture_output=True, text=True, env=os.environ, timeout=limit)
        except subprocess.TimeoutExpired:
            raise Comic69Error(f"LLM command took longer than {limit:g} seconds (COMIC69_CMD_TIMEOUT)") from None
        except OSError as e:
            raise Comic69Error(f"LLM command could not start: {e}") from None
        if res.returncode != 0:
            raise Comic69Error(f"LLM command failed ({res.returncode}): {res.stderr[-800:]}")
        return res.stdout


for _cls in (OpenAIChat, Custom, Anthropic, Gemini, Command):
    register_llm(_cls.name, _cls)
