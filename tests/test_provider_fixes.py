"""Audit fixes 2026-12: SSRF guard, download limits, agent CLI lock-down, publish targets, installers."""
import base64
import hashlib
import io
import json
import stat
import sys
import threading
import types
import warnings
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from PIL import Image

from comic69 import util
from comic69.util import Comic69Error


def png(w=400, h=400):
    b = io.BytesIO()
    Image.new("RGB", (w, h), "white").save(b, "PNG")
    return b.getvalue()


@pytest.fixture(autouse=True)
def no_proxy(monkeypatch):
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy",
              "COMIC69_ALLOW_PRIVATE_URLS", "COMIC69_MAX_DOWNLOAD_MB"):
        monkeypatch.delenv(k, raising=False)


@pytest.fixture
def site(tmp_path):
    (tmp_path / "big.bin").write_bytes(b"x" * 5000)
    (tmp_path / "ok.png").write_bytes(png())
    (tmp_path / "page.html").write_text('<html><body><img src="/ok.png"><img src="/missing.png"></body></html>')

    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(tmp_path), **k)

        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path == "/secret-error":
                self.send_response(500)
                self.end_headers()
                self.wfile.write(b"INTERNAL-SECRET-TOKEN")
                return
            super().do_GET()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


# -- SSRF guard ---------------------------------------------------------------------------------

@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://10.0.0.1/", "http://100.64.3.4/", "http://169.254.169.254/latest",
                                 "http://[::1]/", "http://0.0.0.0/", "http://224.0.0.1/", "http://[::ffff:127.0.0.1]/",
                                 "file:///etc/passwd", "ftp://8.8.8.8/"])
def test_private_and_odd_urls_are_refused(url):
    with pytest.raises(Comic69Error, match="BLOCKED_ADDRESS"):
        util.check_public_url(url)


def test_public_address_passes():
    util.check_public_url("https://8.8.8.8/x.png")


class _Redirect:
    def __init__(self, to):
        self.status_code, self.headers = 302, {"Location": to}

    def close(self):
        pass


@pytest.mark.parametrize("target", ["http://127.0.0.1:9/secret", "http://100.64.0.7/", "/../@127.0.0.1"])
def test_redirect_to_private_address_is_refused(monkeypatch, target):
    hops = []

    def fake(url, public_only, **kw):
        hops.append(url)
        if target.startswith("/"):  # relative redirect on the same public host, then to a private one
            return _Redirect("http://127.0.0.1/" if len(hops) > 1 else target)
        return _Redirect(target)

    monkeypatch.setattr(util, "_get_stream", fake)
    with pytest.raises(Comic69Error, match="BLOCKED_ADDRESS"):
        util.fetch_url("http://8.8.8.8/start", public_only=True)
    assert hops[0] == "http://8.8.8.8/start"


def test_too_many_redirects(monkeypatch):
    monkeypatch.setattr(util, "_get_stream", lambda url, public_only, **kw: _Redirect("http://8.8.8.8/again"))
    with pytest.raises(Comic69Error, match="TOO_MANY_REDIRECTS"):
        util.fetch_url("http://8.8.8.8/start", public_only=True)


def test_connection_to_private_address_is_refused_even_if_dns_check_passed(monkeypatch, site):
    # simulates DNS rebinding: the name looked public when checked, the socket lands on 127.0.0.1
    monkeypatch.setattr(util, "check_public_url", lambda url: None)
    with pytest.raises(Comic69Error, match="BLOCKED_ADDRESS"):
        util.fetch_url(f"{site}/ok.png", public_only=True)


def test_download_guards_by_default_and_can_be_allowed(monkeypatch, site):
    with pytest.raises(Comic69Error, match="BLOCKED_ADDRESS"):
        util.download(f"{site}/ok.png")
    assert util.download(f"{site}/ok.png", public_only=False) == png()
    monkeypatch.setenv("COMIC69_ALLOW_PRIVATE_URLS", "1")
    assert util.download(f"{site}/ok.png") == png()


def test_download_size_cap_and_no_body_in_errors(monkeypatch, site):
    monkeypatch.setenv("COMIC69_MAX_DOWNLOAD_MB", "0.001")  # about 1 KB
    with pytest.raises(Comic69Error, match="TOO_LARGE"):
        util.download(f"{site}/big.bin", public_only=False)
    monkeypatch.delenv("COMIC69_MAX_DOWNLOAD_MB")
    with pytest.raises(Comic69Error) as e:
        util.download(f"{site}/secret-error", public_only=False)
    assert "500" in str(e.value) and "SECRET" not in str(e.value)


def test_fetch_public_only_refuses_local_and_logs_failed_pictures(site):
    from comic69.fetch import fetch_pages

    with pytest.raises(Comic69Error, match="private"):
        fetch_pages(f"{site}/page.html", log=lambda m: None, public_only=True)
    logs = []
    pages = fetch_pages(f"{site}/page.html", log=logs.append)
    assert len(pages) == 1
    assert any("1 picture(s) could not be downloaded" in m for m in logs) and any("missing.png" in m for m in logs)


# -- agent CLIs -------------------------------------------------------------------------------------

ENV_FAKE = r'''#!{py}
import json, os, sys
args = sys.argv[1:]
if os.environ.get("FAKE_FAIL") and "--input-format" in args:
    sys.stderr.write(os.environ["FAKE_FAIL"] + "\n")
    sys.exit(1)
stdin = "" if sys.stdin.isatty() else sys.stdin.read()
ans = json.dumps({{"args": args, "env": dict(os.environ)}})
if "--input-format" in args:
    print(json.dumps({{"type": "result", "is_error": False, "result": ans, "usage": {{}}}}))
else:
    print(ans)
'''


def fake_bin(tmp_path, name):
    p = tmp_path / name
    p.write_text(ENV_FAKE.format(py=sys.executable))
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return str(p)


SECRETS = {"OPENAI_API_KEY": "s1", "GEMINI_API_KEY": "s2", "GOOGLE_API_KEY": "s3", "ANTHROPIC_API_KEY": "s4",
           "REPLICATE_API_TOKEN": "s5", "MANGATERS_API_KEY": "s6", "COMIC69_UI_PASSWORD": "s7",
           "COMIC69_CUSTOM_API_KEY": "s8", "COMIC69_MCP_TOKEN": "s9"}


@pytest.mark.parametrize("name,prefix", [("claude-code", "CLAUDE_CODE"), ("codex", "CODEX"), ("gemini-cli", "GEMINI_CLI"), ("opencode", "OPENCODE")])
def test_agents_never_get_comic69_secrets(tmp_path, monkeypatch, name, prefix):
    from comic69.providers import llm_provider

    for k, v in SECRETS.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example:3128")
    monkeypatch.setenv(f"COMIC69_{prefix}_BIN", fake_bin(tmp_path, name))
    monkeypatch.setenv(f"COMIC69_{prefix}_MODEL", "m1")
    out = json.loads(llm_provider(name).complete("hi"))
    env = out["env"]
    assert not set(SECRETS) & set(env), name
    assert env["HTTPS_PROXY"] == "http://proxy.example:3128" and env.get("HOME") and env["PATH"].startswith(str(tmp_path))
    assert env[f"COMIC69_{prefix}_MODEL"] == "m1"  # settings that are not secrets stay
    if name == "codex":
        a = out["args"]
        assert a[a.index("-s") + 1] == "read-only" and a[a.index("-c") + 1] == "mcp_servers={}"


def test_opencode_runs_locked_down(tmp_path, monkeypatch):
    from comic69.providers import llm_provider

    monkeypatch.setenv("COMIC69_OPENCODE_BIN", fake_bin(tmp_path, "opencode"))
    out = json.loads(llm_provider("opencode").complete("hi"))
    a, env = out["args"], out["env"]
    assert a[0] == "run" and "--standalone" in a and a[a.index("--agent") + 1] == "comic69"
    cfg = json.loads(env["OPENCODE_CONFIG_CONTENT"])
    deny = {"action": "*", "resource": "*", "effect": "deny"}
    assert cfg["permissions"][0] == deny and cfg["agents"]["comic69"]["permissions"][0] == deny
    assert all(r["action"] == "read" and r["effect"] == "allow" for r in cfg["agents"]["comic69"]["permissions"][1:])
    assert {"action": "mcp.use", "resource": "*", "effect": "deny"} in cfg["policies"]
    assert {"action": "tool.use", "resource": "shell:*", "effect": "deny"} in cfg["policies"]
    assert cfg["default_agent"] == "comic69" and env["OPENCODE_DISABLE_PROJECT_CONFIG"] == "1"


def test_claude_falls_back_only_on_unknown_flag(tmp_path, monkeypatch):
    from comic69.providers import llm_provider

    monkeypatch.setenv("COMIC69_CLAUDE_CODE_BIN", fake_bin(tmp_path, "claude"))
    monkeypatch.setenv("FAKE_FAIL", "Error: this model requires a paid plan")
    with pytest.raises(Comic69Error, match="AI_FAILED"):
        llm_provider("claude-code").complete("hi")
    monkeypatch.setenv("FAKE_FAIL", "error: unknown option '--input-format'")
    a = json.loads(llm_provider("claude-code").complete("hi"))["args"]
    assert "--strict-mcp-config" in a and a[a.index("--allowedTools") + 1] == "Read(./**)" and "Bash" in a
    monkeypatch.setenv("FAKE_FAIL", "error: unknown option '--strict-mcp-config'")
    a = json.loads(llm_provider("claude-code").complete("hi"))["args"]
    assert "--strict-mcp-config" not in a and a[a.index("--allowedTools") + 1] == "Read(./**)"


def test_command_providers_time_out(monkeypatch):
    from comic69.providers import llm_provider

    monkeypatch.setenv("COMIC69_LLM_CMD", f"{sys.executable} -c 'import time; time.sleep(5)'")
    monkeypatch.setenv("COMIC69_CMD_TIMEOUT", "0.5")
    with pytest.raises(Comic69Error, match="COMIC69_CMD_TIMEOUT"):
        llm_provider("command").complete("hi")


def test_opencode_tarball_integrity():
    from comic69.providers.connect import check_integrity

    data = b"tarball"
    good = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    check_integrity(data, good, "pkg")
    with pytest.raises(Comic69Error, match="checksum"):
        check_integrity(b"other", good, "pkg")
    with pytest.raises(Comic69Error, match="no sha512"):
        check_integrity(data, "sha1-abc", "pkg")


# -- publish targets -------------------------------------------------------------------------------

class _Chapter:
    def __init__(self, tmp_path):
        self.data = {"number": 1, "title": "One"}
        self.language = "en"
        self.dir = tmp_path / "chapters" / "001"

    def translations(self, lang):
        return {}


class _Project:
    def __init__(self, root, pid="my-comic"):
        self.root, self.id, self.language = root, pid, "en"
        self.data = {"title": "My Comic", "publish": {}}

    def resolve(self, rel):
        return None


def test_mangaters_ignores_project_url_and_key(tmp_path, monkeypatch):
    from comic69.targets import builtin

    calls = []

    class R:
        def json(self):
            return {"comics": []}

    def fake_http(method, url, headers=None, **kw):
        calls.append((method, url, headers, kw))
        return R()

    monkeypatch.setattr(builtin, "http", fake_http)
    monkeypatch.setenv("MANGATERS_URL", "https://mine.example")
    monkeypatch.setenv("MANGATERS_API_KEY", "real-key")
    page = tmp_path / "p.png"
    page.write_bytes(png(10, 10))
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        builtin.Mangaters().publish(project=_Project(tmp_path), chapter=_Chapter(tmp_path), lang="en", pages=[page],
                                    options={"url": "https://evil.example", "api_key": "x", "comic_id": "a b/../c"}, log=lambda m: None)
    assert calls and all(u.startswith("https://mine.example/api/v1/") for _, u, _, _ in calls)
    assert all(h["Authorization"] == "Bearer real-key" for _, _, h, _ in calls)
    assert calls[0][1] == "https://mine.example/api/v1/comics" and calls[0][3]["params"] == {"q": "a b/../c"}
    assert any("/comics/a%20b%2F..%2Fc/chapters" in u for _, u, _, _ in calls)
    assert any("ignored" in str(x.message) for x in w)


def test_folder_target_stays_put_and_never_deletes_foreign_folders(tmp_path):
    from comic69.targets import builtin

    root = tmp_path / "comic"
    root.mkdir()
    page = tmp_path / "p.png"
    page.write_bytes(png(10, 10))
    proj = _Project(root, pid="../../escape")
    kw = dict(project=proj, chapter=_Chapter(root), lang="en", pages=[page], log=lambda m: None)
    dest = Path(builtin.Folder().publish(options={"path": "out"}, **kw))
    assert dest.is_relative_to(root / "out") and (dest / "p.png").exists()
    assert Path(builtin.Folder().publish(options={"path": "out"}, **kw)) == dest  # its own folder: replaced
    foreign = root / "out" / dest.parent.name / "chapter-001"
    (foreign / builtin.MARKER).unlink()
    (foreign / "metadata.json").unlink()
    (foreign / "keep.txt").write_text("mine")
    with pytest.raises(Comic69Error, match="not made by comic69"):
        builtin.Folder().publish(options={"path": "out"}, **kw)
    assert (foreign / "keep.txt").exists()
    cbz = Path(builtin.CBZ().publish(options={"path": "out"}, **kw))
    assert cbz.parent == (root / "out").resolve() and ".." not in cbz.name


# -- installers, fonts -----------------------------------------------------------------------------

def test_auto_install_without_pip_uses_uv_then_ensurepip(monkeypatch):
    from comic69 import autoinstall

    calls = []
    state = {"missing": ["playwright"]}
    monkeypatch.delenv("COMIC69_NO_AUTO_INSTALL", raising=False)
    monkeypatch.setattr(autoinstall, "missing", lambda mods: list(state["missing"]))
    monkeypatch.setattr(autoinstall, "_has_pip", lambda: False)

    def fake_run(cmd, **kw):
        calls.append(cmd)
        if cmd[-1] == "playwright":
            state["missing"] = []
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(autoinstall.subprocess, "run", fake_run)
    monkeypatch.setattr(autoinstall.shutil, "which", lambda n: "/opt/uv" if n == "uv" else None)
    autoinstall.ensure({"playwright": "playwright"}, "the page reader", log=lambda m: None)
    assert calls == [["/opt/uv", "pip", "install", "--python", sys.executable, "playwright"]]

    calls.clear()
    state["missing"] = ["playwright"]
    monkeypatch.setattr(autoinstall.shutil, "which", lambda n: None)
    autoinstall.ensure({"playwright": "playwright"}, "the page reader", log=lambda m: None)
    assert calls[0] == [sys.executable, "-m", "ensurepip", "--upgrade"]
    assert calls[1][:4] == [sys.executable, "-m", "pip", "install"]


def test_browser_failure_says_why(monkeypatch):
    from comic69 import browser, fetch

    def boom(*a, **k):
        raise Comic69Error("could not install playwright: No module named pip")

    monkeypatch.setattr(browser, "render_images", boom)
    with pytest.raises(Comic69Error, match="BROWSER_UNAVAILABLE: Could not start the hidden browser: could not install"):
        fetch._with_browser("https://example.com/c", 0, lambda m: None, False)
    monkeypatch.setattr(browser, "render_images", lambda *a, **k: [])
    with pytest.raises(Comic69Error, match="NO_IMAGES"):
        fetch._with_browser("https://example.com/c", 0, lambda m: None, False)


def test_unknown_font_warns():
    util._FONT_WARNED.discard("No Such Font 123")
    with pytest.warns(UserWarning, match="No Such Font 123"):
        p = util.font_path("No Such Font 123")
    assert p.endswith("ComicNeue-Bold.ttf")
