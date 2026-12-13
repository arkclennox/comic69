import io

from PIL import Image

from comic69 import browser, fetch


class _Resp:
    def __init__(self, text, url):
        self.text, self.url, self.content = text, url, text.encode()
        self.headers = {"Content-Type": "text/html"}


def _jpg():
    b = io.BytesIO()
    Image.new("RGB", (400, 600), "white").save(b, "JPEG")
    return b.getvalue()


def test_js_page_falls_back_to_browser(monkeypatch):
    monkeypatch.setattr(fetch, "_get", lambda url, ref, pub: _Resp("<html><div id=app></div></html>", url))
    monkeypatch.setattr(browser, "render_images", lambda url, log, *a, **k: [("https://x/p1.jpg", _jpg()), ("https://x/p2.jpg", _jpg())])
    pages = fetch.fetch_pages("https://example.com/chapter/1#mode=strip", log=lambda m: None)
    assert [n for n, _ in pages] == ["001-p1.jpg", "002-p2.jpg"]


def test_server_mode_never_opens_a_browser(monkeypatch):
    monkeypatch.setattr(fetch, "_get", lambda url, ref, pub: _Resp("<html></html>", url))
    monkeypatch.setattr(browser, "render_images", lambda *a: (_ for _ in ()).throw(AssertionError("browser used")))
    try:
        fetch.fetch_pages("https://example.com/c", log=lambda m: None, public_only=True)
    except fetch.Comic69Error as e:
        assert "NO_IMAGES" in str(e)
    else:
        raise AssertionError("expected NO_IMAGES")
