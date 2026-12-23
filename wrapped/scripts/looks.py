"""Colours and typefaces. A look is a paper, an accent and a pair of typefaces, and wrapped.json can mix its own."""

from __future__ import annotations

import base64
import hashlib
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import registry

FONTS = Path(__file__).resolve().parent.parent / "app" / "fonts"
# Google sends woff2 only to browsers it knows.
BROWSER = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"

# paper, ink, mid (quiet text), line, wash (tiles): by day and by night. Never pure white on pure black.
PAPERS = {
    "warm": (("#fcfbf8", "#1c1a17", "#6f6a62", "#e6e2da", "#f1eee7"), ("#1a1815", "#f3efe7", "#a39c90", "#35312b", "#28251f")),
    "white": (("#fefefd", "#17181a", "#67696e", "#e5e6e8", "#f0f1f3"), ("#161719", "#f0f1f2", "#9b9ea4", "#303236", "#232528")),
    "cool": (("#f8fafc", "#151a21", "#606a77", "#dfe5ec", "#e9eff5"), ("#12161c", "#eaf0f6", "#939dab", "#2b333d", "#1e252e")),
    "sage": (("#f9fbf6", "#182019", "#606b60", "#dfe6da", "#eaf0e4"), ("#141a15", "#ebf2ea", "#97a396", "#2d372e", "#1f2820")),
    "blush": (("#fdf9f8", "#231719", "#756568", "#eddfe0", "#f6e9e9"), ("#1c1516", "#f6ecec", "#a99699", "#3a2d2f", "#2a2021")),
    "sand": (("#faf6ec", "#211c12", "#6f664f", "#e6ddc6", "#f1e9d4"), ("#1b1810", "#f4eddc", "#a89e86", "#383224", "#29241a")),
}

# title: (family, weight, size, tracking of the title, tracking of numbers); text: (family, regular, medium, size)
TYPES = {
    "uncut": {"title": ("Uncut Sans", 500, 1, "-0.03em", "-0.04em"), "text": ("Uncut Sans", 400, 500, 1)},
    "inter": {"title": ("Inter", 600, 0.97, "-0.035em", "-0.045em"), "text": ("Inter", 400, 500, 0.97)},
    "editorial": {"title": ("Instrument Serif", 400, 1.2, "-0.015em", "-0.02em"), "text": ("Geist", 400, 500, 1)},
    "poster": {"title": ("Bricolage Grotesque", 800, 1, "-0.035em", "-0.045em"), "text": ("Hanken Grotesk", 400, 500, 1.03)},
    "storybook": {"title": ("Averia Serif Libre", 700, 1, "-0.02em", "-0.02em"), "text": ("Uncut Sans", 400, 500, 1)},
    "bookish": {"title": ("Fraunces", 500, 1, "-0.03em", "-0.035em"), "text": ("Hanken Grotesk", 400, 500, 1.03)},
    "novel": {"title": ("Literata", 600, 0.97, "-0.03em", "-0.04em"), "text": ("Golos Text", 400, 500, 0.98)},
    "round": {"title": ("Nunito", 800, 1.02, "-0.025em", "-0.03em"), "text": ("Nunito", 500, 700, 1.03)},
    "mono": {"title": ("JetBrains Mono", 500, 0.86, "-0.05em", "-0.06em"), "text": ("JetBrains Mono", 400, 500, 0.9)},
}

LOOKS = {
    "ember": {"paper": "warm", "accent": "#ff6900", "type": "uncut", "about": "warm paper, orange, Uncut Sans"},
    "gazette": {"paper": "white", "accent": "#d92d20", "type": "editorial", "about": "white, red, Instrument Serif"},
    "meadow": {"paper": "sage", "accent": "#1f8a4c", "type": "storybook", "about": "sage, green, Averia Serif"},
    "pool": {"paper": "cool", "accent": "#1668ff", "type": "inter", "about": "cool white, blue, Inter"},
    "gig": {"paper": "sand", "accent": "#7a3ff2", "type": "poster", "about": "sand, violet, Bricolage Grotesque"},
    "sorbet": {"paper": "blush", "accent": "#f0407c", "type": "round", "about": "blush, pink, Nunito"},
    "library": {"paper": "sand", "accent": "#b5482a", "type": "bookish", "about": "sand, brick, Fraunces"},
    "console": {"paper": "sage", "accent": "#8ee04e", "type": "mono", "theme": "dark", "about": "always dark, lime, JetBrains Mono"},
}

# ---------------------------------------------------------------- colour


def rgb(colour: str) -> tuple[float, float, float]:
    colour = colour.lstrip("#")
    if len(colour) == 3:
        colour = "".join(c * 2 for c in colour)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", colour):
        raise ValueError(f"'{colour}' is not a colour like #ff6900")
    return tuple(int(colour[i : i + 2], 16) / 255 for i in (0, 2, 4))


def to_hex(channels) -> str:
    return "#" + "".join(f"{round(max(0, min(1, c)) * 255):02x}" for c in channels)


def linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def gamma(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * max(c, 0) ** (1 / 2.4) - 0.055


def oklab(colour: str):
    r, g, b = (linear(c) for c in rgb(colour))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    )


def from_oklab(L: float, a: float, b: float) -> str:
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return to_hex(
        gamma(c)
        for c in (
            4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
        )
    )


def mix(a: str, b: str, share: float) -> str:
    """`share` of a, the rest b."""
    return from_oklab(*(x * share + y * (1 - share) for x, y in zip(oklab(a), oklab(b))))


def contrast(a: str, b: str) -> float:
    def light(colour):
        r, g, b = (linear(c) for c in rgb(colour))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def readable(colour: str, ground: str, least: float, darker: bool) -> str:
    """The same colour, as much darker or lighter as it takes to be seen on `ground`."""
    L, a, b = oklab(colour)
    while contrast(colour, ground) < least and 0.05 < L < 0.98:
        L += -0.01 if darker else 0.01
        colour = from_oklab(L, a, b)
    return colour


def papers(paper) -> tuple:
    """A paper by name, or {"paper": "#…", "ink": "#…"} (and the same with "dark_" for the night)."""
    if isinstance(paper, str):
        if paper not in PAPERS:
            raise ValueError(f"no paper called '{paper}'. There are {', '.join(PAPERS)}, or {{\"paper\": \"#…\", \"ink\": \"#…\"}}")
        return PAPERS[paper]
    ground, ink = paper["paper"], paper["ink"]
    if oklab(ground)[0] < oklab(ink)[0]:
        # They gave a night. The day is the same the other way round.
        day, night = (mix(ink, "#ffffff", 0.4), mix(ground, "#000000", 0.95)), (ground, ink)
    else:
        day = (ground, ink)
        night = (paper.get("dark_paper", mix(ink, "#000000", 0.9)), paper.get("dark_ink", mix(ground, "#ffffff", 0.6)))
    return tuple(
        (ground, ink, readable(mix(ink, ground, 0.6), ground, 4.6, is_day), mix(ink, ground, 0.1), mix(ink, ground, 0.055))
        for (ground, ink), is_day in ((day, True), (night, False))
    )


def colours(look: dict, notes: list[str]) -> str:
    """The CSS variables of a look, by day and by night."""
    css = []
    for (paper, ink, mid, line, wash), is_day in zip(papers(look.get("paper", "warm")), (True, False)):
        wanted = look.get("accent", "#ff6900") if is_day else look.get("accent_dark", look.get("accent", "#ff6900"))
        tile = mix(wash, paper, 0.6)
        # Shapes, not text, so the eye needs less than the 4.5 of a letter.
        accent = readable(wanted, tile, 2.55 if is_day else 4, is_day)
        shown = look.get("theme", "auto") != ("dark" if is_day else "light")
        if shown and accent.lower() != wanted.lower() and (is_day or contrast(wanted, tile) < 2.55):
            notes.append(f"{wanted} is hard to see on this paper {'by day' if is_day else 'at night'}, so it became {accent}")
        on = max(("#1c1a17", "#ffffff"), key=lambda text: contrast(text, accent))
        values = dict(paper=paper, ink=ink, mid=mid, line=line, wash=wash, accent=accent, grain="0.5" if is_day else "0.18")
        css.append("".join(f"--{name}:{value};" for name, value in values.items()) + f"--on-accent:{on};color-scheme:{'light' if is_day else 'dark'}")
    return css


# ---------------------------------------------------------------- typefaces


# Hosts that did not answer, with what went wrong. Asking each again for every file would take minutes.
SILENT: dict[str, OSError] = {}


def fetch(url: str, cache: Path) -> bytes:
    """From the workspace if it is there, so a second build needs no network."""
    kept = cache / hashlib.sha256(url.encode()).hexdigest()[:20]
    if kept.exists():
        return kept.read_bytes()
    host = urllib.parse.urlsplit(url).netloc
    if host in SILENT:
        raise SILENT[host]
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": BROWSER}), timeout=20) as answer:
            body = answer.read()
    except urllib.error.HTTPError:
        raise
    except OSError as problem:
        SILENT[host] = problem
        raise
    cache.mkdir(parents=True, exist_ok=True)
    kept.write_bytes(body)
    return body


def face(family: str, weight, body: bytes, kind="woff2", extra="") -> str:
    data = base64.b64encode(body).decode()
    return f"@font-face{{font-family:'{family}';font-weight:{weight};font-display:block;src:url(data:font/{kind};base64,{data}) format('{kind}');{extra}}}"


def covers(unicode_range: str, text: set[int]) -> bool:
    for part in unicode_range.split(","):
        ends = part.strip().upper().removeprefix("U+").split("-")
        if any(int(ends[0].replace("?", "0"), 16) <= c <= int(ends[-1].replace("?", "F"), 16) for c in text):
            return True
    return False


def google(family: str, weights: set[int], text: set[int], cache: Path) -> tuple[list[str], set[int]]:
    """Only the parts of a typeface that hold the letters on the page, and the letters none of them has."""
    url = "https://fonts.googleapis.com/css2?family=" + urllib.parse.quote_plus(family) + ":wght@" + ";".join(map(str, sorted(weights)))
    files: dict[str, bytes] = {}
    try:
        css = fetch(url, cache).decode()
    except OSError as problem:
        # Google says 400 to a typeface or a weight it does not have. Anything else means it cannot be reached from here.
        if isinstance(problem, urllib.error.HTTPError) and problem.code == 400:
            raise
        try:
            css, files = registry.typeface(family, weights, cache)
        except (OSError, ValueError, KeyError):
            raise problem from None
    faces: dict[tuple, list] = {}
    without = {c for c in text if chr(c).isalpha()}
    for block in re.findall(r"@font-face\s*{(.*?)}", css, re.S):
        value = lambda name: (re.search(rf"{name}:\s*([^;]+)", block) or [None, ""])[1].strip()
        letters = value("unicode-range")
        if letters and not covers(letters, text):
            continue
        without = {c for c in without if letters and not covers(letters, {c})}
        # A variable typeface is one file for all weights.
        faces.setdefault((re.search(r"url\(([^)]+)\)", block)[1], letters), []).append(int(value("font-weight")))
    if not faces:
        raise ValueError(f"'{family}' has none of the letters on this page")
    return [
        face(family, f"{min(w)} {max(w)}" if len(w) > 1 else w[0], files.get(src) or fetch(src, cache), extra=f"unicode-range:{letters};" if letters else "")
        for (src, letters), w in faces.items()
    ], without


def typeface(spec, root: Path) -> tuple[dict, list[str]]:
    """A pair by name, or your own: {"title": "Google Family" or "file.woff2", "text": …, "title_weight": 700}."""
    if isinstance(spec, str):
        if spec not in TYPES:
            raise ValueError(f"no typefaces called '{spec}'. There are {', '.join(TYPES)}, or {{\"title\": \"…\", \"text\": \"…\"}}")
        return TYPES[spec], {}
    files = {}

    def family(name):
        if re.search(r"\.(woff2|woff|ttf|otf)$", name):
            files[Path(name).stem] = root / name
            return Path(name).stem
        return name

    text = family(spec.get("text", spec.get("title")))
    title = family(spec.get("title", text))
    weight = spec.get("text_weight", 400)
    return {
        "title": (title, spec.get("title_weight", 500), spec.get("title_size", 1), "-0.025em", "-0.035em"),
        "text": (text, weight, spec.get("text_medium", min(weight + 100, 900)), spec.get("text_size", 1)),
    }, files


UNCUT = {400: "UncutSans-Regular.woff2", 500: "UncutSans-Medium.woff2"}
FALLBACK = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif"


def typography(look: dict, text: set[int], root: Path, cache: Path, warn: list[str], done: dict, name: str) -> tuple[str, str]:
    """The variables of a look's typefaces, and the @font-face rules it needs that are not in `done` yet."""
    pair, files = typeface(look.get("type", "uncut"), root)
    title, weight, size, tracking, figures = pair["title"]
    body, regular, medium, scale = pair["text"]
    hand = look.get("hand", "Caveat")
    wanted: dict[str, set[int]] = {}
    wanted.setdefault(title, set()).add(weight)
    wanted.setdefault(body, set()).update({regular, medium})
    if hand:
        wanted.setdefault(hand, set()).add(look.get("hand_weight", 500))
    rules = []

    def missed(family, letters):
        if letters:
            sample = "".join(map(chr, sorted(letters)[:8]))
            other = "novel, inter, round and mono have Cyrillic" if any(0x400 <= c < 0x530 for c in letters) else "look for one on fonts.google.com, where you can filter by language"
            warn.append(f"{family} has no {sample}, so those come from the system and will not match. Take another typeface: {other}")

    for family, weights in wanted.items():
        missing = weights - done.setdefault(family, set())
        if not missing:
            continue
        try:
            if family in files:
                kind = {"ttf": "truetype", "otf": "opentype"}.get(files[family].suffix[1:], files[family].suffix[1:])
                rules.append(face(family, "100 900", files[family].read_bytes()).replace("format('woff2')", f"format('{kind}')"))
            elif family == "Uncut Sans":
                missed(family, {c for c in text if c >= 0x250 and chr(c).isalpha()})
                rules += [face(family, w, (FONTS / UNCUT[w]).read_bytes()) for w in sorted(missing & set(UNCUT))]
            else:
                # The name on top is all that is written by hand.
                made, without = google(family, missing, {ord(c) for c in name} if family == hand and family not in (title, body) else text, cache)
                rules += made
                missed(family, without)
            done[family] |= missing
        except (OSError, ValueError) as problem:
            warn.append(f"could not get the typeface {family} ({problem}), so the page uses the system's. Check its name on fonts.google.com, or build again online")
    serif = "Georgia,serif" if pair is TYPES["editorial"] else FALLBACK
    variables = (
        f"--title-font:'{title}',{serif};--title-weight:{weight};--title-scale:{size};--title-track:{tracking};--figure-track:{figures};"
        f"--text-font:'{body}',{FALLBACK};--text-scale:{scale};"
        f"--hand-font:'{hand or body}',cursive;--hand-weight:{look.get('hand_weight', 500)}"
    )
    return variables, "".join(rules)
