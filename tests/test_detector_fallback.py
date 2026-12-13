import sys
import types

from comic69 import autoinstall, detector_local, translate


def test_local_detector_falls_back_to_llm_when_packages_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(autoinstall, "missing", lambda mods: list(mods))
    monkeypatch.setenv("COMIC69_NO_AUTO_INSTALL", "1")
    monkeypatch.setattr(translate, "_detect_batch", lambda parts, *a: [[{"box": [0, 0, 5, 5], "kind": "bubble", "text": "hi", "sfx": False}] for _ in parts])
    img = tmp_path / "p1.png"
    from PIL import Image
    Image.new("RGB", (10, 10), "white").save(img)
    logs = []
    out = translate.detect([img], tmp_path / "work", "local", None, False, log=logs.append)
    assert len(out) == 1 and "hi" in out[0].read_text()
    assert any("AI vision" in m for m in logs)


def test_auto_install_runs_pip_once(monkeypatch, tmp_path):
    state = {"missing": ["numpy"]}
    monkeypatch.setattr(autoinstall, "missing", lambda mods: list(state["missing"]))
    monkeypatch.delenv("COMIC69_NO_AUTO_INSTALL", raising=False)
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        state["missing"] = []
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(autoinstall.subprocess, "run", fake_run)
    monkeypatch.setattr(autoinstall, "_has_pip", lambda: True)  # this test's own venv may have no pip (uv)
    monkeypatch.setenv("COMIC69_CACHE", str(tmp_path))
    (tmp_path / "detector-v4-s_int8.onnx").write_bytes(b"x")
    detector_local.ensure_ready(log=lambda m: None)
    assert calls and calls[0][:4] == [sys.executable, "-m", "pip", "install"]


def test_slices_are_batched_into_few_parallel_calls(tmp_path, monkeypatch):
    import threading
    import time

    from PIL import Image, ImageDraw

    from comic69.providers import base

    calls, active, peak = [], [0], [0]
    lock = threading.Lock()

    class Fake:
        def complete(self, prompt, images=None, system=""):
            with lock:
                active[0] += 1
                peak[0] = max(peak[0], active[0])
            time.sleep(0.2)
            with lock:
                active[0] -= 1
            calls.append((prompt, len(images)))
            base.record_usage(1000, 50)
            return "{" + ", ".join(f'"{i}": [{{"box": [0,0,10,10], "text": "x", "translation": "y"}}]' for i in range(1, len(images) + 1)) + "}"

    monkeypatch.setattr(translate, "llm_provider", lambda p: Fake())
    imgs = []
    for i in range(6):
        p = tmp_path / f"p{i}.png"
        im = Image.new("RGB", (400, 2400), "white")
        for y in range(0, 2400, 300):
            ImageDraw.Draw(im).ellipse((20, y, 300, y + 120), outline="black", width=4)
        im.save(p)
        imgs.append(p)
    logs = []
    out = translate.detect(imgs, tmp_path / "w", "llm", None, False, log=logs.append, to="id")
    slices = sum(len(translate._tiles(400, 2400)) for _ in imgs)
    assert len(out) == 6 and len(calls) == -(-slices // translate.batch_size()) and peak[0] > 1
    assert '"translation"' in calls[0][0] and calls[0][1] == translate.batch_size()  # found and translated in one call
    assert any("tokens in" in m for m in logs)
    data = __import__("json").loads(out[0].read_text())
    assert data["regions"] and data["regions"][0]["translation"] == "y"
    assert translate._blank(Image.new("RGB", (800, 1200), "white"))
