"""Keep the comics folder in cloud storage when comic69 runs in a container.

A container's disk is wiped when it sleeps, so with COMIC69_STORE set, every file under the comics folder
is mirrored to a small HTTP object store (on Cloudflare: the Worker in front of the container answers it
from R2). The store speaks four calls:

    GET    {store}/list            -> [{"key": "slug/comic.yaml", "size": 123}, ...]
    GET    {store}/o/<key>         -> the bytes
    PUT    {store}/o/<key>         <- the bytes
    DELETE {store}/o/<key>

Text files (yaml, json, md) come down when comic69 starts; a comic's images come down the first time a tool
touches that comic. Changes go up a few seconds after they are written, and right away when asked.
"""

from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote

import requests

TEXT = {".yaml", ".yml", ".json", ".md", ".txt"}
SKIP = (".trash/", ".env")


class CloudStore:
    def __init__(self, root: Path, url: str, every: float = 4.0):
        self.root = Path(root)
        self.url = url.rstrip("/")
        self.every = every
        self.http = requests.Session()
        self.lock = threading.RLock()
        self.remote: dict[str, int] = {}  # key -> size, as last seen in the store
        self.seen: dict[str, tuple[float, int]] = {}  # key -> (mtime, size) of what the store holds
        self.pulled: set[str] = set()  # comics whose images are on disk
        self.ready = threading.Event()  # set once the text files are down

    # -- store calls --
    def _o(self, key: str) -> str:
        return f"{self.url}/o/{quote(key)}"

    def _list(self) -> dict[str, int]:
        r = self.http.get(f"{self.url}/list", timeout=60)
        r.raise_for_status()
        return {o["key"]: int(o.get("size") or 0) for o in r.json()}

    def _get(self, key: str) -> None:
        p = (self.root / key).resolve()
        if not p.is_relative_to(self.root.resolve()):  # a key like ../x must not write outside the comics folder
            print(f"comic69: skipped store key outside the comics folder: {key}", file=sys.stderr)
            return
        r = self.http.get(self._o(key), timeout=300)
        r.raise_for_status()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(r.content)
        st = p.stat()
        self.seen[key] = (st.st_mtime, st.st_size)

    # -- down --
    def start(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        for attempt in range(10):
            try:
                with self.lock:
                    self.remote = self._list()
                    for key in self.remote:
                        if Path(key).suffix.lower() in TEXT:
                            self._get(key)
                break
            except Exception as e:
                print(f"comic69: cloud storage not reachable yet ({e})", file=sys.stderr)
                time.sleep(2 + attempt)
        self.ready.set()
        threading.Thread(target=self._loop, daemon=True).start()
        print(f"comic69: {len(self.remote)} file(s) in cloud storage", file=sys.stderr)

    def ensure(self, slug: str) -> None:
        """Bring down every file of one comic (its images too), once."""
        if not slug or slug in self.pulled or "/" in slug or "\\" in slug or slug.startswith("."):
            return
        with self.lock:
            if slug in self.pulled:
                return
            for key in self.remote:
                if key.startswith(slug + "/") and not (self.root / key).exists():
                    self._get(key)
            self.pulled.add(slug)

    # -- up --
    def _local(self) -> dict[str, tuple[float, int]]:
        out = {}
        for p in self.root.rglob("*"):
            if p.is_file():
                key = p.relative_to(self.root).as_posix()
                if key.startswith(SKIP) or key.endswith((".tmp", ".part")):
                    continue
                st = p.stat()
                out[key] = (st.st_mtime, st.st_size)
        return out

    def flush(self) -> int:
        """Send new and changed files up, and remove from the store what was deleted here."""
        with self.lock:
            local = self._local()
            sent = 0
            for key, ms in local.items():
                if self.seen.get(key) == ms:
                    continue
                try:
                    data = (self.root / key).read_bytes()
                except OSError:
                    continue
                self.http.put(self._o(key), data=data, timeout=300).raise_for_status()
                self.seen[key] = ms
                self.remote[key] = ms[1]
                sent += 1
            for key in [k for k in self.seen if k not in local]:
                slug = key.split("/", 1)[0]
                if slug in self.pulled or Path(key).suffix.lower() in TEXT:  # only what was really on disk
                    self.http.delete(self._o(key), timeout=60)
                    self.remote.pop(key, None)
                self.seen.pop(key, None)
            return sent

    def _loop(self) -> None:
        while True:
            time.sleep(self.every)
            try:
                self.flush()
            except Exception as e:  # keep trying; a failed upload is retried next round
                print(f"comic69: cloud sync failed ({e})", file=sys.stderr)


def from_env(root: Path) -> CloudStore | None:
    url = os.environ.get("COMIC69_STORE", "")
    return CloudStore(root, url) if url else None
