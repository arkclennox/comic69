import sys
import types

from comic69 import detector_local, translate


def test_local_detector_falls_back_to_llm_when_packages_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(detector_local, "_missing", lambda: ["numpy", "onnxruntime"])
    monkeypatch.setenv("COMIC69_NO_AUTO_INSTALL", "1")
    monkeypatch.setattr(translate, "detect_llm", lambda img, prov, rtl: [{"box": [0, 0, 5, 5], "kind": "bubble", "text": "hi", "sfx": False}])
    img = tmp_path / "p1.png"
    from PIL import Image
    Image.new("RGB", (10, 10), "white").save(img)
    logs = []
    out = translate.detect([img], tmp_path / "work", "local", None, False, log=logs.append)
    assert len(out) == 1 and "hi" in out[0].read_text()
    assert any("AI vision" in m for m in logs)


def test_auto_install_runs_pip_once(monkeypatch, tmp_path):
    state = {"missing": ["numpy"]}
    monkeypatch.setattr(detector_local, "_missing", lambda: list(state["missing"]))
    monkeypatch.delenv("COMIC69_NO_AUTO_INSTALL", raising=False)
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        state["missing"] = []
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(detector_local.subprocess, "run", fake_run)
    monkeypatch.setenv("COMIC69_CACHE", str(tmp_path))
    (tmp_path / "detector-v4-s_int8.onnx").write_bytes(b"x")
    detector_local.ensure_ready(log=lambda m: None)
    assert calls and calls[0][:4] == [sys.executable, "-m", "pip", "install"]
