#!/usr/bin/env python3
"""Contacts Cleanup cockpit — tiny local server (stdlib only).

Serves the UI from <skill>/app and the workspace JSON files over a small API.
Contract: reference/contracts.md. Binds to 127.0.0.1 only.

    python3 server.py --workspace ~/ContactsCleanup [--port 8765]
"""
import argparse, json, mimetypes, os, re, socket, sys, tempfile, time
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import unquote, urlparse

SKILL = Path(__file__).resolve().parents[2]
APP = SKILL / "app"
NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
KIND_DIR = {"deck": "decks", "review": "reviews", "gallery": "galleries"}


def now():
    return datetime.now().isoformat(timespec="seconds")


def read_json(p, default=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(p, data):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".tmp-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


STUB_STATE = {
    "title": "Contacts cleanup",
    "counts": {},
    "metrics": [],
    "phases": [],
    "now": {"title": "Waiting for Claude", "detail": "Ask Claude to start the contacts cleanup.", "who": "agent"},
    "log": [],
    "busy": None,
}


class Handler(BaseHTTPRequestHandler):
    server_version = "ContactsCockpit/1.0"
    W: Path = None

    def log_message(self, fmt, *args):  # quiet
        if os.environ.get("COCKPIT_DEBUG"):
            sys.stderr.write("%s\n" % (fmt % args))

    # ---------- request guards (the page holds the user's contacts and its answers drive real deletes)
    def host_ok(self):
        """Anti DNS-rebinding: only answer requests addressed to this machine's loopback name and our port."""
        host = (self.headers.get("Host") or "").strip().lower()
        port = self.server.server_address[1]
        return host in (f"127.0.0.1:{port}", f"localhost:{port}")

    def origin_ok(self):
        """Anti CSRF for writes: a browser always sends Origin on cross-site POST/PUT; it must be our own page.
        JSON is required too, so a cross-site form/no-cors request can't even reach the handler."""
        port = self.server.server_address[1]
        origin = self.headers.get("Origin")
        if origin is not None and origin.lower() not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
            return False
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        return ctype == "application/json"

    def guard(self, write=False):
        if not self.host_ok() or (write and not self.origin_ok()):
            self.send_json({"error": "forbidden"}, 403)
            return False
        return True

    # ---------- helpers
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path: Path, root: Path):
        try:
            path = path.resolve()
            path.relative_to(root.resolve())
        except (ValueError, OSError):
            return self.send_json({"error": "forbidden"}, 403)
        if not path.is_file():
            return self.send_json({"error": "not found"}, 404)
        ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") or ctype.endswith("javascript") else ""))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 20 * 1024 * 1024:
            raise json.JSONDecodeError("too large", "", 0)
        raw = self.rfile.read(n) if n else b"{}"
        return json.loads(raw or b"{}")

    # ---------- routes
    def do_GET(self):
        if not self.guard():
            return
        path = unquote(urlparse(self.path).path)
        W = self.W
        if path in ("/", "/index.html"):
            return self.send_file(APP / "index.html", APP)
        if path.startswith("/app/"):
            return self.send_file(APP / path[5:], APP)
        if path.startswith("/media/"):
            return self.send_file(W / "media" / path[7:], W / "media")
        if path == "/api/health":
            return self.send_json({"ok": True, "workspace": str(W)})
        if path == "/api/state":
            st = read_json(W / "state.json") or json.loads(json.dumps(STUB_STATE))
            st["_workspace"] = str(W)
            st["_tasks"] = {k: sorted(p.stem for p in (W / d).glob("*.json")) for k, d in KIND_DIR.items()}
            return self.send_json(st)
        m = re.match(r"^/api/(deck|review|gallery)/([^/]+)$", path)
        if m and NAME_RE.match(m.group(2)):
            data = read_json(W / KIND_DIR[m.group(1)] / f"{m.group(2)}.json")
            return self.send_json(data) if data is not None else self.send_json({"error": "not found"}, 404)
        m = re.match(r"^/api/decisions/([^/]+)$", path)
        if m and NAME_RE.match(m.group(1)):
            return self.send_json(read_json(W / "decisions" / f"{m.group(1)}.json", {}))
        return self.send_json({"error": "not found"}, 404)

    def do_PUT(self):
        if not self.guard(write=True):
            return
        path = unquote(urlparse(self.path).path)
        m = re.match(r"^/api/decisions/([^/]+)$", path)
        if not (m and NAME_RE.match(m.group(1))):
            return self.send_json({"error": "not found"}, 404)
        try:
            data = self.body_json()
        except json.JSONDecodeError:
            return self.send_json({"error": "bad json"}, 400)
        data["updated"] = now()
        write_json(self.W / "decisions" / f"{m.group(1)}.json", data)
        return self.send_json({"ok": True, "updated": data["updated"]})

    def do_POST(self):
        if not self.guard(write=True):
            return
        path = unquote(urlparse(self.path).path)
        m = re.match(r"^/api/submit/([^/]+)$", path)
        if not (m and NAME_RE.match(m.group(1))):
            return self.send_json({"error": "not found"}, 404)
        name = m.group(1)
        try:
            extra = self.body_json()
        except json.JSONDecodeError:
            extra = {}
        ev = {"name": name, "at": now(), "summary": extra.get("summary", {})}
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        write_json(self.W / "events" / f"{ts}-{name}.json", ev)
        # flip the phase that owns this task to "active" so the UI shows Claude picking it up
        st = read_json(self.W / "state.json")
        if st:
            for ph in st.get("phases", []):
                if (ph.get("task") or {}).get("name") == name and ph.get("status") == "waiting_user":
                    ph["status"] = "active"
            title = name
            for d in KIND_DIR.values():
                q = read_json(self.W / d / f"{name}.json")
                if isinstance(q, dict) and q.get("title"):
                    title = q["title"]; break
            st["now"] = {"title": "Sent to Claude",
                         "detail": "Claude is picking this up — usually within a minute. You can leave this tab open and do something else.",
                         "who": "agent"}
            st.setdefault("log", []).append({"t": now(), "text": f"You sent “{title}”"})
            write_json(self.W / "state.json", st)
        return self.send_json({"ok": True, "event": ev})


def free_port(start):
    for p in range(start, start + 50):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    raise SystemExit("no free port")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", default=os.path.expanduser("~/ContactsCleanup"))
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    W = Path(os.path.expanduser(a.workspace)).resolve()
    for d in ("decks", "reviews", "galleries", "decisions", "events", "ops", "journal", "media", "snapshot", "backup", "sources"):
        (W / d).mkdir(parents=True, exist_ok=True)
    Handler.W = W
    port = free_port(a.port)
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    (W / ".cockpit.json").write_text(json.dumps({"url": f"http://127.0.0.1:{port}/", "pid": os.getpid(), "port": port}))
    print(f"Cockpit: http://127.0.0.1:{port}/  (workspace {W})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
