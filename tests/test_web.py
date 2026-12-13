"""The web UI's API: create a comic, edit a chapter, upload art, run jobs."""
import io
import json
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
import requests
from PIL import Image, ImageDraw

from comic69.web.server import Workspace, make_handler

FAKE_LLM = f"{sys.executable} {Path(__file__).parent / 'fake_llm.py'}"


@pytest.fixture
def ui(tmp_path, monkeypatch):
    monkeypatch.setenv("COMIC69_LLM_PROVIDER", "command")
    monkeypatch.setenv("COMIC69_LLM_CMD", FAKE_LLM)
    ws = Workspace(tmp_path / "ws")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), None)
    port = srv.server_address[1]
    srv.RequestHandlerClass = make_handler(ws, port)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}/api/"
    s = requests.Session()
    s.headers["X-Comic69"] = "1"

    def call(method, path, **kw):
        r = s.request(method, base + path, **kw)
        assert r.status_code == 200, r.text
        return r.json()

    def wait(job):
        for _ in range(100):
            j = call("GET", f"jobs/{job}")
            if j["status"] != "running":
                assert j["status"] == "done", j
                return j["result"]
            time.sleep(0.1)
        raise AssertionError("job timeout")

    yield call, wait, ws, s, base
    srv.shutdown()


def png(color="white", size=(400, 600)):
    b = io.BytesIO()
    im = Image.new("RGB", size, color)
    ImageDraw.Draw(im).ellipse((40, 30, 300, 120), outline="black", width=3)  # something on the page
    im.save(b, "PNG")
    return b.getvalue()


def test_full_flow(ui):
    call, wait, ws, s, base = ui
    slug = call("POST", "projects", json={"title": "Pedang Bulan", "language": "id"})["slug"]
    call("POST", f"projects/{slug}/characters/rina", json={"name": "Rina", "description": "syal merah"})
    call("POST", f"projects/{slug}/characters/rina/ref?name=r.png", data=png("red"))
    call("POST", f"projects/{slug}/chapters", json={"number": 1, "title": "Awal", "pages": 1})
    ch = call("GET", f"projects/{slug}/chapters/1")
    data = ch["data"]
    data["pages"][0]["panels"][0]["description"] = "Rina di pasar malam"
    data["pages"][0]["panels"][0]["balloons"] = [{"type": "speech", "text": "Halo!"}]
    ch = call("PUT", f"projects/{slug}/chapters/1", json=data)
    pid = ch["data"]["pages"][0]["panels"][0]["id"]
    call("POST", f"projects/{slug}/chapters/1/panels/{pid}/image?name=a.png", data=png("blue"))
    wait(call("POST", f"projects/{slug}/chapters/1/run", json={"action": "generate", "params": {}})["job"])
    pages = wait(call("POST", f"projects/{slug}/chapters/1/run", json={"action": "render", "params": {}})["job"])
    assert pages and s.get(base + f"projects/{slug}/file", params={"path": pages[0]}).status_code == 200
    wait(call("POST", f"projects/{slug}/chapters/1/run", json={"action": "translate_script", "params": {"to": "en"}})["job"])
    assert call("GET", f"projects/{slug}/chapters/1/i18n/en")["items"]
    where = wait(call("POST", f"projects/{slug}/chapters/1/run", json={"action": "publish", "params": {"target": "folder", "lang": "en"}})["job"])
    assert (Path(where) / "metadata.json").exists()


def test_image_chapter_translation(ui):
    call, wait, ws, s, base = ui
    slug = call("POST", "projects", json={"title": "Raw", "language": "en"})["slug"]
    call("POST", f"projects/{slug}/chapters", json={"number": 1, "kind": "images", "language": "en"})
    call("POST", f"projects/{slug}/chapters/1/page-image?name=001.png", data=png())
    wait(call("POST", f"projects/{slug}/chapters/1/run", json={"action": "translate_images", "params": {"to": "id"}})["job"])
    regions = call("GET", f"projects/{slug}/chapters/1/regions/id")["pages"]
    assert regions[0]["regions"][0]["translation"].startswith("[ID]")
    regions[0]["regions"][0]["translation"] = "Diperbaiki"
    call("PUT", f"projects/{slug}/chapters/1/regions/id", json={"pages": regions})
    wait(call("POST", f"projects/{slug}/chapters/1/run", json={"action": "translate_images", "params": {"to": "id", "typeset_only": True}})["job"])
    assert call("GET", f"projects/{slug}/chapters/1")["rendered"]["id"]


def test_settings_keep_secrets_private(ui):
    call, wait, ws, s, base = ui
    call("PUT", "settings", json={"OPENAI_API_KEY": "sk-test-123", "MANGATERS_URL": "https://x.example", "EVIL": "1"})
    got = call("GET", "settings")
    assert got["OPENAI_API_KEY"] == {"set": True} and "sk-test" not in json.dumps(got)
    assert got["MANGATERS_URL"]["value"] == "https://x.example"
    assert "EVIL" not in ws.env_file.read_text()


def test_guards(ui):
    call, wait, ws, s, base = ui
    assert requests.put(base + "settings", json={}).status_code == 403          # no custom header
    assert s.get(base + "info", headers={"Host": "evil.example"}).status_code == 403
    slug = call("POST", "projects", json={"title": "T"})["slug"]
    r = s.get(base + f"projects/{slug}/file", params={"path": "../../etc/passwd"})
    assert r.status_code == 400


def test_downloads(ui):
    call, wait, ws, s, base = ui
    import zipfile
    slug = call("POST", "projects", json={"title": "Unduh", "language": "id"})["slug"]
    call("POST", f"projects/{slug}/chapters", json={"number": 1, "pages": 1})
    wait(call("POST", f"projects/{slug}/chapters/1/run", json={"action": "generate", "params": {}})["job"])
    for kind, magic in (("zip", b"PK"), ("zip-jpg", b"PK"), ("cbz", b"PK"), ("pdf", b"%PDF")):
        r = s.get(base + f"projects/{slug}/chapters/1/download", params={"as": kind})
        assert r.status_code == 200 and r.content.startswith(magic), kind
        assert "attachment" in r.headers["Content-Disposition"]
    names = zipfile.ZipFile(io.BytesIO(s.get(base + f"projects/{slug}/chapters/1/download", params={"as": "zip-jpg"}).content)).namelist()
    assert names == ["001.jpg"]
    r = s.get(base + f"projects/{slug}/chapters/1/download", params={"as": "zip", "lang": "en"})
    assert r.status_code == 400


def test_zip_upload_to_image_chapter(ui):
    call, wait, ws, s, base = ui
    import zipfile
    slug = call("POST", "projects", json={"title": "Zip", "language": "ko"})["slug"]
    call("POST", f"projects/{slug}/chapters", json={"number": 1, "kind": "images"})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n in ("10.png", "2.png", "1.png", "__MACOSX/._1.png", "notes.txt"):
            z.writestr(n, png())
    ch = call("POST", f"projects/{slug}/chapters/1/page-image?name=c.cbz", data=buf.getvalue())
    assert [p["panels"][0]["id"] for p in ch["data"]["pages"]] == ["p1-1", "p2-1", "p3-1"]


def test_delete_comic_and_chapter(ui):
    call, wait, ws, s, base = ui
    slug = call("POST", "projects", json={"title": "Hapus Saya"})["slug"]
    call("POST", f"projects/{slug}/chapters", json={"title": "Satu"})
    chs = call("GET", f"projects/{slug}")["chapters"]
    call("DELETE", f"projects/{slug}/chapters/{chs[0]['number']}")
    assert call("GET", f"projects/{slug}")["chapters"] == []
    call("DELETE", f"projects/{slug}")
    assert all(p["slug"] != slug for p in call("GET", "projects")["projects"])
    assert any((ws.root / ".trash").iterdir())  # kept, not destroyed
    assert s.delete(base + "projects/../etc").status_code != 200


def test_pages_from_links(ui, tmp_path):
    import threading as th
    from functools import partial
    from http.server import SimpleHTTPRequestHandler

    call, wait, ws, s, base = ui
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "p1.png").write_bytes(png("white", (500, 700)))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(tmp_path / "site")))
    th.Thread(target=srv.serve_forever, daemon=True).start()
    slug = call("POST", "projects", json={"title": "Dari Link"})["slug"]
    call("POST", f"projects/{slug}/chapters", json={"number": 1, "kind": "images", "pages": 0})
    job = call("POST", f"projects/{slug}/chapters/1/pages-from-links", json={"links": f"http://127.0.0.1:{srv.server_port}/p1.png"})["job"]
    assert wait(job) == {"added": 1}
    ch = call("GET", f"projects/{slug}/chapters/1")
    assert len(ch["data"]["pages"]) == 1 and ch["data"]["kind"] == "images"
    srv.shutdown()


def test_translate_from_link_in_one_go(ui, tmp_path):
    import threading as th
    from functools import partial
    from http.server import SimpleHTTPRequestHandler

    call, wait, ws, s, base = ui
    site = tmp_path / "site2"
    (site / "img").mkdir(parents=True)
    for i in (1, 2):
        (site / "img" / f"{i}.png").write_bytes(png("white", (700, 900)))
    (site / "ch.html").write_text('<html><head><title>Kota Malam - Chapter 1 | Situs</title></head>'
                                  '<body><img src="/img/1.png"><img data-src="/img/2.png"></body></html>')
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(site)))
    th.Thread(target=srv.serve_forever, daemon=True).start()
    slug = call("POST", "projects", json={"title": "Link Flow", "language": "en"})["slug"]
    call("POST", f"projects/{slug}/chapters", json={"number": 1, "kind": "images", "pages": 0})
    job = call("POST", f"projects/{slug}/chapters/1/run", json={"action": "translate_link", "params": {
        "links": f"http://127.0.0.1:{srv.server_port}/ch.html", "to": "id", "from": "en", "_public_only": False, "auto_title": True}})["job"]
    assert wait(job) == "id"
    proj = next(p for p in call("GET", "projects")["projects"] if p["slug"] == slug)
    assert proj["title"] == "Kota Malam - Chapter 1"  # named after the page, without the site name
    assert proj["cover"].startswith("chapters/")  # first page stands in for a cover
    log = call("GET", f"jobs/{job}")["log"]
    assert [l[:8] for l in log if l.startswith("STEP")] == ["STEP 1/4", "STEP 2/4", "STEP 3/4", "STEP 4/4"]
    ch = call("GET", f"projects/{slug}/chapters/1")
    assert len(ch["data"]["pages"]) == 2 and len(ch["rendered"]["id"]) == 2
    regions = call("GET", f"projects/{slug}/chapters/1/regions/id")["pages"]
    assert regions[0]["regions"][0]["translation"].startswith("[ID]")
    assert any(l.startswith("AI usage:") for l in log)
    info = call("GET", "info")
    assert "placeholder" in info["ready"]["image"] and "anthropic" not in info["ready"]["llm"]  # no key, not offered
    srv.shutdown()
