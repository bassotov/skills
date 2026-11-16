"""Shared helpers for the Telegram module (workspace paths, config, snapshots, people, phones, dates)."""
import datetime
import json
import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _names as N  # noqa: E402

DEFAULT_WS = "~/ContactsCleanup"
SERVICE_IDS = {777000, 42777}  # Telegram's own service accounts


# ------------------------------------------------------------------ small utils
def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


def workspace(arg):
    W = Path(os.path.expanduser(arg or DEFAULT_WS)).resolve()
    W.mkdir(parents=True, exist_ok=True)
    return W


def add_ws(ap):
    ap.add_argument("--workspace", default=DEFAULT_WS, help="workspace folder (default ~/ContactsCleanup)")
    return ap


def read_json(path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        die(f"Cannot parse {p}: {e}")


def write_json(path, obj, private=False, indent=1):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".tmp-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent)
    if private:
        os.chmod(tmp, 0o600)
    os.replace(tmp, p)


def today():
    t = os.environ.get("CC_TODAY")
    return datetime.date.fromisoformat(t) if t else datetime.date.today()


def now_iso():
    return datetime.datetime.now().isoformat(timespec="seconds")


# ------------------------------------------------------------------ workspace paths
def tg_dir(W, create=False):
    d = Path(W) / "telegram"
    if create:
        d.mkdir(parents=True, exist_ok=True)
        os.chmod(d, 0o700)
    return d


def src_dir(W):
    d = Path(W) / "sources" / "telegram"
    d.mkdir(parents=True, exist_ok=True)
    return d


def session_base(W, account):
    return str(tg_dir(W) / account)  # Telethon appends ".session"


def config_path(W, account):
    return tg_dir(W) / f"{account}.config"


def accounts(W):
    d = tg_dir(W)
    return sorted(p.stem for p in d.glob("*.config")) if d.exists() else []


def read_config(W, account, api_id=None):
    """Returns (api_id:int, api_hash:str) or None. Accepts JSON {"api_id","api_hash"} or a bare api_hash
    (legacy; then api_id must be given)."""
    p = config_path(W, account)
    if not p.exists():
        return None
    raw = p.read_text(encoding="utf-8").strip()
    try:
        d = json.loads(raw)
        if isinstance(d, dict) and d.get("api_hash"):
            aid = int(d.get("api_id") or api_id or 0)
            return (aid, d["api_hash"]) if aid else None
    except (json.JSONDecodeError, ValueError):
        pass
    if re.fullmatch(r"[0-9a-fA-F]{32}", raw) and api_id:
        return int(api_id), raw
    return None


def write_config(W, account, api_id, api_hash):
    tg_dir(W, create=True)
    p = config_path(W, account)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"api_id": int(api_id), "api_hash": api_hash}, f)
    os.chmod(p, 0o600)


# ------------------------------------------------------------------ telethon plumbing
def need_telethon(W=None):
    """Import telethon, or re-exec inside W/.venv, or explain how to install it."""
    try:
        import telethon  # noqa: F401
        return
    except ImportError:
        pass
    if W is not None and not os.environ.get("CC_TG_REEXEC"):
        py = Path(W) / ".venv" / "bin" / "python"
        if py.exists():
            os.environ["CC_TG_REEXEC"] = "1"
            os.execv(str(py), [str(py)] + sys.argv)
    die("The 'telethon' package is missing.\n"
        "  Fix: bash <skill>/scripts/setup.sh --workspace <W> --with-telegram\n"
        "  or:  python3 -m venv <W>/.venv && <W>/.venv/bin/pip install telethon qrcode phonenumbers\n"
        "       then run this script with <W>/.venv/bin/python")


def make_client(W, account, **kw):
    """Telethon client for an account. flood_sleep_threshold=0 so a FloodWait raises immediately and we
    can stop cleanly instead of silently sleeping."""
    from telethon import TelegramClient
    cfg = read_config(W, account)
    if not cfg:
        die(f"No credentials for account '{account}' (expected {config_path(W, account)}). Run login.py first.")
    kw.setdefault("flood_sleep_threshold", 0)
    kw.setdefault("device_model", DEVICE_NAME)
    return TelegramClient(session_base(W, account), cfg[0], cfg[1], **kw)


def lock_session_files(W, account):
    for ext in (".session", ".session-journal"):
        p = Path(session_base(W, account) + ext)
        if p.exists():
            os.chmod(p, 0o600)


DEVICE_NAME = "Contacts cleanup (Mac)"  # what Telegram -> Settings -> Devices shows, so the user can find and end it at wrap-up


def fmt_wait(seconds):
    seconds = int(seconds)
    if seconds >= 3600:
        return f"{seconds // 3600} h {(seconds % 3600) // 60} min"
    if seconds >= 60:
        return f"{seconds // 60} min {seconds % 60} s"
    return f"{seconds} s"


# ------------------------------------------------------------------ phones
def digits(p):
    return re.sub(r"\D", "", p or "")


def pkey(p):
    """Phone match key: last 10 digits (ignores country code / trunk-prefix differences). None if too short."""
    d = digits(p)
    return d[-10:] if len(d) >= 7 else None


try:
    import phonenumbers as _pn
except ImportError:  # optional
    _pn = None


def fmt_phone(p):
    """International format ('+7 900 000-00-01'); falls back to '+digits'."""
    d = digits(p)
    if not d:
        return ""
    if _pn:
        try:
            n = _pn.parse("+" + d, None)
            if _pn.is_possible_number(n):
                return _pn.format_number(n, _pn.PhoneNumberFormat.INTERNATIONAL)
        except Exception:
            pass
    return "+" + d


def flag_emoji(p):
    if not _pn:
        return ""
    try:
        n = _pn.parse("+" + digits(p), None)
        r = _pn.region_code_for_number(n)
        if r and len(r) == 2:
            return "".join(chr(0x1F1E6 + ord(c) - 65) for c in r.upper())
    except Exception:
        pass
    return ""


# ------------------------------------------------------------------ dates
def age_years(date_str, ref=None):
    """Calendar-year distance (this year = 0, last year = 1, ...). None if unknown."""
    if not date_str:
        return None
    ref = ref or today()
    try:
        return ref.year - int(date_str[:4])
    except ValueError:
        return None


# ------------------------------------------------------------------ telegram links
_TME = re.compile(r"(?:https?://)?(?:www\.)?(?:t|telegram)\.me/(@?)([A-Za-z0-9_]{3,})(?:[/?#].*)?$", re.I)
_TME_ID = re.compile(r"^(?:id)?(\d{5,})$")


def parse_tg_url(u):
    """-> ('user', username_lower) | ('id', int) | None   for t.me/x, t.me/@id123, tg://user?id=123, tg://resolve?domain=x."""
    u = (u or "").strip()
    m = re.match(r"tg://user\?id=(\d+)", u, re.I)
    if m:
        return ("id", int(m.group(1)))
    m = re.match(r"tg://resolve\?domain=([A-Za-z0-9_]+)", u, re.I)
    if m:
        return ("user", m.group(1).lower())
    m = _TME.match(u)
    if m:
        at, name = m.group(1), m.group(2)
        if at == "@" or re.fullmatch(r"id\d{5,}", name):
            mi = _TME_ID.match(name)
            if mi:
                return ("id", int(mi.group(1)))
        if name.lower() in ("joinchat", "addstickers", "share", "c", "s", "iv", "proxy", "socks", "login"):
            return None
        return ("user", name.lower())
    return None


def tg_url(person):
    """Preferred link: https://t.me/<username>; fallback tg://user?id=<id> only when no username exists."""
    for u in person.get("usernames") or []:
        if u:
            return "https://t.me/" + u
    if person.get("id"):
        return "tg://user?id=%s" % person["id"]
    return None


# ------------------------------------------------------------------ snapshots (cards)
_PHOTO_KEYS = ("has_photo", "has_image", "hasPhoto", "hasImage", "image", "photo")


def _vals(x):
    out = []
    for v in x or []:
        if isinstance(v, dict):
            v = v.get("value") or v.get("text") or v.get("url") or ""
        if v:
            out.append(str(v))
    return out


def normalize_card(c):
    first, last = (c.get("first") or c.get("firstName") or ""), (c.get("last") or c.get("lastName") or "")
    name = c.get("name") or (first + " " + last).strip()
    labels = c.get("ulab") or [None] * len(c.get("urls") or [])
    has_photo = None
    for k in _PHOTO_KEYS:
        if k in c and c[k] is not None:
            has_photo = bool(c[k])
            break
    return {
        "id": c.get("id"), "name": name, "first": first, "last": last,
        "org": c.get("org") or c.get("organization") or "", "nick": c.get("nick") or c.get("nickname") or "",
        "job": c.get("job") or "", "note": c.get("note") or "",
        "phones": _vals(c.get("phones")), "emails": _vals(c.get("emails")), "urls": _vals(c.get("urls")),
        "url_labels": labels, "has_photo": has_photo,
    }


def load_snapshot(path):
    d = read_json(path)
    if d is None:
        die(f"Snapshot not found: {path}")
    if isinstance(d, dict):
        d = d.get("contacts") or d.get("cards") or d.get("people") or []
    return [normalize_card(c) for c in d if c.get("id")]


def snapshots(W):
    return sorted((Path(W) / "snapshot").glob("contacts-*.json"))


def latest_snapshot(W):
    s = snapshots(W)
    return s[-1] if s else None


# ------------------------------------------------------------------ people
def best_name(person):
    """Most presentable name: prefer 2-3 token names without junk, in the order names were seen
    (contact-saved names come first)."""
    best, best_score = "", -1
    for i, raw in enumerate(person.get("names") or []):
        n = N.clean(raw)
        if not n or not re.search(r"[^\W\d_]", n):
            continue
        toks = n.split()
        score = 10 - i * 0.01
        score += {1: 0, 2: 3, 3: 2}.get(len(toks), -2 if len(toks) > 3 else 0)
        if len(n) > 40:
            score -= 3
        if score > best_score:
            best, best_score = n, score
    return best


def person_phones(p):
    """All phone numbers (digits) known for a person; export-sourced people can have several (one per saved entry)."""
    out = []
    for x in [p.get("phone")] + list(p.get("phones") or []):
        d = digits(x)
        if d and d not in out:
            out.append(d)
    return out


def person_pkeys(p):
    return [k for k in (pkey(x) for x in person_phones(p)) if k]


def person_key_names(person):
    return [k for k in (N.key(n) for n in person.get("names") or []) if k]


def initials(name):
    parts = [p for p in re.split(r"\s+", name or "") if p and p[0].isalpha()]
    return "".join(p[0].upper() for p in parts[:2]) or "?"


def load_people(W, required=True):
    d = read_json(src_dir(W) / "people.json")
    if d is None:
        if required:
            die("No people.json yet. Run fetch.py (API) or import_export.py (Telegram Desktop export) first.")
        return None
    return d


# ------------------------------------------------------------------ review / decisions
def decisions(W, name):
    return read_json(Path(W) / "decisions" / f"{name}.json", {}) or {}


def review_state(review, dec):
    """-> {section_key: {item_id: {"on": bool, "values": {...}|None, "survivor":..., "delete": bool}}} with defaults applied."""
    out = {}
    secs = (dec or {}).get("sections", {}) if (dec or {}).get("kind", "review") == "review" else {}
    for s in review.get("sections", []):
        sd = secs.get(s["key"], {})
        d = {}
        for it in s.get("items", []):
            x = sd.get(it["id"])
            default = bool(it.get("default", False))
            on = bool(x.get("on", default)) if isinstance(x, dict) and "on" in x else default
            d[it["id"]] = {"on": on, "values": (x or {}).get("values") if isinstance(x, dict) else None,
                           "raw": x}
        out[s["key"]] = d
    return out


def card_by_id(cards):
    return {c["id"]: c for c in cards}


def abs_media(W, src):
    """'/media/photos/x.jpg' -> absolute path under W/media."""
    return Path(W) / "media" / src.lstrip("/").split("media/", 1)[-1]
