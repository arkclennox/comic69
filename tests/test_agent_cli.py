"""Subscription AI tools (Claude Code, Codex, Gemini CLI, OpenCode) are driven read-only."""
import json
import os
import stat
import sys
from pathlib import Path

from PIL import Image

from comic69.providers import auto_llm, llm_provider
from comic69.providers.agent_cli import detected

FAKE = r'''#!{py}
import json, os, sys
args = sys.argv[1:]
stdin = "" if sys.stdin.isatty() else sys.stdin.read()
ans = json.dumps({{"args": args, "stdin": stdin, "files": sorted(os.listdir("."))}})
if "--input-format" in args:  # Claude Code, lean mode: one stream-json message in, result line out
    msg = json.loads(stdin)["message"]["content"]
    ans = json.dumps({{"args": args, "stdin": " ".join(c.get("text", "") for c in msg),
                       "images": sum(c["type"] == "image" for c in msg), "files": sorted(os.listdir("."))}})
    print(json.dumps({{"type": "system", "subtype": "init"}}))
    print(json.dumps({{"type": "result", "is_error": False, "result": ans, "usage": {{"input_tokens": 1500, "output_tokens": 40}}}}))
elif args[:1] == ["exec"]:
    open(args[args.index("-o") + 1], "w").write(ans)
    print("noise from the tool")
else:
    print(ans)
'''


def fake_bin(tmp_path, name):
    p = tmp_path / name
    p.write_text(FAKE.format(py=sys.executable))
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return str(p)


def test_each_tool_gets_prompt_and_images(tmp_path, monkeypatch):
    img = tmp_path / "page.png"
    Image.new("RGB", (10, 10)).save(img)
    for name, prefix in (("claude-code", "CLAUDE_CODE"), ("codex", "CODEX"), ("gemini-cli", "GEMINI_CLI"), ("opencode", "OPENCODE")):
        monkeypatch.setenv(f"COMIC69_{prefix}_BIN", fake_bin(tmp_path, name))
        out = json.loads(llm_provider(name).complete("Translate this", system="Be brief", images=[str(img)]))
        if name == "claude-code":  # images go in with the message; no tools, own system prompt
            a = out["args"]
            assert out["images"] == 1 and a[a.index("--tools") + 1] == "" and "--strict-mcp-config" in a
            assert a[a.index("--system-prompt") + 1] == "Be brief" and "Translate this" in out["stdin"]
            continue
        assert "image1.png" in out["files"], name
        if name == "opencode":
            assert "prompt.md" in out["files"] and "-f" in out["args"]
        else:
            assert "Be brief" in out["stdin"] and "Translate this" in out["stdin"], name
        # read-only modes
        if name == "codex":
            assert out["args"][out["args"].index("-s") + 1] == "read-only" and "-i" in out["args"]
        if name == "gemini-cli":
            assert "plan" in out["args"] and "@image1.png" in out["args"]


def test_auto_picks_installed_tool(tmp_path, monkeypatch):
    assert auto_llm() is None
    monkeypatch.setenv("COMIC69_GEMINI_CLI_BIN", fake_bin(tmp_path, "gemini"))
    assert detected()["gemini-cli"] and auto_llm() == "gemini-cli"
    monkeypatch.setenv("COMIC69_CUSTOM_BASE_URL", "http://localhost:11434/v1")
    monkeypatch.setenv("COMIC69_CUSTOM_MODEL", "qwen3")
    assert auto_llm() == "custom"


def test_connect_models_and_test(tmp_path, monkeypatch):
    from comic69.providers import connect

    oc = tmp_path / "opencode"
    oc.write_text("#!/bin/sh\nif [ \"$1\" = models ]; then printf 'opencode/big-pickle\\nanthropic/x\\n'; exit 0; fi\nprintf '\\033[0m\\n> build\\n\\nOK\\n'\n")
    oc.chmod(0o755)
    monkeypatch.setenv("COMIC69_OPENCODE_BIN", str(oc))
    assert connect.models("opencode") == ["opencode/big-pickle", "anthropic/x"]
    assert connect.models("anthropic")  # no key: falls back to suggestions
    r = connect.test("opencode")
    assert r["ok"] and r["answer"] == "OK"
    st = connect.status()
    assert st["opencode"]["installed"] and st["opencode"]["signed_in"] is True and not st["codex"]["installed"]


def test_claude_ignores_personal_settings_and_errors_are_clear():
    from comic69.providers.agent_cli import ClaudeCode, failure_message

    args, _ = ClaudeCode().argv("claude", "hi", [], None)
    assert args[args.index("--setting-sources") + 1] == "project"
    noise = 'Permission allow rule (/Users/x/.claude/settings.json): Bash(grep ...) has a wildcard before the rest\n'
    assert failure_message("claude", 1, noise).startswith("AI_FAILED") and "Permission" not in failure_message("claude", 1, noise)
    assert failure_message("claude", 1, noise + "Not logged in · Please run /login").startswith("AI_LOGIN")
    assert failure_message("claude", 1, "Claude usage limit reached").startswith("AI_LIMIT")


def test_install_errors_name_the_tool(monkeypatch):
    import pytest
    from comic69.providers import connect
    from comic69.util import Comic69Error

    monkeypatch.setattr(connect, "install_opencode_direct", lambda log: (_ for _ in ()).throw(OSError("offline")))
    monkeypatch.setattr(connect.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 1, "stdout": "Failed to fetch version information", "stderr": ""})())
    with pytest.raises(Comic69Error) as e:
        connect.install("opencode", log=lambda m: None)
    assert str(e.value).startswith("INSTALL_FAILED: OpenCode could not be installed. Failed to fetch version information")


def test_auto_skips_a_tool_that_is_signed_out(tmp_path, monkeypatch):
    from comic69.providers import forget_tool_choice

    claude = tmp_path / "claude"
    claude.write_text('#!/bin/sh\nif [ "$1" = auth ]; then echo \'{"loggedIn": false}\'; fi\n')
    claude.chmod(0o755)
    monkeypatch.setenv("COMIC69_CLAUDE_CODE_BIN", str(claude))
    monkeypatch.setenv("COMIC69_GEMINI_CLI_BIN", fake_bin(tmp_path, "gemini"))
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".gemini").mkdir()
    (tmp_path / ".gemini" / "oauth_creds.json").write_text("{}")
    forget_tool_choice()
    assert auto_llm() == "gemini-cli"  # Claude Code is installed but not signed in
