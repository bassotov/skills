"""Shared helpers for the macOS Contacts engine: workspace paths, state reporting,
JXA runner with friendly permission errors, and snapshot loading (new + legacy formats)."""
import json, os, re, subprocess, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent
STATE_PY = SCRIPTS / "state.py"
DEFAULT_WS = "~/ContactsCleanup"

TERMINAL_NAMES = {
    "com.apple.Terminal": "Terminal", "com.googlecode.iterm2": "iTerm", "com.mitchellh.ghostty": "Ghostty",
    "dev.warp.Warp-Stable": "Warp", "com.microsoft.VSCode": "Visual Studio Code", "com.todesktop.230313mzl4w4u92": "Cursor",
    "com.anthropic.claudefordesktop": "Claude", "com.t3tools.t3code": "T3 Code",
}


def ws_path(arg=None):
    return Path(os.path.expanduser(arg or DEFAULT_WS)).resolve()


def add_ws_arg(ap):
    ap.add_argument("--workspace", default=DEFAULT_WS, help="workspace folder (default ~/ContactsCleanup)")


def ts():
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def today():
    return datetime.now().strftime("%Y-%m-%d")


# ---------------------------------------------------------------- state.py bridge
def state(W, *args):
    """Call state.py (the only writer of state.json). Never raises."""
    try:
        subprocess.run([sys.executable, str(STATE_PY), *map(str, args), "--workspace", str(W)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
    except Exception:
        pass


def state_get(W):
    p = Path(W) / "state.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def metric_add(W, key, label, delta):
    if not delta:
        return
    cur = 0
    for m in state_get(W).get("metrics", []):
        if m.get("key") == key and isinstance(m.get("value"), int):
            cur = m["value"]
    state(W, "metric", key, label, cur + int(delta))


# ---------------------------------------------------------------- JXA
def terminal_name():
    bid = os.environ.get("__CFBundleIdentifier", "")
    if bid in TERMINAL_NAMES:
        return TERMINAL_NAMES[bid]
    tp = os.environ.get("TERM_PROGRAM", "")
    return {"Apple_Terminal": "Terminal", "iTerm.app": "iTerm", "vscode": "Visual Studio Code",
            "ghostty": "Ghostty", "WarpTerminal": "Warp"}.get(tp, "the app you are running this from (Terminal, iTerm, Claude, ...)")


PERMISSION_HELP = (
    "macOS blocked access to Contacts.\n"
    "Fix: System Settings -> Privacy & Security -> Automation -> allow {term} to control Contacts.\n"
    "(If you never saw a prompt: System Settings -> Privacy & Security -> Automation, find {term}, switch 'Contacts' ON.)\n"
    "Then run the same command again."
)


def permission_problem(stderr):
    s = stderr or ""
    return ("-1743" in s) or ("Not authorized to send Apple events" in s) or ("not allowed assistive" in s.lower())


def permission_message():
    return PERMISSION_HELP.format(term=terminal_name())


def run_jxa(script, args=(), timeout=900, stream=None):
    """Run a JXA file. If `stream` is a callable, stdout lines are passed to it as they arrive.
    Returns (returncode, stdout_text, stderr_text)."""
    cmd = ["osascript", "-l", "JavaScript", str(script), *map(str, args)]
    if stream is None:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout, r.stderr
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
    import threading
    errbuf = []
    t = threading.Thread(target=lambda: errbuf.append(p.stderr.read()), daemon=True); t.start()
    out = []
    for line in p.stdout:
        out.append(line); stream(line.rstrip("\n"))
    p.wait(timeout=timeout); t.join(5)
    return p.returncode, "".join(out), "".join(errbuf)


def die(msg, code=1):
    print(msg, file=sys.stderr); sys.exit(code)


def check_macos():
    if sys.platform != "darwin":
        die("This engine drives macOS Contacts.app, so it only runs on a Mac.")


# ---------------------------------------------------------------- snapshots
def latest_snapshot(W):
    snaps = sorted((Path(W) / "snapshot").glob("contacts-*.json"))
    return snaps[-1] if snaps else None


def _s(v):
    return v if isinstance(v, str) else ("" if v is None else str(v))


def _lst(v, labels=None):
    out = []
    for i, x in enumerate(v or []):
        if isinstance(x, dict):
            out.append({"label": _s(x.get("label")), "value": _s(x.get("value"))})
        else:
            out.append({"label": _s(labels[i]) if labels and i < len(labels) else "", "value": _s(x)})
    return [x for x in out if x["value"]]


def normalize_contact(c):
    """Accept the export.js format and the older flat format (phones/emails as plain string lists)."""
    return {
        "id": _s(c.get("id")), "name": _s(c.get("name")).strip(),
        "first": _s(c.get("first")).strip(), "last": _s(c.get("last")).strip(), "middle": _s(c.get("middle")).strip(),
        "nick": _s(c.get("nick")).strip(), "org": _s(c.get("org")).strip(), "job": _s(c.get("job")).strip(),
        "dept": _s(c.get("dept")).strip(), "note": _s(c.get("note")),
        "birthday": c.get("birthday"),
        "phones": _lst(c.get("phones")), "emails": _lst(c.get("emails")),
        "urls": _lst(c.get("urls"), c.get("ulab")),
        "addresses": c.get("addresses") if isinstance(c.get("addresses"), int) else len(c.get("addresses") or []),
        "social": c.get("social") or [],
        "created": c.get("created"), "modified": c.get("modified"),
        "hasImage": c.get("hasImage"), "isMe": bool(c.get("isMe")), "company": bool(c.get("company")),
    }


def load_snapshot(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("contacts") or data.get("people") or []
    out = []
    for c in data:
        n = normalize_contact(c)
        if not n["name"]:
            n["name"] = (" ".join(x for x in (n["first"], n["last"]) if x) or n["org"]).strip()
        if n["id"]:
            out.append(n)
    return out


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path, obj):
    p = Path(path); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)
