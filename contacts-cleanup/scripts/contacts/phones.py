"""Phone helpers: normalization (phonenumbers), region inference, flags, labels, corporate-range detection."""
import re
from collections import Counter, defaultdict

try:
    import phonenumbers as pn
except ImportError:  # pragma: no cover
    raise SystemExit("The 'phonenumbers' package is missing. Run scripts/setup.sh (it creates the workspace venv), "
                     "then run this script with <workspace>/.venv/bin/python.")

LABEL_RE = re.compile(r"^_\$!<(.*)>!\$_$")
STD_LABELS = {"mobile": "Mobile", "home": "Home", "work": "Work", "other": "Other", "iphone": "iPhone", "main": "Main",
              "homefax": "HomeFax", "workfax": "WorkFax", "otherfax": "OtherFax", "pager": "Pager", "homepage": "HomePage",
              "school": "School", "icloud": "iCloud", "apple watch": "Apple Watch"}


def pretty_label(label):
    """'_$!<Mobile>!$_' -> 'mobile'; custom labels are returned as written."""
    if not label:
        return ""
    m = LABEL_RE.match(label)
    return m.group(1).lower() if m else label


def raw_label(label):
    """Friendly -> Contacts.app raw label ('mobile' -> '_$!<Mobile>!$_'); custom labels pass through."""
    if not label:
        return "_$!<Mobile>!$_"
    if LABEL_RE.match(label):
        return label
    k = label.strip().lower()
    return "_$!<%s>!$_" % STD_LABELS[k] if k in STD_LABELS else label


def digits(s):
    return re.sub(r"\D", "", s or "")


def key10(s):
    """Dedupe key: last 10 digits (whole number if shorter)."""
    return digits(s)[-10:]


def flag(region):
    if not region or len(region) != 2 or not region.isalpha():
        return ""
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in region.upper())


class Parsed:
    __slots__ = ("raw", "new", "region", "valid", "e164", "reason", "ntype")

    def __init__(self, raw):
        self.raw = raw; self.new = raw; self.region = None; self.valid = False; self.e164 = ""; self.reason = ""; self.ntype = None

    @property
    def changed(self):
        return self.new != self.raw


def _try(text, region):
    try:
        n = pn.parse(text, region)
    except pn.NumberParseException:
        return None
    return n


def parse_number(raw, default_region="US", extra_regions=()):
    """Parse a raw phone string. Rules: '00' -> '+'; Russian 8XXXXXXXXXX / 7XXXXXXXXXX -> +7; UK 07XXXXXXXXX -> +44;
    otherwise the default region; then known regions from the user's own numbers. Extensions and invalid numbers are left untouched."""
    p = Parsed(raw)
    s = (raw or "").strip()
    if not s:
        p.reason = "empty"; return p
    if re.search(r"(?:ext\.?|доб\.?|x)\s*\d+\s*$", s, re.I) or re.search(r"[,;#*]", s):
        p.reason = "extension"; return p
    if re.search(r"[A-Za-zА-Яа-я]{3,}", s):
        p.reason = "has letters"; return p
    s2 = "+" + s[2:] if s.startswith("00") else s
    d = digits(s2)
    cands = []
    plus = s2.startswith("+")
    if s2.startswith("+"):
        cands.append(("+" + d, None))
    else:
        if re.fullmatch(r"8\d{10}", d):
            cands.append((d, "RU"))
        elif re.fullmatch(r"7\d{10}", d):
            cands.append(("+" + d, None))
        if re.fullmatch(r"07\d{9}", d):
            cands.append((d, "GB"))
        cands.append((d, default_region))
    def accept(n):
        p.valid = True
        p.region = pn.region_code_for_number(n)
        p.e164 = pn.format_number(n, pn.PhoneNumberFormat.E164)
        p.new = pn.format_number(n, pn.PhoneNumberFormat.INTERNATIONAL)
        try:
            p.ntype = pn.number_type(n)
        except Exception:
            pass
        return p
    for text, reg in cands:
        n = _try(text, reg)
        if n is not None and pn.is_valid_number(n):
            return accept(n)
    if not plus:
        # not valid in the default region: accept a guess only when exactly one of the user's other regions fits
        fits = []
        for r in dict.fromkeys(extra_regions):
            if r != default_region:
                n = _try(d, r)
                if n is not None and pn.is_valid_number(n) and pn.region_code_for_number(n) not in [pn.region_code_for_number(x) for x in fits]:
                    fits.append(n)
        if len(fits) == 1:
            return accept(fits[0])
        if len(fits) > 1:
            p.reason = "ambiguous country"; return p
    p.reason = "not a valid number"
    return p


def infer_region(contacts, forced=None, parse=parse_number):
    """Default region for numbers without '+': --region > the user's own card > most common country code > system locale > US."""
    if forced:
        return forced.upper(), "from --region"
    def regions(nums):
        c = Counter()
        for v in nums:
            if v.strip().startswith(("+", "00")):
                p = parse(v, "US")
                if p.valid and p.region:
                    c[p.region] += 1
        return c
    me = [c for c in contacts if c.get("isMe")]
    if me:
        mc = regions(x["value"] for x in me[0]["phones"])
        if mc:
            top = mc.most_common()
            if len(top) == 1 or top[0][1] > top[1][1]:
                return top[0][0], "from your own contact card"
            allc = regions(x["value"] for c in contacts for x in c["phones"])
            best = max((r for r, n in top if n == top[0][1]), key=lambda r: allc.get(r, 0))
            return best, "from your own contact card (tie broken by your address book)"
    allc = regions(x["value"] for c in contacts for x in c["phones"])
    if allc:
        return allc.most_common(1)[0][0], "most common country code in your address book"
    try:
        import subprocess
        loc = subprocess.run(["defaults", "read", "-g", "AppleLocale"], capture_output=True, text=True).stdout.strip()
        m = re.search(r"_([A-Z]{2})", loc)
        if m:
            return m.group(1), "from the system locale"
    except Exception:
        pass
    return "US", "fallback"


def mask_example(formatted):
    """'+7 900 000-00-07' -> '+7 900 123-4x-xx' (last three digits masked)."""
    out, n = list(formatted), 0
    for i in range(len(out) - 1, -1, -1):
        if out[i].isdigit():
            out[i] = "x"; n += 1
            if n == 3:
                break
    return "".join(out)


def corporate_ranges(entries, min_numbers=8):
    """entries: iterable of (card_id, e164_digits, formatted). Returns {prefix: {"pattern", "ids", "numbers"}} for clusters of
    >= min_numbers distinct numbers sharing all but the last 3 digits (company SIM blocks that may be dead/reassigned)."""
    by = defaultdict(dict)
    for cid, dig, fmt in entries:
        if len(dig) >= 9:
            by[dig[:-3]].setdefault(dig, (cid, fmt))
    out = {}
    for pre, nums in by.items():
        if len(nums) >= min_numbers:
            ex = next(iter(nums.values()))[1]
            out[pre] = {"pattern": mask_example(ex), "numbers": sorted(nums), "ids": sorted({v[0] for v in nums.values()})}
    return out


def phone_summary(p):
    return flag(p.region) if p.region else ""
