import sys
import types

from comic69 import autoinstall, detector_local, translate


def test_local_detector_falls_back_to_llm_when_packages_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(autoinstall, "missing", lambda mods: list(mods))
    monkeypatch.setenv("COMIC69_NO_AUTO_INSTALL", "1")
    monkeypatch.setattr(translate, "_detect_tile", lambda img, y0, y1, prov, prompt: [{"box": [0, 0, 5, 5], "kind": "bubble", "text": "hi", "sfx": False}])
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
    monkeypatch.setenv("COMIC69_CACHE", str(tmp_path))
    (tmp_path / "detector-v4-s_int8.onnx").write_bytes(b"x")
    detector_local.ensure_ready(log=lambda m: None)
    assert calls and calls[0][:4] == [sys.executable, "-m", "pip", "install"]


def test_pages_are_read_in_parallel_and_blank_strips_skipped(tmp_path, monkeypatch):
    import threading
    import time

    from PIL import Image, ImageDraw

    calls, active, peak = [], [0], [0]
    lock = threading.Lock()

    def slow(img, y0, y1, prov, prompt):
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        time.sleep(0.2)
        with lock:
            active[0] -= 1
        calls.append(prompt)
        return [{"box": [0, y0, 10, y0 + 10], "kind": "bubble", "text": "x", "sfx": False, "translation": "y"}]

    monkeypatch.setattr(translate, "_detect_tile", slow)
    imgs = []
    for i in range(6):
        p = tmp_path / f"p{i}.png"
        im = Image.new("RGB", (400, 600), "white")
        ImageDraw.Draw(im).line((0, 0, 300, 300), fill="black", width=4)
        im.save(p)
        imgs.append(p)
    out = translate.detect(imgs, tmp_path / "w", "llm", None, False, log=lambda m: None, to="id")
    assert len(out) == 6 and peak[0] > 1
    assert '"translation"' in calls[0]  # found and translated in one AI call
    assert translate._blank(Image.new("RGB", (800, 1200), "white"))
