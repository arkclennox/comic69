"""comic69 as an MCP server: the protocol over stdio, the agent-driven translation, and connecting agents."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from comic69.mcp_server import Server, handle, page_parts


def _balloon_page(path: Path, h: int = 1200):
    im = Image.new("RGB", (800, h), "white")
    d = ImageDraw.Draw(im)
    d.ellipse((200, 200, 600, 500), outline="black", width=4)
    d.text((330, 340), "HELLO", fill="black")
    im.save(path)


def _call(server, name, **args):
    res = handle(server, {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]
    return res


def _json(res):
    assert not res.get("isError"), res
    return json.loads(res["content"][0]["text"])


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("COMIC69_NO_DETECTOR", "1")
    return Server(str(tmp_path / "ws"))


def test_stdio_protocol(tmp_path):
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "create_comic", "arguments": {"title": "Tes"}}},
        {"jsonrpc": "2.0", "id": 4, "method": "nope"},
    ]
    p = subprocess.Popen([sys.executable, "-m", "comic69", "mcp", "--dir", str(tmp_path / "ws")], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out = {}
    for m in msgs:
        p.stdin.write(json.dumps(m) + "\n")
        p.stdin.flush()
    deadline = time.time() + 30
    while len(out) < 4 and time.time() < deadline:
        line = p.stdout.readline()
        if line:
            d = json.loads(line)
            out[d["id"]] = d
    p.stdin.close()
    p.wait(timeout=10)
    assert out[1]["result"]["protocolVersion"] == "2025-06-18"
    assert out[1]["result"]["serverInfo"]["name"] == "comic69"
    names = {t["name"] for t in out[2]["result"]["tools"]}
    assert {"read_page", "letter_page", "add_pages", "publish"} <= names
    assert json.loads(out[3]["result"]["content"][0]["text"])["comic"] == "tes"
    assert out[4]["error"]["code"] == -32601


def test_no_tool_calls_an_ai():
    from comic69.mcp_server import TOOL_NAMES

    assert not TOOL_NAMES & {"write_script", "translate_link", "translate_chapter", "generate_panels"}


def test_agent_translates_finished_pages(server, tmp_path):
    pages = tmp_path / "pages"
    pages.mkdir()
    for i in (1, 2):
        _balloon_page(pages / f"{i:03d}.png")
    _balloon_page(tmp_path / "tall.png", h=4000)
    c = _json(_call(server, "create_comic", title="Tes Agent", language="en"))["comic"]
    added = _json(_call(server, "add_pages", comic=c, chapter=1, files=[str(pages), str(tmp_path / "tall.png")]))
    assert added["pages"] == 3
    ch = _json(_call(server, "get_chapter", comic=c, chapter=1))
    assert [p["parts"] for p in ch["pages"]] == [1, 1, 3]

    seen = _call(server, "read_page", comic=c, chapter=1, page=1)
    assert seen["content"][1]["type"] == "image"
    assert "800x1200" in seen["content"][0]["text"]

    res = _call(server, "letter_page", comic=c, chapter=1, page=1, lang="id",
                regions=[{"box": [220, 260, 580, 440], "translation": "HALO SEMUA"}])
    assert not res.get("isError"), res
    out = Path(server.ws.root) / c / "chapters" / "001" / "out" / "id"
    assert sorted(f.name for f in out.iterdir()) == ["p1-1.png", "p2-1.png", "p3-1.png"]  # every page in the edition
    lettered = Image.open(out / "p1-1.png").convert("L")
    assert lettered.getpixel((400, 201)) < 100  # the balloon outline is kept
    assert lettered.getpixel((200, 350)) < 100

    # parts of a tall page: coordinates are per part
    _call(server, "letter_page", comic=c, chapter=1, page=3, part=2, lang="id", regions=[{"box": [150, 300, 650, 520], "translation": "dua"}])
    work = json.loads((Path(server.ws.root) / c / "chapters" / "001" / "work" / "id" / "p3-1.json").read_text())
    _, parts = page_parts(800, 4000)
    assert work["regions"][0]["box"][1] == 300 + parts[1][0]
    # sending a part again replaces its regions
    _call(server, "letter_page", comic=c, chapter=1, page=3, part=2, lang="id", regions=[{"box": [150, 300, 650, 520], "translation": "baru"}])
    work = json.loads((Path(server.ws.root) / c / "chapters" / "001" / "work" / "id" / "p3-1.json").read_text())
    assert [r["translation"] for r in work["regions"]] == ["baru"]

    assert _call(server, "letter_page", comic=c, chapter=1, page=3, part=9, lang="id", regions=[])["isError"]
    assert _call(server, "letter_page", comic=c, chapter=1, page=1, lang="en", regions=[])["isError"]  # original language
    f = Path(_json(_call(server, "export", comic=c, chapter=1, lang="id", **{"as": "cbz"}))["file"])
    assert f.exists()


def test_numbered_boxes_from_detector(server, tmp_path, monkeypatch):
    pages = tmp_path / "pages"
    pages.mkdir()
    _balloon_page(pages / "001.png")
    c = _json(_call(server, "create_comic", title="Kotak"))["comic"]
    _call(server, "add_pages", comic=c, chapter=1, files=[str(pages)])
    monkeypatch.setattr(Server, "detected", lambda self, ch, img: [([300, 320, 500, 380], "bubble")])
    assert "1 numbered box" in _call(server, "read_page", comic=c, chapter=1, page=1)["content"][0]["text"]
    assert not _call(server, "letter_page", comic=c, chapter=1, page=1, lang="id", regions=[{"box": 1, "translation": "Halo"}]).get("isError")
    assert _call(server, "letter_page", comic=c, chapter=1, page=1, lang="id", regions=[{"box": 5, "translation": "x"}])["isError"]


def test_agent_writes_and_translates_a_script(server, tmp_path):
    _balloon_page(tmp_path / "art.png")
    c = _json(_call(server, "create_comic", title="Ide", language="id", format="page"))["comic"]
    sc = _json(_call(server, "set_script", comic=c, chapter=1, script={"title": "Awal", "pages": [{"layout": [1], "panels": [
        {"description": "kucing", "balloons": [{"type": "speech", "text": "Meong!"}]}]}]}))
    assert sc["panels"] == ["p1-1"] and list(sc["balloons"]) == ["p1-1-b1"]
    _json(_call(server, "set_panel_image", comic=c, chapter=1, panel="p1-1", source=str(tmp_path / "art.png")))
    assert _json(_call(server, "set_translation", comic=c, chapter=1, lang="en", texts={"p1-1-b1": "Meow!"}))["missing"] == []
    assert _call(server, "set_translation", comic=c, chapter=1, lang="en", texts={"zzz": "x"})["isError"]
    job = _json(_call(server, "render", comic=c, chapter=1, lang="en"))["job"]
    st = _json(_call(server, "job_status", job=job, wait=30))
    assert st["status"] == "done", st
    assert _call(server, "read_page", comic=c, chapter=1, page=1, lang="en")["content"][1]["type"] == "image"
    job = _json(_call(server, "publish", comic=c, chapter=1, lang="en", dry_run=True))["job"]
    assert "dry run" in str(_json(_call(server, "job_status", job=job, wait=30))["result"])


def test_mangaters_not_set_up(server, monkeypatch):
    monkeypatch.delenv("MANGATERS_URL", raising=False)
    monkeypatch.delenv("MANGATERS_API_KEY", raising=False)
    res = _call(server, "mangaters_comics")
    assert res["isError"] and "Pengaturan" in res["content"][0]["text"]


def test_no_agent_config_writer():
    """Agents add the MCP server from their own side; comic69 never edits their settings."""
    from comic69.cli import build_parser

    root = Path(__file__).resolve().parents[1] / "src" / "comic69"
    assert not (root / "agents_connect.py").exists()
    assert "#/agents" not in (root / "web" / "static" / "index.html").read_text()
    with pytest.raises(SystemExit):
        build_parser().parse_args(["agents"])


def test_packaged_script_format_matches_docs():
    root = Path(__file__).resolve().parents[1]
    assert (root / "docs" / "script-format.md").read_text() == (root / "src" / "comic69" / "assets" / "script-format.md").read_text()


class _FakeStore:
    """The four-call object store the Cloudflare Worker answers from R2."""

    def __init__(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from urllib.parse import unquote
        import threading

        objs = self.objs = {}

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body=b""):
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/list":
                    return self._send(200, json.dumps([{"key": k, "size": len(v)} for k, v in objs.items()]).encode())
                k = unquote(self.path[3:])
                return self._send(200, objs[k]) if k in objs else self._send(404)

            def do_PUT(self):
                objs[unquote(self.path[3:])] = self.rfile.read(int(self.headers["Content-Length"]))
                self._send(200)

            def do_DELETE(self):
                objs.pop(unquote(self.path[3:]), None)
                self._send(200)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"


def test_cloud_storage_survives_a_restart(tmp_path, monkeypatch):
    """In a container the disk is wiped on sleep: comics live in the store and come back on demand."""
    import base64
    import io

    from comic69.cloudstore import CloudStore

    monkeypatch.setenv("COMIC69_NO_DETECTOR", "1")
    monkeypatch.setenv("COMIC69_MCP_TOKEN", "t" * 20)
    store = _FakeStore()
    s1 = Server(str(tmp_path / "a"), remote=True)
    s1.store = CloudStore(s1.ws.root, store.url)
    s1.store.start()
    slug = _json(_call(s1, "create_comic", title="Awan"))["comic"]
    _balloon_page(tmp_path / "p.png")
    buf = io.BytesIO((tmp_path / "p.png").read_bytes())
    up = [{"name": "001.png", "data": base64.b64encode(buf.getvalue()).decode()}]
    assert _json(_call(s1, "add_pages", comic=slug, chapter=1, uploads=up))["pages"] == 1
    s1.here.public = "https://site.example/api/comic69"
    out = _json(_call(s1, "export", comic=slug, chapter=1, **{"as": "zip"}))
    assert out["download"].startswith("https://site.example/api/comic69/file/" + slug + "/") and "?exp=" in out["download"] and "&sig=" in out["download"]
    s1.store.flush()
    assert any(k.endswith(".png") for k in store.objs) and f"{slug}/comic.yaml" in store.objs

    # a fresh container: empty disk, same store
    s2 = Server(str(tmp_path / "b"), remote=True)
    s2.store = CloudStore(s2.ws.root, store.url)
    s2.store.start()
    assert [c["slug"] for c in _json(_call(s2, "list_comics"))["comics"]] == [slug]
    assert not list((tmp_path / "b").rglob("*.png"))  # images wait until the comic is used
    res = _call(s2, "read_page", comic=slug, chapter=1, page=1)
    assert not res.get("isError") and any(c["type"] == "image" for c in res["content"])
    assert list((tmp_path / "b").rglob("*.png"))
    assert _call(s2, "add_pages", comic=slug, chapter=1, files=["/x"])["isError"]
