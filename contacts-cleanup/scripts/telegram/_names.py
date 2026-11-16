"""Name helpers for the Telegram module: transliteration + nickname-canonical matching.

Interface (opaque "keys" so the shared module can be swapped in without touching callers):

    key(name)          -> canonical token list or None  (lowercase Latin, nicknames folded: Sasha -> alexander)
    same(ka, kb)       -> True if two keys are the same person (>=2 tokens, fuzzy surname, either order)
    loose_same(ka, kb) -> weaker: first name + surname initial, or identical single token
    similar_any(ka, kb)-> True if the two keys share ANY similar token (used for "totally different?")
    english(name)      -> Latin-script display name ("Лена Комарова" -> "Lena Komarova")
    english_parts(raw) -> (first, last, org) for a new card (relationship words go to org)
    clean(name)        -> name without emoji/symbols/extra whitespace
    has_cyrillic(s)

Delegates to the shared scripts/contacts/names.py (core_tokens/canon/same_person/english_proposal/translit)
whenever it is importable; USING_SHARED tells you which path is live. The vendored tables below are only a
fallback so this module also works standalone.
TODO(switch): once names.py is considered stable, delete the vendored fallback tables and _fb_* functions.
"""
import difflib
import re
import sys
import unicodedata
from pathlib import Path

# ---------------------------------------------------------------- vendored fallback tables
_TR = dict(zip('абвгдеёжзийклмнопрстуфхцчшщъыьэюя',
               ['a', 'b', 'v', 'g', 'd', 'e', 'e', 'zh', 'z', 'i', 'y', 'k', 'l', 'm', 'n', 'o', 'p', 'r', 's', 't',
                'u', 'f', 'kh', 'ts', 'ch', 'sh', 'shch', '', 'y', '', 'e', 'yu', 'ya']))
_NICK = {
    'nastya': 'anastasia', 'anastasiia': 'anastasia', 'asya': 'anastasia', 'katya': 'ekaterina', 'kate': 'ekaterina',
    'katerina': 'ekaterina', 'sasha': 'alexander', 'sanya': 'alexander', 'shura': 'alexander', 'alex': 'alexander',
    'aleksandr': 'alexander', 'alexandr': 'alexander', 'lena': 'elena', 'dasha': 'daria', 'darya': 'daria',
    'dariya': 'daria', 'masha': 'maria', 'mariia': 'maria', 'pasha': 'pavel', 'dima': 'dmitry', 'dmitriy': 'dmitry',
    'dmitrii': 'dmitry', 'zhenya': 'evgeny', 'zheka': 'evgeny', 'evgeniy': 'evgeny', 'eugene': 'evgeny',
    'evgenii': 'evgeny', 'vova': 'vladimir', 'vlad': 'vladislav', 'kostya': 'konstantin', 'misha': 'mikhail',
    'kirya': 'kirill', 'stas': 'stanislav', 'julia': 'yulia', 'yuliya': 'yulia', 'yulya': 'yulia', 'olya': 'olga',
    'galya': 'galina', 'anya': 'anna', 'natasha': 'natalya', 'natalia': 'natalya', 'nataliya': 'natalya',
    'lesha': 'alexey', 'lyokha': 'alexey', 'alexei': 'alexey', 'aleksey': 'alexey', 'lera': 'valeria',
    'polya': 'polina', 'polinka': 'polina', 'ksyusha': 'ksenia', 'kseniya': 'ksenia', 'ksenya': 'ksenia',
    'xenia': 'ksenia', 'vanya': 'ivan', 'max': 'maxim', 'maksim': 'maxim', 'kolya': 'nikolay', 'nikolai': 'nikolay',
    'vika': 'viktoria', 'victoria': 'viktoria', 'sonya': 'sofia', 'sofya': 'sofia', 'sophie': 'sofia',
    'tanya': 'tatyana', 'tatiana': 'tatyana', 'ilia': 'ilya', 'sergei': 'sergey', 'serezha': 'sergey',
    'seryozha': 'sergey', 'artyom': 'artem', 'tema': 'artem', 'tyoma': 'artem', 'danila': 'daniil', 'danya': 'daniil',
    'liza': 'elizaveta', 'tolya': 'anatoly', 'anatoliy': 'anatoly', 'roma': 'roman', 'romych': 'roman',
    'grisha': 'grigory', 'andrei': 'andrey', 'vitalya': 'vitaliy', 'vitaly': 'vitaliy', 'valery': 'valeriy',
    'yura': 'yuri', 'yuriy': 'yuri', 'yury': 'yuri', 'zhora': 'georgy', 'gosha': 'georgy', 'george': 'georgy',
    'ira': 'irina', 'lyuba': 'lyubov', 'luba': 'lyubov', 'nadya': 'nadezhda', 'nadia': 'nadezhda',
    'vasya': 'vasily', 'vasiliy': 'vasily', 'petya': 'petr', 'peter': 'petr', 'pyotr': 'petr', 'tim': 'timofey',
}

_CYR = re.compile('[Ѐ-ӿ]')


def has_cyrillic(s):
    return bool(_CYR.search(s or ''))


def clean(s):
    """Strip emoji / symbols / zero-width chars; collapse whitespace."""
    s = unicodedata.normalize('NFC', s or '')
    out = []
    for ch in s:
        cat = unicodedata.category(ch)
        if cat[0] == 'S' or cat in ('Cf', 'Co', 'Cn', 'Cs') or ch in '️︎‍':
            out.append(' ')
        else:
            out.append(ch)
    return re.sub(r'\s+', ' ', ''.join(out)).strip(' -_.,;:|/\\')


def _translit_lower(s):
    return ''.join(_TR.get(ch, ch) for ch in (s or '').lower())


def _tokens(name):
    s = _translit_lower(re.sub(r"[^\w\s'-]", ' ', clean(name)))
    s = s.replace("'", '')
    return [t for t in re.split(r'[\s-]+', s) if t]


def _surn(x):
    return re.sub(r'(aya|ya|a|iy|y|i)$', '', x)


def _fb_key(name):
    t = _tokens(name)
    if not t:
        return None
    return [_NICK.get(x, x) for x in t]


def _fb_same(a, b):
    if not a or not b or len(a) < 2 or len(b) < 2:
        return False
    for fa, la in ((a[0], a[-1]), (a[-1], a[0])):
        for fb, lb in ((b[0], b[-1]), (b[-1], b[0])):
            if fa == fb and difflib.SequenceMatcher(None, _surn(la), _surn(lb)).ratio() >= 0.85:
                return True
    return False


# ---------------------------------------------------------------- shared module (sibling) adapter
class Key(list):
    """Canonical token list that also remembers the raw name (the shared same_person() works on raw strings)."""
    raw = ""


def _mk(tokens, raw):
    k = Key(tokens)
    k.raw = raw
    return k


USING_SHARED = None
_shared = None


def _try_shared():
    """Load scripts/contacts/names.py by path (no sys.path games, no clash with other 'names' packages)."""
    global _shared, USING_SHARED
    if USING_SHARED is not None:
        return
    USING_SHARED = False
    p = Path(__file__).resolve().parent.parent / "contacts" / "names.py"
    if not p.exists():
        return
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("cc_shared_names", p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["cc_shared_names"] = mod  # needed by lru_cache / dataclasses inside the module
        spec.loader.exec_module(mod)
        for f in ("core_tokens", "canon", "same_person"):
            if not callable(getattr(mod, f, None)):
                return
        score, _why = mod.same_person("Anna Petrova", "Anna Petrova")
        if not isinstance(score, (int, float)):
            return
        _shared = mod
        USING_SHARED = "scripts/contacts/names.py"
    except Exception:  # a half-written sibling must never break this module
        _shared = None
        USING_SHARED = False


def key(name):
    """Canonical token list (a Key) or None."""
    _try_shared()
    if _shared:
        try:
            toks = [_shared.canon(t) for t in _shared.core_tokens(name or "")]
            return _mk(toks, name or "") if toks else None
        except Exception:
            pass
    t = _fb_key(name)
    return _mk(t, name or "") if t else None


def same(a, b):
    if not a or not b or len(a) < 2 or len(b) < 2:
        return False
    if _shared and getattr(a, "raw", None) and getattr(b, "raw", None):
        try:
            return _shared.same_person(a.raw, b.raw)[0] >= 0.8
        except Exception:
            pass
    return _fb_same(a, b)


def same_name(a_raw, b_raw):
    return same(key(a_raw), key(b_raw))


def loose_same(a, b):
    """Weaker than same(): 'Stas B' ~ 'Stas Belov', or an identical single token."""
    if not a or not b:
        return False
    if same(a, b):
        return True
    if len(a) == 1 and len(b) == 1:
        return a[0] == b[0] and len(a[0]) >= 4
    if len(a) >= 2 and len(b) >= 2 and a[0] == b[0]:
        x, y = a[-1], b[-1]
        if len(x) == 1 and y.startswith(x):
            return True
        if len(y) == 1 and x.startswith(y):
            return True
    return False


def similar_any(a, b):
    """Do two keys have ANYTHING in common? Deliberately permissive (used to decide a name is *totally* different):
    identical token, near-identical token, shared 3-letter prefix (Lika ~ Likusha), or initials (AT ~ Alex Tumanov)."""
    a, b = list(a or []), list(b or [])
    for x in a:
        for y in b:
            if x == y and len(x) >= 2:
                return True
            if len(x) < 3 or len(y) < 3:
                continue
            if x[:3] == y[:3] or difflib.SequenceMatcher(None, _surn(x), _surn(y)).ratio() >= 0.8:
                return True
    for short, other in ((a, b), (b, a)):
        if len(short) == 1 and 2 <= len(short[0]) <= 3 and len(other) >= 2 \
                and short[0] == "".join(t[0] for t in other)[: len(short[0])]:
            return True
    return False


def english(name):
    """Latin-script display form of a name. Cyrillic is transliterated; ALL-CAPS / odd casing is normalised."""
    s = clean(name)
    _try_shared()
    out = []
    for tok in s.split(" "):
        if not tok:
            continue
        if has_cyrillic(tok):
            if _shared:
                tok = _shared.translit(tok)
            else:
                tok = _translit_lower(tok)
                tok = tok[:1].upper() + tok[1:]
        elif tok.isupper() and len(tok) <= 2:
            pass  # initials / acronyms (AT, ID) stay as they are
        elif tok.islower() or tok.isupper() or (tok[0].islower() and any(c.isupper() for c in tok[1:])):
            tok = tok[:1].upper() + tok[1:].lower() if len(tok) > 1 else tok.upper()
        out.append(tok)
    return " ".join(out)


def english_parts(raw):
    """(first, last, org) for a NEW card from a Telegram display name. Uses the shared english_proposal()
    (first-name spellings like Лена -> Lena, relationship words -> org) when available."""
    raw = clean(raw)
    _try_shared()
    if raw and has_cyrillic(raw) and _shared and callable(getattr(_shared, "english_proposal", None)):
        try:
            p = _shared.english_proposal({"name": raw})
            if p and (p.get("first") or p.get("last")):
                tidy = lambda x: " ".join(t[:1].upper() + t[1:] if t.islower() else t for t in (x or "").split())  # noqa: E731
                return tidy(p.get("first")), tidy(p.get("last")), tidy(p.get("org"))
        except Exception:
            pass
    toks = english(raw).split()
    if not toks:
        return "", "", ""
    if len(toks) == 1:
        return toks[0], "", ""
    if len(toks) <= 4:
        return toks[0], " ".join(toks[1:]), ""   # "Maria Del Carmen" -> Maria | Del Carmen
    return toks[0], toks[1], ""
