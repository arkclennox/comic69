import json
import shutil
import sys
from pathlib import Path

import pytest
from PIL import Image

from comic69.cli import main

sys.path.insert(0, str(Path(__file__).parent))
from mock_mangaters import KEY, State, make_server  # noqa: E402

HERE = Path(__file__).parent
EXAMPLE = HERE.parent / "examples" / "starter"
FAKE_LLM = f"{sys.executable} {HERE / 'fake_llm.py'}"


@pytest.fixture
def proj(tmp_path, monkeypatch):
    dest = tmp_path / "starter"
    shutil.copytree(EXAMPLE, dest, ignore=shutil.ignore_patterns("out", "panels", "publish", "i18n", "work"))
    monkeypatch.chdir(dest)
    monkeypatch.setenv("COMIC69_LLM_PROVIDER", "command")
    monkeypatch.setenv("COMIC69_LLM_CMD", FAKE_LLM)
    return dest


def run(*args):
    assert main([str(a) for a in args]) == 0


def test_make_translate_publish(proj):
    run("script", "check", "-c", 1)
    run("panels", "generate", "-c", 1)
    run("render", "-c", 1)
    pages = sorted((proj / "chapters/001/out/en").glob("page-*.png"))
    assert len(pages) == 2 and Image.open(pages[0]).width == 800

    run("translate", "script", "-c", 1, "--to", "id")
    run("render", "-c", 1, "--lang", "id")
    assert len(list((proj / "chapters/001/out/id").glob("*.png"))) == 2

    state = State()
    srv = make_server(state)
    try:
        import os
        os.environ["MANGATERS_URL"] = f"http://127.0.0.1:{srv.server_port}"
        os.environ["MANGATERS_API_KEY"] = KEY
        run("publish", "-c", 1, "--lang", "id")
        assert "lantern-cat-id" in state.comics
        assert state.comics["lantern-cat-id"]["title"] == "Kucing Lentera"
        assert state.chapters[("lantern-cat-id", 1.0)]["published"]
        assert len([k for k in state.pages if k[0] == "lantern-cat-id"]) == 2
        # publishing again without --replace fails cleanly, with --replace works
        assert main(["publish", "-c", "1", "--lang", "id"]) == 1
        run("publish", "-c", 1, "--lang", "id", "--replace")
    finally:
        srv.shutdown()


def test_agent_handoff_for_images_and_translation(proj):
    out = proj / "prompts.json"
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        run("panels", "prompts", "-c", 1)
    items = json.loads(buf.getvalue())
    assert items and all("prompt" in i and "save_to" in i for i in items)
    for i in items:  # the "agent" makes the images itself
        Path(i["save_to"]).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (i["width"], i["height"]), "skyblue").save(i["save_to"])
    run("panels", "sync", "-c", 1)

    run("translate", "script", "-c", 1, "--to", "ja", "--export")
    job_file = proj / "chapters/001/i18n/ja.job.json"
    job = json.loads(job_file.read_text())
    for it in job["items"]:
        it["translation"] = "テスト"
    job_file.write_text(json.dumps(job, ensure_ascii=False))
    run("translate", "script", "-c", 1, "--import", job_file)
    run("render", "-c", 1, "--lang", "ja")


def test_translate_finished_images(proj, tmp_path):
    run("panels", "generate", "-c", 1)
    run("render", "-c", 1)
    src = tmp_path / "raw"
    src.mkdir()
    shutil.copy(proj / "chapters/001/out/en/page-001.png", src / "001.png")
    run("chapter", "from-images", 2, src, "--lang", "en")
    run("translate", "images", "-c", 2, "--to", "id")
    assert (proj / "chapters/002/out/id/p1-1.png").exists()
    regions = json.loads((proj / "chapters/002/work/id/p1-1.json").read_text())["regions"]
    assert regions and regions[0]["translation"].startswith("[ID]")
    run("export", "-c", 2, "--lang", "id", "--as", "folder")
