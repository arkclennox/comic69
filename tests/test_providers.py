"""Providers build the right requests and read the right fields (network is stubbed)."""
import base64
import io
import json

import pytest
from PIL import Image

import comic69.util as util
from comic69.providers import image_provider, llm_provider


def png_b64():
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "red").save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


class Resp:
    def __init__(self, data, status=200, content=b""):
        self._d, self.status_code, self.content = data, status, content
        self.text = json.dumps(data)

    def json(self):
        return self._d


@pytest.fixture
def calls(monkeypatch):
    log = []

    def fake(method, url, headers=None, timeout=None, **kw):
        log.append((method, url, headers, kw))
        if "openai" in url and "images" in url:
            return Resp({"data": [{"b64_json": png_b64()}]})
        if "openai" in url:
            return Resp({"choices": [{"message": {"content": "hi"}}]})
        if "anthropic" in url:
            return Resp({"content": [{"type": "text", "text": "hi"}]})
        if "generativelanguage" in url and "image" in url:
            return Resp({"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "image/png", "data": png_b64()}}]}}]})
        if "generativelanguage" in url:
            return Resp({"candidates": [{"content": {"parts": [{"text": "hi"}]}}]})
        if "replicate.com/v1/models" in url:
            return Resp({"status": "succeeded", "output": ["https://example.invalid/x.png"]})
        if "example.invalid" in url:
            return Resp({}, content=base64.b64decode(png_b64()))
        if "sdapi" in url:
            return Resp({"images": [png_b64()]})
        raise AssertionError(url)

    monkeypatch.setattr(util.requests, "request", fake)
    for k in ("OPENAI_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "REPLICATE_API_TOKEN"):
        monkeypatch.setenv(k, "k")
    return log


@pytest.mark.parametrize("name", ["openai", "gemini", "replicate", "a1111"])
def test_image_providers(calls, name, tmp_path):
    ref = tmp_path / "ref.png"
    Image.new("RGB", (8, 8)).save(ref)
    im = image_provider(name).generate("a cat", width=800, height=1000, refs=[ref])
    assert im.size == (8, 8)


def test_openai_uses_edits_with_refs(calls, tmp_path):
    ref = tmp_path / "ref.png"
    Image.new("RGB", (8, 8)).save(ref)
    image_provider("openai").generate("a cat", width=800, height=1200, refs=[ref])
    method, url, _, kw = calls[-1]
    assert url.endswith("/images/edits") and kw["data"]["size"] == "1024x1536"


@pytest.mark.parametrize("name", ["openai", "anthropic", "gemini"])
def test_llm_providers(calls, name, tmp_path):
    img = tmp_path / "p.png"
    Image.new("RGB", (8, 8)).save(img)
    assert llm_provider(name).complete("hello", system="s", images=[img]) == "hi"
