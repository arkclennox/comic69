"""A tiny in-memory imitation of the Mangaters /api/v1 for tests."""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = "test-key"


class State:
    def __init__(self):
        self.comics, self.chapters, self.pages, self.calls = {}, {}, {}, []


def make_server(state: State, port: int = 0):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body=None):
            data = json.dumps(body).encode() if body is not None else b""
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(n) if n else b""

        def _handle(self, method):
            body = self._body()
            path = self.path.split("?")[0]
            state.calls.append((method, self.path))
            if self.headers.get("Authorization") != f"Bearer {KEY}":
                return self._send(401, {"error": "unauthorized"})
            p = path.removeprefix("/api/v1")
            if p == "/comics" and method == "GET":
                return self._send(200, {"comics": list(state.comics.values())})
            if p == "/comics" and method == "POST":
                d = json.loads(body)
                state.comics[d["id"]] = {**d, "url": f"http://site/comic/{d['id']}"}
                return self._send(201, state.comics[d["id"]])
            m = re.fullmatch(r"/comics/([^/]+)", p)
            if m and method == "GET":
                return self._send(200, state.comics[m[1]]) if m[1] in state.comics else self._send(404, {"error": "nf"})
            if m and method == "PATCH":
                state.comics[m[1]].update(json.loads(body))
                return self._send(200, state.comics[m[1]])
            if re.fullmatch(r"/comics/([^/]+)/cover", p):
                return self._send(200, {"cover": "x"})
            m = re.fullmatch(r"/comics/([^/]+)/chapters", p)
            if m and method == "POST":
                d = json.loads(body)
                k = (m[1], float(d["number"]))
                if k in state.chapters and state.chapters[k].get("published") and not d.get("replace"):
                    return self._send(409, {"error": "exists"})
                state.chapters[k] = {**d, "published": False}
                return self._send(201, state.chapters[k])
            m = re.fullmatch(r"/comics/([^/]+)/chapters/([\d.]+)/pages/(\d+)", p)
            if m and method == "PUT":
                state.pages[(m[1], float(m[2]), int(m[3]))] = (self.headers.get("Content-Type"), len(body))
                return self._send(200, {"index": int(m[3]), "url": "u"})
            m = re.fullmatch(r"/comics/([^/]+)/chapters/([\d.]+)/publish", p)
            if m and method == "POST":
                k = (m[1], float(m[2]))
                state.chapters[k]["published"] = True
                return self._send(200, {"number": float(m[2]), "pages": json.loads(body)["pages"], "published": True})
            return self._send(404, {"error": f"no route {method} {p}"})

        def do_GET(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

        def do_PUT(self):
            self._handle("PUT")

        def do_PATCH(self):
            self._handle("PATCH")

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
