import os

import pytest

PROVIDER_KEYS = ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY",
                 "REPLICATE_API_TOKEN", "COMIC69_IMAGE_PROVIDER", "COMIC69_LLM_PROVIDER")


@pytest.fixture(autouse=True)
def clean_env():
    """Tests never see real keys, and never leak env changes into each other."""
    saved = dict(os.environ)
    for k in PROVIDER_KEYS:
        os.environ.pop(k, None)
    for k in list(os.environ):
        if k.startswith("COMIC69_CUSTOM_"):
            os.environ.pop(k)
    for tool in ("CLAUDE_CODE", "CODEX", "GEMINI_CLI", "OPENCODE"):  # ignore tools installed here
        os.environ[f"COMIC69_{tool}_BIN"] = "/nonexistent/comic69-test"
    from comic69.providers import forget_tool_choice

    forget_tool_choice()
    yield
    forget_tool_choice()
    os.environ.clear()
    os.environ.update(saved)
