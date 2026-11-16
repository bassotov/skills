"""Shared helpers for the "people source" readers (WhatsApp, iMessage, calls, LinkedIn, ...).

Stdlib only. `phonenumbers` is used when importable and degrades gracefully when not.
Python 3.9 compatible (macOS ships 3.9 with the Command Line Tools).

Every reader writes W/sources/<source>/people.json:

    {"source": "whatsapp", "generated": "2026-11-15T21:07:00", "meta": {...free-form diagnostics...},
     "people": [{"key": "+447700900123", "names": [...], "phones": [...], "emails": [...],
                 "last_contact": "2026-10-02" | null, "count": 212 | null, "source": "whatsapp",
                 "extra": {"company": null, "position": null, "username": null, "photo": null, ...}}]}

See reference/sources.md for the full shape.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:  # optional
    import phonenumbers  # type: ignore
except Exception:  # pragma: no cover
    phonenumbers = None

CORE_DATA_EPOCH = 978307200  # 2001-01-01T00:00:00Z in unix seconds
HERE = Path(__file__).resolve().parent
SKILL = HERE.parents[1]


# ---------------------------------------------------------------- misc


def eprint(*a):
    print(*a, file=sys.stderr)


def die(msg, code=2):
    eprint(msg)
    sys.exit(code)


def workspace(arg):
    W = Path(os.path.expanduser(arg or "~/ContactsCleanup")).resolve()
    return W


def source_dir(W, name):
    d = Path(W) / "sources" / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def atomic_write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, str(path))


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


# ---------------------------------------------------------------- phones


def digits(s):
    return re.sub(r"\D", "", s or "")


def last10(s):
    """Last 10 digits of a phone-ish string; None when it has fewer than 7 digits."""
    d = digits(s)
    return d[-10:] if len(d) >= 7 else None


def to_e164(raw, region=None):
    """Best-effort E.164. Returns '+<digits>' or None when it can't be trusted.

    - already international ('+...' or '00...') -> trusted as-is (validated with phonenumbers if present)
    - national format + `region` (ISO-3166 alpha-2, e.g. from iMessage handle.country) -> needs phonenumbers
    """
    if not raw:
        return None
    raw = str(raw).strip()
    d = digits(raw)
    if len(d) < 7:
        return None
    intl = raw.startswith("+") or raw.startswith("00")
    if phonenumbers is not None:
        try:
            if intl:
                p = phonenumbers.parse("+" + d[2:] if raw.startswith("00") else raw, None)
            else:
                p = phonenumbers.parse(raw, (region or "").upper() or None)
            if phonenumbers.is_possible_number(p):
                return phonenumbers.format_number(p, phonenumbers.PhoneNumberFormat.E164)
        except Exception:
            pass
        if not intl:
            return None
    if intl:
        d = d[2:] if raw.startswith("00") else d
        return "+" + d if 7 <= len(d) <= 15 else None
    return None


def pretty_phone(e164):
    if phonenumbers is not None:
        try:
            return phonenumbers.format_number(phonenumbers.parse(e164, None), phonenumbers.PhoneNumberFormat.INTERNATIONAL)
        except Exception:
            pass
    return e164


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def clean_email(s):
    s = (s or "").strip().lower()
    return s if EMAIL_RE.match(s) else None


def classify_address(raw, region=None):
    """Classify an iMessage handle / call address.

    -> (kind, key, phone, email)   kind: phone | email | short_code | business | alnum | empty
    phone: key = E.164 when it can be trusted, else 'tel:<digits>' (national format with no usable region).
    """
    raw = (raw or "").strip()
    if not raw:
        return "empty", None, None, None
    if raw.lower().startswith("urn:"):
        return "business", None, None, None  # Apple Messages for Business
    if "@" in raw:
        e = clean_email(raw)
        return ("email", e, None, e) if e else ("alnum", None, None, None)
    d = digits(raw)
    if re.fullmatch(r"[+\d\s().\-\u00a0]+", raw) and d:
        if len(d) < 7:
            return "short_code", None, None, None
        e164 = to_e164(raw, region)
        if e164:
            return "phone", e164, e164, None
        return "phone", "tel:" + d, None, None
    return "alnum", None, None, None  # alphanumeric sender id such as 'MyBank'


# ---------------------------------------------------------------- dates


def core_data_to_dt(v):
    """Core Data / Apple epoch (2001-01-01) -> aware UTC datetime. Accepts seconds or nanoseconds."""
    if v is None:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    if v == 0:
        return None
    if abs(v) > 1e11:  # nanoseconds (Messages chat.db since macOS 10.13)
        v = v / 1e9
    try:
        return datetime.fromtimestamp(v + CORE_DATA_EPOCH, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None


def iso_day(d):
    if d is None:
        return None
    if isinstance(d, datetime):
        return d.astimezone().date().isoformat() if d.tzinfo else d.date().isoformat()
    return d.isoformat()


def parse_day(s):
    if not s:
        return None
    try:
        return date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def max_day(a, b):
    """Max of two ISO day strings, tolerating None."""
    if not a:
        return b
    if not b:
        return a
    return a if a >= b else b


def min_day(a, b):
    if not a:
        return b
    if not b:
        return a
    return a if a <= b else b


def days_between(later, earlier):
    return (later - earlier).days


def ago(days):
    """Human 'time since' used on cards: 'today', '3 weeks ago', '2 years ago'."""
    if days is None:
        return None
    if days <= 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 14:
        return "%d days ago" % days
    if days < 60:
        return "%d weeks ago" % (days // 7)
    if days < 365:
        m = max(2, round(days / 30.4))
        return "%d months ago" % m
    y = days / 365.25
    if y < 1.5:
        return "a year ago"
    return "%d years ago" % int(y)


# ---------------------------------------------------------------- sqlite


def copy_sqlite_with_sidecars(src, dest_dir, name=None):
    """Copy a SQLite file plus its -wal/-shm into dest_dir (so un-checkpointed rows are included).

    Never touches the original beyond reading it. Returns the path of the copied main file.
    """
    src = Path(src)
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = name or src.name
    dst = dest_dir / name
    shutil.copy2(str(src), str(dst))
    for suf in ("-wal", "-shm"):
        side = Path(str(src) + suf)
        if side.exists():
            try:
                shutil.copy2(str(side), str(dst) + suf)
            except OSError:
                pass
    return dst


def open_copy_readonly(path):
    """Open a COPY of a database read-only. Falls back to a normal open of the (disposable) copy when SQLite
    cannot open a WAL database read-only (e.g. a stale -shm). Never use this on a live original."""
    uri = "file:%s?mode=ro" % str(path).replace("?", "%3f").replace("#", "%23")
    try:
        con = sqlite3.connect(uri, uri=True)
        con.execute("select count(*) from sqlite_master").fetchone()
    except sqlite3.Error:
        con = sqlite3.connect(str(path))
    con.text_factory = lambda b: b.decode("utf-8", "replace")
    try:
        con.execute("PRAGMA query_only=ON")
    except sqlite3.Error:
        pass
    return con


def table_names(con):
    return {r[0] for r in con.execute("select name from sqlite_master where type in ('table','view')")}


def table_columns(con, table):
    try:
        return [r[1] for r in con.execute('PRAGMA table_info("%s")' % table.replace('"', '""'))]
    except sqlite3.Error:
        return []


def has_tables(path, *needed):
    """True when the sqlite file at `path` opens and contains all tables in `needed`."""
    try:
        con = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            return set(needed) <= table_names(con)
        finally:
            con.close()
    except sqlite3.Error:
        return False


def explain_permission_error(path):
    return (
        "macOS refused access to:\n  %s\n"
        "This folder is protected (Privacy & Security). Two ways forward:\n"
        "  1. System Settings > Privacy & Security > Full Disk Access: switch on the app you run Claude from\n"
        "     (Terminal, iTerm, Warp, T3 Code, Claude desktop, ...), then fully quit and reopen it. Turn it off again afterwards.\n"
        "  2. Or copy the file(s) yourself in Finder (Finder is allowed in): Go > Go to Folder..., paste the path, copy the\n"
        "     database together with its -wal and -shm files into the workspace's sources folder, then pass --db <that copy>." % path
    )


# ---------------------------------------------------------------- people shape


def new_person(key, source, names=None, phones=None, emails=None, last_contact=None, count=None, **extra):
    base_extra = {"company": None, "position": None, "username": None, "photo": None}
    base_extra.update(extra)
    return {
        "key": key,
        "names": [n for n in dict.fromkeys(x.strip() for x in (names or []) if x and x.strip())],
        "phones": list(dict.fromkeys(phones or [])),
        "emails": list(dict.fromkeys(emails or [])),
        "last_contact": last_contact,
        "count": count,
        "source": source,
        "extra": base_extra,
    }


def write_people(W, source, people, meta=None):
    out = source_dir(W, source) / "people.json"
    atomic_write_json(out, {"source": source, "generated": now_iso(), "meta": meta or {}, "people": people})
    return out


def load_people_file(path):
    """Lenient loader. Accepts the shared shape, a bare list, or the Telegram module's own shape
    ({"people": {"<key>": {"names", "phone", "usernames", "last_chat", "is_contact", ...}}}; the one-off `last` also works).
    Always returns (list in shared shape, meta)."""
    data = read_json(path)
    if data is None:
        return None, {}
    src_default = Path(path).parent.name
    meta = {}
    if isinstance(data, dict):
        meta = data.get("meta") or {}
        src_default = data.get("source") or src_default
        people = data.get("people", [])
    else:
        people = data
    out = []
    items = people.items() if isinstance(people, dict) else enumerate(people)
    for k, p in items:
        if not isinstance(p, dict):
            continue
        phones = list(p.get("phones") or [])
        if p.get("phone"):
            phones.append(p["phone"] if str(p["phone"]).startswith("+") else "+" + digits(p["phone"]))
        extra = dict(p.get("extra") or {})
        usernames = p.get("usernames") or ([p["username"]] if p.get("username") else [])
        if usernames and not extra.get("username"):
            extra["username"] = usernames[0]
        if p.get("unread") and not p.get("is_contact") and not p.get("last_out"):
            extra.setdefault("one_way", True)  # Telegram sibling's weak spam signal: non-contact, unread, you never wrote
        out.append({
            "key": str(p.get("key") or p.get("id") or k),
            "names": list(p.get("names") or ([p["name"]] if p.get("name") else [])),
            "phones": phones,
            "emails": list(p.get("emails") or []),
            "last_contact": p.get("last_contact") or p.get("last_chat") or p.get("last"),
            "count": p.get("count"),
            "source": p.get("source") or src_default,
            "extra": extra,
        })
    return out, {"source": src_default, **meta}


# ---------------------------------------------------------------- contacts snapshot


def load_snapshot(path):
    """Contacts.app export -> list of cards [{id, name, first, last, org, nick, phones[], emails[], ...}]."""
    data = read_json(path)
    if data is None:
        die("Could not read contacts snapshot: %s" % path)
    if isinstance(data, dict):
        for k in ("contacts", "cards", "people", "items"):
            if isinstance(data.get(k), list):
                data = data[k]
                break
    if not isinstance(data, list):
        die("Unrecognised snapshot shape in %s (expected a JSON list of contacts)" % path)
    return data


def latest_snapshot(W):
    snaps = sorted((Path(W) / "snapshot").glob("contacts-*.json"))
    return snaps[-1] if snaps else None


def card_name(c):
    n = c.get("name")
    if n:
        return n
    return " ".join(x for x in (c.get("first"), c.get("last")) if x) or (c.get("org") or "")


def card_phones(c):
    out = []
    for p in c.get("phones") or []:
        out.append(p.get("value") if isinstance(p, dict) else p)
    return [p for p in out if p]


def card_emails(c):
    out = []
    for e in c.get("emails") or []:
        out.append(e.get("value") if isinstance(e, dict) else e)
    return [clean_email(e) for e in out if clean_email(e)]


# ---------------------------------------------------------------- name matching
# Uses scripts/contacts/names.py (same_person / norm_tokens / canon) when importable, otherwise a small built-in
# fallback with Cyrillic transliteration and common nickname folding. `origin` says which one is active.

_TR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя", ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "", "y", "", "e", "yu", "ya"]))
_NICK = {"nastya": "anastasia", "anastasiia": "anastasia", "katya": "ekaterina", "kate": "ekaterina", "katerina": "ekaterina", "sasha": "alexander", "alex": "alexander", "aleksandr": "alexander", "alexandr": "alexander", "lena": "elena", "dasha": "daria", "darya": "daria", "dariya": "daria", "masha": "maria", "mariia": "maria", "pasha": "pavel", "dima": "dmitry", "dmitriy": "dmitry", "dmitrii": "dmitry", "zhenya": "evgeny", "zheka": "evgeny", "evgeniy": "evgeny", "eugene": "evgeny", "evgenii": "evgeny", "vova": "vladimir", "vlad": "vladislav", "kostya": "konstantin", "misha": "mikhail", "stas": "stanislav", "julia": "yulia", "yuliya": "yulia", "yulya": "yulia", "olya": "olga", "galya": "galina", "anya": "anna", "natasha": "natalya", "natalia": "natalya", "nataliya": "natalya", "lesha": "alexey", "alexei": "alexey", "aleksey": "alexey", "lera": "valeria", "polya": "polina", "ksyusha": "ksenia", "kseniya": "ksenia", "vanya": "ivan", "max": "maxim", "maksim": "maxim", "kolya": "nikolay", "nikolai": "nikolay", "vika": "viktoria", "victoria": "viktoria", "sonya": "sofia", "sofya": "sofia", "sophie": "sofia", "tanya": "tatyana", "tatiana": "tatyana", "ilia": "ilya", "sergei": "sergey", "serezha": "sergey", "artyom": "artem", "danila": "daniil", "liza": "elizaveta", "tolya": "anatoly", "roma": "roman", "grisha": "grigory", "andrei": "andrey", "vitaly": "vitaliy", "asya": "anastasia", "valery": "valeriy",
         # western
         "bob": "robert", "rob": "robert", "bill": "william", "will": "william", "mike": "michael", "jim": "james", "jimmy": "james", "tom": "thomas", "dave": "david", "chris": "christopher", "matt": "matthew", "nick": "nicholas", "tony": "anthony", "steve": "steven", "liz": "elizabeth", "beth": "elizabeth", "jen": "jennifer", "jenny": "jennifer", "sam": "samuel", "ben": "benjamin", "dan": "daniel", "joe": "joseph", "andy": "andrew", "pete": "peter", "rick": "richard", "dick": "richard"}


def _fb_tokens(s):
    s = "".join(_TR.get(ch, ch) for ch in re.sub(r"[^\w\s-]", " ", s or "").lower())
    return [t for t in s.split() if t]


def _fb_same(a, b):
    """Fallback: same canonical first name + similar surname (either order), or identical token sets."""
    import difflib

    ta, tb = [_NICK.get(x, x) for x in _fb_tokens(a)], [_NICK.get(x, x) for x in _fb_tokens(b)]
    if len(ta) < 2 or len(tb) < 2:
        return False
    if sorted(ta) == sorted(tb):
        return True
    stem = lambda x: re.sub(r"(aya|ya|a|iy|y|i)$", "", x)  # noqa: E731
    for fa, la in ((ta[0], ta[-1]), (ta[-1], ta[0])):
        for fb_, lb in ((tb[0], tb[-1]), (tb[-1], tb[0])):
            if fa == fb_ and difflib.SequenceMatcher(None, stem(la), stem(lb)).ratio() >= 0.85:
                return True
    return False


class NameMatcher:
    """tokens(name) -> candidate-lookup tokens ; same(name_a, name_b) -> bool ; origin tells which implementation is active."""

    THRESHOLD = 0.8  # names.same_person: >=0.8 is "worth offering as a merge"

    def __init__(self):
        self.origin = "builtin-fallback"
        self._mod = None
        p = SKILL / "scripts" / "contacts" / "names.py"
        if p.exists():
            try:
                spec = importlib.util.spec_from_file_location("cc_contacts_names", str(p))
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)  # type: ignore
                if all(callable(getattr(mod, f, None)) for f in ("same_person", "norm_tokens", "canon")):
                    self._mod, self.origin = mod, "scripts/contacts/names.py"
            except Exception as e:  # pragma: no cover
                eprint("note: could not use scripts/contacts/names.py (%s); using built-in name matching" % e)

    @staticmethod
    def clean(name):
        """Strip LinkedIn-style credentials ('Jane Doe, PhD') and parentheses before comparing."""
        return re.sub(r"\(.*?\)", " ", name or "").split(",")[0].strip()

    def tokens(self, name):
        name = self.clean(name)
        if self._mod:
            toks = self._mod.norm_tokens(name)
            return list(dict.fromkeys(toks + [self._mod.canon(t) for t in toks]))
        return list(dict.fromkeys(_fb_tokens(name) + [_NICK.get(t, t) for t in _fb_tokens(name)]))

    def same(self, a, b):
        a, b = self.clean(a), self.clean(b)
        if self._mod:
            try:
                return self._mod.same_person(a, b)[0] >= self.THRESHOLD
            except Exception:
                return False
        return _fb_same(a, b)

    def index(self, named):
        """named: iterable of (id, [names]) -> (inverted token index {token: {ids}}, {id: [names with >=2 tokens]})."""
        idx, store = {}, {}
        for cid, names in named:
            keep = []
            for n in names:
                toks = self.tokens(n)
                if len(self.clean(n).split()) >= 2 and toks:
                    keep.append(n)
                    for t in toks:
                        idx.setdefault(t, set()).add(cid)
            store[cid] = keep
        return idx, store

    def find(self, names, idx, store):
        """Ids whose names match any of `names`. Both sides need >=2 words; single-word names never match."""
        hits = set()
        for n in names:
            if len(self.clean(n).split()) < 2:
                continue
            cands = set()
            for t in self.tokens(n):
                cands |= idx.get(t, set())
            for cid in cands:
                if cid not in hits and any(self.same(n, other) for other in store[cid]):
                    hits.add(cid)
        return hits


_matcher = None


def name_matcher():
    global _matcher
    if _matcher is None:
        _matcher = NameMatcher()
    return _matcher
