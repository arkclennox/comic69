"""Built-in image providers. Every key comes from environment variables; nothing is stored."""
from __future__ import annotations

import base64
import os
import shlex
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..util import Comic69Error, b64_image, command_timeout, download, env, font_path, http, image_from_bytes
from . import register_image
from .base import ImageProvider, aspect_ratio


class Placeholder(ImageProvider):
    """Offline stand-in: a grey card showing the prompt. Free, instant, good for testing layouts."""

    name = "placeholder"

    def generate(self, prompt, *, width, height, negative="", refs=None, seed=None):
        shade = 200 + (hash(prompt) % 40)
        im = Image.new("RGB", (width, height), (shade, shade, shade + 8 if shade < 247 else shade))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, width - 1, height - 1], outline=(120, 120, 130), width=4)
        d.line([0, 0, width, height], fill=(180, 180, 190), width=2)
        d.line([0, height, width, 0], fill=(180, 180, 190), width=2)
        size = max(14, width // 28)
        font = ImageFont.truetype(font_path("comic-regular"), size)
        words, lines, cur = prompt.split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if d.textlength(t, font=font) > width * 0.85 and cur:
                lines.append(cur)
                cur = w
            else:
                cur = t
        lines.append(cur)
        lines = lines[: max(1, int(height * 0.8 / (size * 1.3)))]
        y = (height - len(lines) * size * 1.3) / 2
        for ln in lines:
            w = d.textlength(ln, font=font)
            d.rectangle([(width - w) / 2 - 4, y, (width + w) / 2 + 4, y + size * 1.2], fill=(250, 250, 250))
            d.text(((width - w) / 2, y), ln, font=font, fill=(60, 60, 70))
            y += size * 1.3
        return im


class OpenAIImages(ImageProvider):
    """OpenAI Images API (or any compatible server via OPENAI_BASE_URL).

    Env: OPENAI_API_KEY, COMIC69_OPENAI_IMAGE_MODEL (default gpt-image-1.5),
    COMIC69_OPENAI_IMAGE_SIZE (default: picked from the panel's shape), COMIC69_OPENAI_IMAGE_QUALITY.
    With reference images it calls /images/edits so characters stay consistent.
    """

    name = "openai"

    def generate(self, prompt, *, width, height, negative="", refs=None, seed=None):
        key = env("OPENAI_API_KEY", required=True)
        base = (env("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        model = env("COMIC69_OPENAI_IMAGE_MODEL", "gpt-image-1.5")
        size = env("COMIC69_OPENAI_IMAGE_SIZE")
        if not size:
            r = width / height
            size = "1024x1536" if r < 0.85 else "1536x1024" if r > 1.18 else "1024x1024"
        full = prompt + (f"\nAvoid: {negative}" if negative else "")
        params = {"model": model, "prompt": full, "size": size, "n": 1}
        if q := env("COMIC69_OPENAI_IMAGE_QUALITY"):
            params["quality"] = q
        headers = {"Authorization": f"Bearer {key}"}
        if refs:
            files = [("image[]", (p.name, p.read_bytes(), b64_image(p)[0])) for p in refs]
            r = http("POST", f"{base}/images/edits", headers=headers, data=params, files=files)
        else:
            r = http("POST", f"{base}/images/generations", headers=headers, json=params)
        item = r.json()["data"][0]
        if item.get("b64_json"):
            return image_from_bytes(base64.b64decode(item["b64_json"]))
        return image_from_bytes(download(item["url"], public_only=False))


class GeminiImages(ImageProvider):
    """Google Gemini image models ("Nano Banana").

    Env: GEMINI_API_KEY, COMIC69_GEMINI_IMAGE_MODEL (default gemini-3.1-flash-image),
    GEMINI_BASE_URL (default https://generativelanguage.googleapis.com/v1beta).
    Reference images are sent inline, which these models use to keep characters consistent.
    """

    name = "gemini"

    def generate(self, prompt, *, width, height, negative="", refs=None, seed=None):
        key = env("GEMINI_API_KEY", required=True)
        base = (env("GEMINI_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        model = env("COMIC69_GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image")
        text = prompt + (f"\nAvoid: {negative}" if negative else "")
        if refs:
            text += "\nUse the attached reference images for the characters' appearance and the art style."
        parts: list[dict] = [{"text": text}]
        for p in refs or []:
            mime, data = b64_image(p)
            parts.append({"inline_data": {"mime_type": mime, "data": data}})
        body = {
            "contents": [{"parts": parts}],
            "generationConfig": {
                "responseModalities": ["IMAGE"],
                "imageConfig": {"aspectRatio": aspect_ratio(width, height)},
            },
        }
        r = http(
            "POST",
            f"{base}/models/{model}:generateContent",
            headers={"x-goog-api-key": key},
            json=body,
        )
        for cand in r.json().get("candidates", []):
            for part in cand.get("content", {}).get("parts", []):
                blob = part.get("inlineData") or part.get("inline_data")
                if blob and not part.get("thought"):
                    return image_from_bytes(base64.b64decode(blob["data"]))
        raise Comic69Error(f"Gemini returned no image: {r.text[:400]}")


class Replicate(ImageProvider):
    """Any Replicate text-to-image model.

    Env: REPLICATE_API_TOKEN, COMIC69_REPLICATE_MODEL (default black-forest-labs/flux-schnell).
    Models differ in their inputs; this sends prompt, aspect_ratio, seed and, when present,
    the first reference image as `image`. Set COMIC69_REPLICATE_REF_FIELD to change that name.
    """

    name = "replicate"

    def generate(self, prompt, *, width, height, negative="", refs=None, seed=None):
        token = env("REPLICATE_API_TOKEN", required=True)
        model = env("COMIC69_REPLICATE_MODEL", "black-forest-labs/flux-schnell")
        inp: dict = {"prompt": prompt, "aspect_ratio": aspect_ratio(width, height)}
        if negative:
            inp["negative_prompt"] = negative
        if seed is not None:
            inp["seed"] = seed
        if refs:
            mime, data = b64_image(refs[0])
            inp[env("COMIC69_REPLICATE_REF_FIELD", "image")] = f"data:{mime};base64,{data}"
        headers = {"Authorization": f"Bearer {token}", "Prefer": "wait"}
        r = http("POST", f"https://api.replicate.com/v1/models/{model}/predictions", headers=headers, json={"input": inp})
        pred = r.json()
        deadline = time.time() + 600
        while pred.get("status") not in ("succeeded", "failed", "canceled"):
            if time.time() > deadline:
                raise Comic69Error("Replicate prediction timed out")
            time.sleep(2)
            pred = http("GET", pred["urls"]["get"], headers=headers).json()
        if pred["status"] != "succeeded":
            raise Comic69Error(f"Replicate prediction {pred['status']}: {pred.get('error')}")
        out = pred["output"]
        url = out[0] if isinstance(out, list) else out
        return image_from_bytes(download(url, public_only=False))


class Automatic1111(ImageProvider):
    """A local Stable Diffusion WebUI / Forge server started with --api.

    Env: COMIC69_A1111_URL (default http://127.0.0.1:7860), COMIC69_A1111_STEPS (default 28).
    """

    name = "a1111"

    def generate(self, prompt, *, width, height, negative="", refs=None, seed=None):
        url = (env("COMIC69_A1111_URL") or "http://127.0.0.1:7860").rstrip("/")
        # SD models like multiples of 64 and ~1 megapixel
        scale = (1024 * 1024 / (width * height)) ** 0.5
        w, h = (max(256, int(v * scale) // 64 * 64) for v in (width, height))
        body = {
            "prompt": prompt,
            "negative_prompt": negative,
            "width": w,
            "height": h,
            "steps": int(env("COMIC69_A1111_STEPS", "28")),
            "seed": seed if seed is not None else -1,
        }
        r = http("POST", f"{url}/sdapi/v1/txt2img", json=body, timeout=900)
        return image_from_bytes(base64.b64decode(r.json()["images"][0]))


class Command(ImageProvider):
    """Run any program you like. Works with ComfyUI scripts, local models, other CLIs.

    Env: COMIC69_IMAGE_CMD, a command template. Placeholders:
      {prompt_file} file holding the prompt   {negative_file}  file holding the negative prompt
      {out}         where to write the image   {width} {height} {seed}
      {refs}        reference image paths, space separated
    The prompt is also in env var COMIC69_PROMPT. Example:
      COMIC69_IMAGE_CMD='python my_comfy.py --prompt-file {prompt_file} --out {out}'
    """

    name = "command"

    def generate(self, prompt, *, width, height, negative="", refs=None, seed=None):
        tmpl = env("COMIC69_IMAGE_CMD", required=True)
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            (t / "prompt.txt").write_text(prompt, encoding="utf-8")
            (t / "negative.txt").write_text(negative, encoding="utf-8")
            out = t / "out.png"
            values = {
                "prompt_file": str(t / "prompt.txt"),
                "negative_file": str(t / "negative.txt"),
                "out": str(out),
                "width": str(width),
                "height": str(height),
                "seed": str(seed if seed is not None else -1),
            }
            args = []
            for tok in shlex.split(tmpl):
                if tok == "{refs}":
                    args += [str(p) for p in refs or []]
                else:
                    args.append(tok.format(**values))
            run_env = {**os.environ, "COMIC69_PROMPT": prompt, "COMIC69_NEGATIVE": negative}
            limit = command_timeout()
            try:
                res = subprocess.run(args, env=run_env, capture_output=True, text=True, timeout=limit, stdin=subprocess.DEVNULL)
            except subprocess.TimeoutExpired:
                raise Comic69Error(f"Image command took longer than {limit:g} seconds (COMIC69_CMD_TIMEOUT)") from None
            except OSError as e:
                raise Comic69Error(f"Image command could not start: {e}") from None
            if res.returncode != 0:
                raise Comic69Error(f"Image command failed ({res.returncode}): {res.stderr[-800:]}")
            if not out.exists():
                raise Comic69Error(f"Image command did not write {out}")
            im = Image.open(out)
            im.load()
            return im


for _cls in (Placeholder, OpenAIImages, GeminiImages, Replicate, Automatic1111, Command):
    register_image(_cls.name, _cls)
