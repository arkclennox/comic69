"""Regression tests for the 2026-12-13 audit: paths, ids, fonts, rendering and translation fixes."""
import json
import logging
import sys
from pathlib import Path

import pytest
from PIL import Image

from comic69 import lettering
from comic69.cli import main
from comic69.layout import fit_image, render_chapter
from comic69.project import Chapter, check_id, check_lang, init_project, save_yaml
from comic69.translate import _merge, detect, job_files, translate_regions, translate_script, export_script_job, typeset
from comic69.util import Comic69Error

HERE = Path(__file__).parent
FAKE_LLM = f"{sys.executable} {HERE / 'fake_llm.py'}"


@pytest.fixture
def proj(tmp_path, monkeypatch):
    monkeypatch.setenv("COMIC69_LLM_PROVIDER", "command")
    monkeypatch.setenv("COMIC69_LLM_CMD", FAKE_LLM)
    return init_project(tmp_path / "c", "Test Comic")


def _chapter(proj, pages, number=1):
    d = proj.root / "chapters" / f"{number:03d}"
    save_yaml(d / "chapter.yaml", {"number": number, "pages": pages})
    return Chapter(proj, d)


# ---- names and paths ----

def test_check_lang_and_id():
    assert check_lang("zh-TW") == "zh-TW" and check_lang("pt_BR") == "pt_BR"
    for bad in ("/tmp/x", "../en", "e", "english-language-too-long-x", ""):
        with pytest.raises(Comic69Error):
            check_lang(bad)
    assert check_id("p1-1.2") == "p1-1.2"
    for bad in ("../x", "a/b", "a..b", ".hidden", "", "x" * 101):
        with pytest.raises(Comic69Error):
            check_id(bad)


def test_chapter_paths_stay_inside(proj):
    ch = _chapter(proj, [{"panels": [{"id": "p1", "image": "../../../etc/passwd"}]}])
    with pytest.raises(Comic69Error):
        ch.panel_path(ch.pages()[0]["panels"][0])
    with pytest.raises(Comic69Error):
        ch.inside("/etc/passwd")
    assert ch.inside(ch.dir / "panels" / "a.png") == (ch.dir / "panels" / "a.png").resolve()
    assert ch.work_dir("id") == ch.dir / "work" / "id"
    for f in (ch.work_dir, ch.out_dir, ch.i18n_file):
        with pytest.raises(Comic69Error):
            f("/tmp/evil")


def test_project_resolve_and_id(proj):
    assert proj.resolve("characters/a.png") == proj.root / "characters" / "a.png"
    for bad in ("/etc/passwd", "../outside.png"):
        with pytest.raises(Comic69Error):
            proj.resolve(bad)
    proj.data["id"] = "../x"
    with pytest.raises(Comic69Error):
        proj.id
    with pytest.raises(Comic69Error):
        proj.id = "a\r\nb"
    proj.id = "good-id"
    assert proj.id == "good-id"


def test_bad_panel_or_balloon_id_refused(proj):
    ch = _chapter(proj, [{"panels": [{"id": "../../x"}]}])
    with pytest.raises(Comic69Error):
        ch.ensure_ids()
    with pytest.raises(Comic69Error):
        ch.save()
    ch.data["pages"] = [{"panels": [{"id": "p1", "balloons": [{"id": "a/b"}]}]}]
    with pytest.raises(Comic69Error):
        ch.save()


# ---- 13: unique ids ----

def test_ensure_ids_never_duplicates(proj):
    ch = _chapter(proj, [{"panels": [{"description": "new"}, {"id": "p1-1", "balloons": [{"id": "p1-1-b1"}]}]}])
    ch.ensure_ids()
    ids = [pn["id"] for *_, pn in ch.panels()]
    assert len(set(ids)) == 2 and ids[1] == "p1-1"
    ch.pages()[0]["panels"][0]["balloons"] = [{"text": "x"}]
    ch.ensure_ids()
    bids = [b["id"] for b in ch.balloons()]
    assert len(set(bids)) == len(bids)


# ---- 20: empty data ----

def test_empty_values_do_not_crash(proj, tmp_path):
    ch = _chapter(proj, None)
    assert ch.pages() == [] and list(ch.panels()) == []
    ch.data["pages"] = [{"panels": None}, {"layout": [1]}]
    assert list(ch.panels()) == []
    assert render_chapter(ch) == []  # webtoon segments without panels are skipped
    ch.data["format"] = "page"
    assert len(render_chapter(ch)) == 2  # a classic page without panels is just an empty page
    save_yaml(proj.root / "chapters" / "002" / "chapter.yaml", {"number": None, "pages": []})
    save_yaml(proj.root / "chapters" / "003" / "chapter.yaml", {"number": "abc", "pages": []})
    assert proj.chapter(1).dir == ch.dir
    with pytest.raises(Comic69Error):
        proj.chapter(2)


def test_pdf_of_empty_chapter_is_a_clean_error(proj, capsys):
    _chapter(proj, [])
    assert main(["-C", str(proj.root), "export", "-c", "1", "--as", "pdf"]) == 1
    assert "no pages" in capsys.readouterr().err


# ---- 16: tall webtoon strips ----

def test_tall_webp_strip_is_split(proj):
    ch = _chapter(proj, [{"panels": [{"id": f"p{i}", "height": 3000} for i in range(7)]}])
    paths = render_chapter(ch, fmt="webp", letter=False)
    assert [p.name for p in paths] == ["page-001-01.webp", "page-001-02.webp"]
    assert sum(Image.open(p).height for p in paths) == 7 * 3000 + 6 * 60


# ---- 18: --out folder is left alone ----

def test_render_out_keeps_user_files(proj, tmp_path):
    ch = _chapter(proj, [{"panels": [{"id": "p1", "height": 100}]}])
    out = tmp_path / "mine"
    out.mkdir()
    (out / "page-keep.png").write_bytes(b"x")
    render_chapter(ch, out=out, letter=False)
    assert (out / "page-keep.png").exists()
    own = ch.out_dir()
    own.mkdir(parents=True)
    (own / "page-999.png").write_bytes(b"x")
    render_chapter(ch, letter=False)
    assert not (own / "page-999.png").exists()


# ---- 19: transparency ----

def test_transparent_images_get_white_background():
    rgba = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    assert fit_image(rgba, (10, 10)).getpixel((5, 5)) == (255, 255, 255)
    pal = Image.new("P", (10, 10), 0)
    pal.info["transparency"] = 0
    assert fit_image(pal, (10, 10)).getpixel((5, 5)) == (255, 255, 255)


def test_typeset_transparent_page(tmp_path):
    img = tmp_path / "01.png"
    Image.new("RGBA", (200, 200), (0, 0, 0, 0)).save(img)
    work = tmp_path / "work"
    work.mkdir()
    (work / "01.json").write_text(json.dumps({"image": str(img), "regions": []}))
    out = typeset(work, tmp_path / "out", None, "en", log=lambda m: None)
    assert Image.open(out[0]).convert("RGB").getpixel((100, 100)) == (255, 255, 255)


# ---- 14 + 15: fonts ----

def test_relative_font_resolved_from_project(tmp_path, monkeypatch):
    (tmp_path / "fonts").mkdir()
    f = tmp_path / "fonts" / "my.ttf"
    f.write_bytes(b"")
    monkeypatch.chdir(tmp_path.parent)
    assert lettering.resolve_font("fonts/my.ttf", tmp_path) == str(f)
    assert lettering.resolve_font("sfx", tmp_path) == "sfx"
    assert lettering.pick_font("fonts/my.ttf", "こんにちは", "ja", tmp_path) == str(f)  # the user's font wins


def test_cjk_without_font_uses_system_font_or_warns(monkeypatch, caplog):
    lettering._warned.clear()
    assert lettering.pick_font(None, "hello", "en") is None
    found = lettering.pick_font(None, "안녕하세요", "ko")
    if found:
        assert Path(found).is_file()
    monkeypatch.setattr(lettering, "SCRIPTS", [(n, r, ["/nonexistent/font.ttf"]) for n, r, _ in lettering.SCRIPTS])
    with caplog.at_level(logging.WARNING, logger="comic69"):
        assert lettering.pick_font(None, "こんにちは", "ja") is None
    assert "needs a font: set fonts.ja in comic.yaml" in caplog.text


# ---- 17: hand edits survive re-translation ----

def test_retranslate_keeps_hand_edits(proj):
    ch = _chapter(proj, [{"panels": [{"balloons": [{"text": "Hello"}, {"text": "Bye"}]}]}])
    f = translate_script(ch, "id")
    data = json.loads(json.dumps(__import__("yaml").safe_load(f.read_text())))
    first = next(iter(data))
    data[first] = "Edited by hand"
    save_yaml(f, data)
    ch.pages()[0]["panels"][0]["balloons"].append({"text": "New line"})
    ch.save()
    out = __import__("yaml").safe_load(translate_script(ch, "id").read_text())
    assert out[first] == "Edited by hand" and len(out) == 3
    out = __import__("yaml").safe_load(translate_script(ch, "id", force=True).read_text())
    assert out[first] != "Edited by hand"


def test_export_job_does_not_clobber_answers(proj):
    ch = _chapter(proj, [{"panels": [{"balloons": [{"text": "Hello"}]}]}])
    job = export_script_job(ch, "id")
    data = json.loads(job.read_text())
    data["items"][0]["translation"] = "Halo"
    job.write_text(json.dumps(data))
    with pytest.raises(Comic69Error):
        export_script_job(ch, "id")
    export_script_job(ch, "id", force=True)
    assert json.loads(job.read_text())["items"][0]["translation"] == ""


# ---- 21: slice merge keeps the complete box ----

def test_merge_keeps_larger_box():
    cut = {"box": [10, 90, 200, 100], "text": "Some ci"}
    full = {"box": [10, 60, 200, 140], "text": "Some cities only exist after midnight."}
    assert _merge([[cut], [full]]) == [full]
    assert _merge([[full], [cut]]) == [full]


# ---- 22: same stem, only this run's job files ----

def test_same_stem_pages_get_their_own_jobs(proj, tmp_path):
    src = tmp_path / "pages"
    src.mkdir()
    imgs = [src / "01.jpg", src / "01.png", src / "02.png"]
    for p in imgs:
        Image.new("RGB", (400, 400), (255, 255, 255)).save(p)
    work = tmp_path / "work"
    assert [f.name for f in job_files(imgs, work)] == ["01-jpg.json", "01-png.json", "02.json"]
    work.mkdir()
    (work / "stale.json").write_text(json.dumps({"image": str(src / "gone.png"), "regions": [{"box": [0, 0, 5, 5], "text": "old"}]}))
    files = detect(imgs, work, "agent", None, False, log=lambda m: None)
    for f in files:
        f.write_text(json.dumps({"image": json.loads(f.read_text())["image"], "regions": [{"box": [10, 10, 200, 80], "text": "Hi"}]}))
    assert translate_regions(work, "en", "id", None, files=files) == 3
    out = typeset(work, tmp_path / "out", None, "id", log=lambda m: None, files=files)
    assert sorted(p.name for p in out) == ["01-jpg.png", "01-png.png", "02.png"]
    assert "translation" not in json.loads((work / "stale.json").read_text())["regions"][0]


# ---- low ----

def test_custom_target_does_not_hide_builtins(monkeypatch):
    from comic69 import targets

    monkeypatch.setattr(targets, "_TARGETS", {})
    monkeypatch.setattr(targets, "_loaded", False)
    monkeypatch.delitem(sys.modules, "comic69.targets.builtin", raising=False)  # fresh import registers again
    monkeypatch.delattr(targets, "builtin", raising=False)

    class Mine:
        name = "mine"

        def publish(self, **kw):
            return "ok"

    targets.register_target("mine", Mine)
    assert targets.get_target("mine").name == "mine"
    targets.get_target("folder")


def test_unknown_character_message_names_real_command(proj, capsys):
    _chapter(proj, [{"panels": [{"description": "x", "characters": ["rina"]}]}])
    with pytest.raises(SystemExit):
        main(["-C", str(proj.root), "script", "check", "-c", "1"])
    assert "comic69 character rina --name" in capsys.readouterr().out
