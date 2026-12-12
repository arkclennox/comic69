"""Pages from links: a chapter web page, direct images, a ZIP, share links."""
import io
import threading
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PIL import Image

from comic69.fetch import fetch_pages, images_in_page, normalize
from comic69.util import Comic69Error


def png(w, h, color="white"):
    b = io.BytesIO()
    Image.new("RGB", (w, h), color).save(b, "PNG")
    return b.getvalue()


@pytest.fixture
def site(tmp_path):
    (tmp_path / "img").mkdir()
    for i in (1, 2, 3):
        (tmp_path / "img" / f"{i}.png").write_bytes(png(800, 1200))
    (tmp_path / "img" / "logo.png").write_bytes(png(120, 40))
    (tmp_path / "chapter.html").write_text("""<html><body>
      <header><img src="/img/logo.png"></header>
      <div class="reader">
        <img src="data:image/gif;base64,R0lGOD" data-src="/img/1.png">
        <img data-lazy-src="img/2.png">
        <img srcset="/img/logo.png 1x, /img/3.png 2x">
        <img src="/img/2.png">
      </div><footer><img src="/img/logo.png"></footer></body></html>""")
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as z:
        z.writestr("10.png", png(400, 600))
        z.writestr("2.png", png(400, 600))
    (tmp_path / "pages.cbz").write_bytes(zbuf.getvalue())
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(tmp_path)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def test_web_page_keeps_comic_pages_in_order(site):
    pages = fetch_pages(f"{site}/chapter.html", log=lambda m: None)
    assert [n.split("-", 1)[1] for n, _ in pages] == ["1.png", "2.png", "3.png"]  # no logos, no duplicates


def test_direct_images_and_archive(site):
    pages = fetch_pages(f"{site}/img/2.png\n{site}/pages.cbz", log=lambda m: None)
    assert len(pages) == 3 and pages[1][0] == "2.png" and pages[2][0] == "10.png"


def test_errors_and_share_links(site):
    with pytest.raises(Comic69Error, match="NO_LINK"):
        fetch_pages("just words", log=lambda m: None)
    with pytest.raises(Comic69Error, match="private"):
        fetch_pages(f"{site}/img/1.png", log=lambda m: None, public_only=True)
    assert "id=abc_1" in normalize("https://drive.google.com/file/d/abc_1/view?usp=sharing")
    assert normalize("https://www.dropbox.com/s/x/a.zip?dl=0").endswith("dl=1")
    with pytest.raises(Comic69Error, match="FOLDER_LINK"):
        normalize("https://drive.google.com/drive/folders/xyz")
    assert images_in_page('<img src="a.jpg"><img src="a.jpg">', "https://e.com/c/") == ["https://e.com/c/a.jpg"]
