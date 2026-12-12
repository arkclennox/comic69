"""Optional local text/balloon detector: RT-DETR-v2 "comic-text-and-bubble-detector".

Model by ogkalu (Apache-2.0), the detector used by comic-translate
(https://github.com/ogkalu2/comic-translate). Install with:  pip install "comic69[local]"

The model file (~45 MB) downloads once to ~/.cache/comic69/ (or $COMIC69_CACHE) from Hugging Face.
Classes: 0 bubble, 1 text inside a bubble, 2 free text.
"""
from __future__ import annotations

import hashlib
import importlib
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image

from .util import Comic69Error, http

MODEL_URL = "https://huggingface.co/ogkalu/comic-text-and-bubble-detector/resolve/main/detector-v4-s_int8.onnx"
MODEL_SHA256 = "5fe9e4f576e49d4e7e8b0e029d6d3cdc252abd4694113e1cae120e62c931ea79"
_session = None


def _model_path() -> Path:
    cache = Path(os.environ.get("COMIC69_CACHE") or Path.home() / ".cache" / "comic69")
    p = cache / "detector-v4-s_int8.onnx"
    if p.exists():
        return p
    cache.mkdir(parents=True, exist_ok=True)
    data = http("GET", MODEL_URL, timeout=600).content
    if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
        raise Comic69Error("Downloaded detector model failed its checksum; not using it.")
    p.write_bytes(data)
    return p


DEPS = ["numpy", "onnxruntime"]


def _missing() -> list[str]:
    importlib.invalidate_caches()
    out = []
    for mod in DEPS:
        try:
            importlib.import_module(mod)
        except ImportError:
            out.append(mod)
    return out


def ensure_ready(log=print) -> None:
    """Make the local detector usable: install its packages and fetch the model once, if needed.

    Raises Comic69Error with a plain message when that is not possible (offline, pip refused...).
    Set COMIC69_NO_AUTO_INSTALL=1 to never run pip.
    """
    missing = _missing()
    if missing:
        if os.environ.get("COMIC69_NO_AUTO_INSTALL"):
            raise Comic69Error(f"local detector needs {', '.join(missing)} (pip install \"comic69[local]\")")
        log(f"Installing the local detector's packages, one time only ({', '.join(missing)})...")
        try:
            r = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *missing],
                               capture_output=True, text=True, timeout=900)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Comic69Error(f"could not install {', '.join(missing)}: {e}")
        if r.returncode != 0 or _missing():
            tail = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or [""]
            raise Comic69Error(f"could not install {', '.join(missing)}: {tail[0]}")
        log("Packages installed.")
    if not _cached_model().exists():
        log("Downloading the detector model (about 45 MB, one time only)...")
        try:
            _model_path()
        except Comic69Error:
            raise
        except Exception as e:  # network errors
            raise Comic69Error(f"could not download the detector model: {e}")


def _cached_model() -> Path:
    return Path(os.environ.get("COMIC69_CACHE") or Path.home() / ".cache" / "comic69") / "detector-v4-s_int8.onnx"


def _get_session():
    global _session
    if _session is None:
        try:
            import onnxruntime as ort
        except ImportError:
            raise Comic69Error('The local detector needs extra packages: pip install "comic69[local]"')
        _session = ort.InferenceSession(str(_model_path()), providers=["CPUExecutionProvider"])
    return _session


def _run(im: Image.Image, threshold: float):
    import numpy as np

    arr = np.asarray(im.convert("RGB").resize((640, 640)), dtype=np.float32) / 255.0
    arr = np.transpose(arr, (2, 0, 1))[np.newaxis, ...]
    w, h = im.size
    labels, boxes, scores = _get_session().run(
        None, {"images": arr, "orig_target_sizes": np.array([[w, h]], dtype=np.int64)}
    )[:3]
    labels, boxes, scores = labels.reshape(-1), boxes.reshape(-1, 4), scores.reshape(-1)
    out = []
    for lab, box, sc in zip(labels, boxes, scores):
        if float(sc) >= threshold and int(lab) in (1, 2):
            out.append(([int(v) for v in box], "bubble" if int(lab) == 1 else "free"))
    return out


def detect_boxes(image: Path, threshold: float = 0.3) -> list[tuple[tuple[int, int, int, int], str]]:
    im = Image.open(image).convert("RGB")
    W, H = im.size
    # tall webtoon strips: run on overlapping slices about 3x as tall as wide
    tile = W * 3
    found: list[tuple[list[int], str]] = []
    y = 0
    while True:
        y1 = min(H, y + tile)
        for box, kind in _run(im.crop((0, y, W, y1)), threshold):
            b = [box[0], box[1] + y, box[2], box[3] + y]
            if not any(_overlap(b, o[0]) > 0.6 for o in found):
                found.append((b, kind))
        if y1 >= H:
            break
        y += int(tile * 0.8)
    found.sort(key=lambda t: (t[0][1] // 40, t[0][0]))
    return [(tuple(max(0, v) for v in b), k) for b, k in found]


def _overlap(a, b) -> float:
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    if not ix * iy:
        return 0.0
    return ix * iy / min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
