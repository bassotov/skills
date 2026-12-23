#!/usr/bin/env python3
"""wrapped.json in, one HTML file out that opens anywhere.

    python3 build.py ~/Wrapped/2026            site/index.html
    python3 build.py ~/Wrapped/2026 --looks    looks.html: the board's first tiles in every look, to choose from

Checks the data first and says what is wrong in words. Python 3.9+, nothing to install.
"""

from __future__ import annotations

import argparse
import datetime
import html
import json
import re
import sys
import urllib.error
from pathlib import Path

import looks
import registry

APP = Path(__file__).resolve().parent.parent / "app"
CREDIT = "https://barbash.in/wrapped-skill"
ICONS = "https://cdn.jsdelivr.net/npm/simple-icons@13/icons/{}.svg"
ICONS_NEW = "https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/{}.svg"

# What the page itself says. "strings" in wrapped.json changes any of it, or translates it into more languages.
STRINGS = {
    "month": "Month",
    "in_month": "{unit} in {month}",
    "at_hour": "{unit} around {hour}",
    "nothing": "nothing",
    "not": "not",
    "each": "each one is {n} {unit}",
    "each_up": "one above is {n} {unit}",
    "each_down": "one below is {n} {unit}",
    "bead_week": "each bead is a week",
    "credit": "Made with /wrapped",
}
TRANSLATED = {
    "ru": {"month": "Месяц", "in_month": "{unit} за {month}", "at_hour": "{unit} около {hour}", "nothing": "ничего", "not": "а не", "each": "один знак — это {n} {unit}", "each_up": "сверху один знак — это {n} {unit}", "each_down": "снизу — {n} {unit}", "bead_week": "одна бусина — это неделя", "credit": "Сделано с /wrapped"},
    "de": {"month": "Monat", "in_month": "{unit} im {month}", "at_hour": "{unit} gegen {hour}", "nothing": "nichts", "not": "nicht", "each": "eins steht für {n} {unit}", "each_up": "oben steht eins für {n} {unit}", "each_down": "unten eins für {n} {unit}", "bead_week": "eine Perle ist eine Woche", "credit": "Gemacht mit /wrapped"},
    "fr": {"month": "Mois", "in_month": "{unit} en {month}", "at_hour": "{unit} vers {hour}", "nothing": "rien", "not": "et non", "each": "un signe vaut {n} {unit}", "each_up": "en haut, un signe vaut {n} {unit}", "each_down": "en bas, {n} {unit}", "bead_week": "une perle vaut une semaine", "credit": "Fait avec /wrapped"},
    "es": {"month": "Mes", "in_month": "{unit} en {month}", "at_hour": "{unit} sobre las {hour}", "nothing": "nada", "not": "no", "each": "cada uno son {n} {unit}", "each_up": "arriba, cada uno son {n} {unit}", "each_down": "abajo, {n} {unit}", "bead_week": "cada cuenta es una semana", "credit": "Hecho con /wrapped"},
}

# kind: (what it must have, what it may have). "a|b" is one of the two.
COMMON = {
    "kind", "number", "text", "prefix", "suffix", "decimals", "words", "unit", "unit_one", "month_words", "logo", "logo_svg",
    "wide", "tall", "link", "list", "note", "exact", "source",
}
KINDS = {
    "calendar": ({"days"}, {"steps", "until"}),
    "bars": ({"months|bars"}, {"highlight"}),
    "stacks": ({"months"}, {"highlight"}),
    "blocks": ({"kinds"}, set()),
    "climb": ({"months|days|totals"}, set()),
    "crowd": ({"top"}, {"columns"}),
    "things": (set(), {"count", "from", "icon", "highlight"}),
    "years": ({"age", "passport"}, set()),
    "days": (set(), {"dates", "icon", "until"}),
    "streak": (set(), {"count"}),
    "record": (set(), {"grooves", "label_top", "label_bottom"}),
    "barbell": (set(), {"weight", "lifts"}),
    "versus": ({"up", "down", "items"}, set()),
    "before_after": ({"before", "after"}, set()),
    "shelf": ({"books"}, set()),
    "stamps": ({"places"}, set()),
    "clock": ({"hours"}, {"highlight"}),
    "list": ({"list"}, set()),
    "custom": ({"svg"}, set()),
}
PAGE = {
    "year", "label", "until", "name", "title", "lede", "description", "lang", "url", "look", "years", "links", "footnote", "credit",
    "noindex", "strings", "sections", "share",
}
# As tall as they are wide. Beside a flat one they leave it half empty.
SQUARE = {"record", "clock"}
# These look right across the page. The others are drawn for one column.
ALWAYS_WIDE = {"calendar", "blocks", "days", "versus"}
CAN_BE_WIDE = {"bars", "stacks", "climb", "crowd", "things", "streak", "list", "shelf", "stamps", "before_after"}
ICON_NAMES = {"person", "heart", "dot", "square", "star", "book", "cup", "ticket", "drop"}


class Problems:
    def __init__(self):
        self.errors, self.notes = [], []

    def error(self, where, what):
        self.errors.append(f"{where}: {what}")

    def note(self, what):
        if what not in self.notes:
            self.notes.append(what)

    def stop(self):
        if self.errors:
            sys.exit("wrapped.json needs fixing:\n" + "\n".join(f"  - {error}" for error in self.errors))


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_day(text) -> bool:
    try:
        return isinstance(text, str) and len(text) == 10 and bool(datetime.date.fromisoformat(text))
    except ValueError:
        return False


def check_months(values, where, problems):
    if not isinstance(values, list) or len(values) != 12:
        problems.error(where, "needs 12 values from January to December, null for a month you know nothing about")
    elif any(value is not None and (not is_number(value) or value < 0) for value in values):
        problems.error(where, "has something that is not a number or null")
    elif not any(values):
        problems.error(where, "is all zeros, so there is nothing to draw. Leave the tile out")
    else:
        return True


def check_days(days, where, year, problems):
    if not isinstance(days, dict) or not days:
        problems.error(where, 'needs days like {"2026-01-31": 4}')
        return False
    wrong = [day for day, value in days.items() if not is_day(day) or not is_number(value)]
    if wrong:
        problems.error(where, f"has a day that is not a date with a number: {wrong[0]}")
        return False
    outside = sum(not day.startswith(str(year)) for day in days)
    if outside == len(days):
        problems.error(where, f"has no day in {year}")
        return False
    if outside:
        problems.note(f"{where}: {outside} days are not in {year} and are not drawn")
    return True


def total(tile, year, until):
    """The number of a tile, when it is only the sum of what is drawn."""
    last = tile.get("until") or until or f"{year}-12-31"
    if "months" in tile:
        return sum(value or 0 for value in tile["months"])
    if tile["kind"] in ("calendar", "climb") and "days" in tile:
        return sum(value for day, value in tile["days"].items() if f"{year}-01-01" <= day <= last)
    if "totals" in tile:
        return tile["totals"][max(tile["totals"])]
    if "kinds" in tile:
        return sum(value or 0 for kind in tile["kinds"] for value in kind["months"])
    for name in ("dates", "books", "places"):
        if name in tile:
            return len(tile[name])
    return tile.get("count", tile.get("weight"))


def own_names(folder: Path, what: str) -> set[str]:
    """Drawn for this board, in own.js beside wrapped.json: pictures.name = (t, box) => … and ICONS.name = "m…" """
    file = folder / "own.js"
    return set(re.findall(rf"^{what}\.(\w+)\s*=", file.read_text(encoding="utf-8"), re.M)) if file.exists() else set()


def check_tile(tile, where, page, folder, problems):
    kind = tile.get("kind")
    own = own_names(folder, "pictures")
    if kind not in KINDS and kind not in own:
        problems.error(where, f"no picture called '{kind}'. There are {', '.join([*KINDS, *own])}. Or draw it: reference/own-tiles.md")
        return
    where = f"{where} ({kind})"
    # One of our own takes whatever it likes, and only it knows what that means.
    must, may = (set(), set(tile)) if kind in own else KINDS[kind]
    # Long data can lie in a file of its own, as the scripts write it.
    for name in ("days", "months", "totals", "dates", "kinds", "books", "places", "hours", "list", "bars", "svg"):
        value = tile.get(name)
        if isinstance(value, str) and re.search(r"\.(json|svg)$", value):
            file = folder / value
            if not file.exists():
                problems.error(where, f"{value} is not in {folder}")
                return
            body = file.read_text(encoding="utf-8")
            tile[name] = body if name == "svg" else json.loads(body)
            # The scripts write everything they counted. The tile takes the part it is named after.
            if isinstance(tile[name], dict) and name in tile[name]:
                tile[name] = tile[name][name]
    for need in must:
        if not any(tile.get(name) not in (None, [], {}, "") for name in need.split("|")):
            problems.error(where, f"needs {need.replace('|', ' or ')}")
            return
    unknown = set(tile) - COMMON - may - {name for need in must for name in need.split("|")}
    if unknown:
        problems.error(where, f"does not know {', '.join(sorted(unknown))}")

    year = page["year"]
    good = True
    if tile.get("until") is not None and not (is_day(tile["until"]) and tile["until"].startswith(str(year))):
        problems.error(where, f"until is a day in {year}, like {year}-06-30")
        return
    for name, need in (("books", "title"), ("places", "name"), ("items", "name"), ("lifts", "name"), ("kinds", "name")):
        if kind not in own and name in tile and not all(isinstance(one, dict) and one.get(need) for one in tile[name]):
            problems.error(where, f"everything in {name} needs a {need}")
            return
    if "months" in tile and kind not in own:
        good = check_months(tile["months"], f"{where} months", problems)
    if "days" in tile and kind != "days" and kind not in own:
        good = check_days(tile["days"], f"{where} days", year, problems)
    if "totals" in tile and kind not in own:
        good = isinstance(tile["totals"], dict) and len(tile["totals"]) > 1 and all(is_day(day) and is_number(v) for day, v in tile["totals"].items())
        if not good:
            problems.error(where, 'totals needs two or more days like {"2026-01-31": 1200}, each with the total by then')
    if kind == "blocks":
        for k in tile["kinds"]:
            good = check_months(k.get("months"), f"{where} {k.get('name', 'kind')}", problems) and bool(good)
        if len(tile["kinds"]) > 6:
            problems.error(where, "has more than 6 kinds, and nobody can tell that many greys apart. Put the small ones in 'Other'")
    if kind == "days":
        wrong = [day for day in tile.get("dates", []) if not is_day(day)]
        if wrong:
            problems.error(where, f"{wrong[0]} is not a date like 2026-01-31")
        if "dates" not in tile and "number" not in tile:
            until = datetime.date.fromisoformat(tile.get("until") or page.get("until") or f"{year}-12-31")
            tile["number"] = (until - datetime.date(year, 1, 1)).days + 1
        if "dates" in tile:
            tile["dates"] = sorted({day for day in tile["dates"] if day.startswith(str(year))})
    if kind == "clock" and (len(tile["hours"]) != 24 or not any(tile["hours"])):
        problems.error(where, "needs 24 values, from midnight")
    if kind == "crowd" and not (is_number(tile["top"]) and 0 < tile["top"] <= 50):
        problems.error(where, "top is a per cent, more than 0 and at most 50")
    elif kind == "crowd":
        if 100 / tile["top"] > 2000:
            problems.note(f"{where}: drawn as one in 2,000, more people than that would be dust")
        tile.setdefault("number", tile["top"])
        tile.setdefault("prefix", "Top ")
        tile.setdefault("suffix", "%")
    if kind == "years":
        tile.setdefault("number", round(abs(tile["passport"] - tile["age"]), 1))
    if kind == "record":
        for name in ("label_top", "label_bottom"):
            if len(tile.get(name, "")) > (13 if name == "label_top" else 17):
                problems.error(where, f"{name} '{tile[name]}' is too long for a record. Up to {13 if name == 'label_top' else 17} letters")
    if kind == "barbell":
        tile.setdefault("unit", "lb" if "lb" in tile.get("suffix", "") else "kg")
        tile.setdefault("suffix", f" {tile['unit']}")
        if tile["unit"] not in ("kg", "lb"):
            problems.error(where, "unit is kg or lb")
        weight, (bar, plates) = tile.get("weight", tile.get("number", 0)), (45, (45, 25, 10, 5, 2.5)) if tile["unit"] == "lb" else (20, (20, 10, 5, 2.5, 1.25))
        side = max(0, (weight - bar) / 2)
        for plate in plates:
            side -= side // plate * plate
        if side > 0.01 or weight < bar:
            drawn = f"{weight - 2 * side:g} {tile['unit']}" if weight >= bar else "an empty bar"
            problems.note(f"{where}: {weight:g} is no weight a bar of {bar} can have with plates on both sides. It is drawn as {drawn}")
    if kind == "versus" and not 2 <= len(tile["items"]) <= 6:
        problems.error(where, "takes 2 to 6 items")
    if kind == "before_after":
        piles = len(tile["before"].get("piles", [])) + len(tile["after"].get("piles", []))
        if not 2 <= piles <= 7 or not tile["before"].get("piles") or not tile["after"].get("piles"):
            problems.error(where, "before and after each need piles, up to 7 together")
    if kind == "bars" and "bars" in tile and not all(is_number(bar.get("value")) and bar.get("label") for bar in tile["bars"]):
        problems.error(where, "every bar needs a label and a value")
    icons = ICON_NAMES | own_names(folder, "ICONS")
    if kind not in own and "icon" in tile and tile["icon"] not in icons:
        problems.error(where, f"no icon called '{tile['icon']}'. There are {', '.join(sorted(icons))}. Or draw it: ICONS.name in own.js")
    for row in tile.get("list", []):
        if not row.get("name"):
            problems.error(where, "every row of the list needs a name")

    if not good:
        return
    if "number" not in tile and "text" not in tile:
        try:
            number = total(tile, year, page.get("until"))
        except (TypeError, ValueError, KeyError, AttributeError):
            # One of our own, with data only it can read.
            number = None
        if number is None:
            problems.error(where, "needs a number (or text, for a tile that says a name)")
            return
        tile["number"] = round(number, 2)
    if "decimals" in tile and tile["decimals"] not in range(7):
        problems.error(where, "decimals is a whole number from 0 to 6")
    if "number" in tile and not is_number(tile["number"]):
        problems.error(where, f"number is {tile['number']!r}. Signs go into prefix and suffix, words into text")
        return
    if kind in ("things", "streak") and not tile.get("count", tile.get("number", 0)) >= 1:
        problems.error(where, "needs a count of at least 1")
    if kind == "things" and tile.get("from", 0) > tile.get("count", tile.get("number", 0)):
        problems.error(where, "from is more than there are now. Draw a loss with bars or climb")
    if not tile.get("words"):
        problems.error(where, "needs words: what the number counts, in a few words")
    elif len(tile["words"]) > (70 if tile.get("wide") else 44):
        problems.note(f"{where}: '{tile['words']}' is long. A tile says one thing")
    if any(tile.get(name) is not None for name in ("months", "kinds", "days", "totals")) and "unit" not in tile:
        tile["unit"] = tile.get("words", "")
        problems.note(f"{where}: no unit, so a month reads '{tile['unit']} in March'. Check that this is a sentence")
    if tile.get("exact", True) not in (True, False, "total"):
        problems.error(where, 'exact is true, false, or "total" when only the sum is known exactly')
    if str(tile.get("prefix", "")).startswith("~"):
        problems.error(where, 'the page writes the ~ itself. Say "exact": false')
    if not tile.get("source"):
        problems.note(f"{where}: no source. Write down where the number is from")


def lay_out(section, where, problems):
    """No holes in the grid: a tile left alone in its row goes across."""
    for tile in section["tiles"]:
        if tile["kind"] in ALWAYS_WIDE:
            tile["wide"] = True
        if tile["kind"] == "barbell" and "tall" not in tile and tile.get("lifts"):
            tile["tall"] = sum(not t.get("wide") and t["kind"] not in ALWAYS_WIDE for t in section["tiles"]) >= 3
    row = [tile for tile in section["tiles"] if not tile.get("wide") and not tile.get("tall")]
    for a, b in zip(row[::2], row[1::2]):
        if (a["kind"] in SQUARE) != (b["kind"] in SQUARE):
            problems.note(f"{where}: '{a.get('words')}' and '{b.get('words')}' share a row, and one is much taller. A record or a clock sits best beside another of them, or a large crowd")
    cells = sum(0 if tile.get("wide") else 2 if tile.get("tall") else 1 for tile in section["tiles"])
    if cells % 2 == 0:
        return
    for tile in reversed(section["tiles"]):
        if not tile.get("wide") and tile["kind"] in CAN_BE_WIDE and "wide" not in tile:
            tile["wide"] = True
            problems.note(f"{where}: an odd number of narrow tiles, so '{tile.get('words')}' goes across")
            return
    problems.note(f"{where}: an odd number of narrow tiles leaves a hole. Add one, take one away, or move one to another section")


NO_LOGO = "no logo called '{}' on simpleicons.org. The tile goes without, or give it a logo_svg"


def mark(svg):
    return {"box": re.search(r'viewBox="([^"]+)"', svg)[1], "d": re.search(r'\bd="([^"]+)"', svg)[1]}


def another_way(slug, cache, marks, problems):
    try:
        svg = registry.logo(slug, cache)
    except (OSError, ValueError, KeyError):
        problems.note(f"could not get the logo of {slug}. Build again online")
        return
    if svg:
        marks.append(mark(svg))
    else:
        problems.note(NO_LOGO.format(slug))


def logos(tile, cache, problems):
    marks = [tile["logo_svg"]] if isinstance(tile.get("logo_svg"), dict) else []
    names = tile.get("logo") or []
    for name in [names] if isinstance(names, str) else names:
        slug = re.sub(r"[^a-z0-9]", "", name.lower())
        for url in (ICONS, ICONS_NEW):
            try:
                svg = looks.fetch(url.format(slug), cache).decode()
                marks.append(mark(svg))
                break
            except urllib.error.HTTPError as problem:
                if problem.code != 404:
                    another_way(slug, cache, marks, problems)
                    break
            except (OSError, TypeError):
                another_way(slug, cache, marks, problems)
                break
        else:
            problems.note(NO_LOGO.format(slug))
    if marks:
        tile["marks"] = marks


def spelled(number, lang):
    """1,234.5 as the readers of the page write it."""
    text = f"{number or 0:,}"
    if lang.split("-")[0] in ("en", "ja", "zh", "ko", "th", "he"):
        return text
    thousands = "." if lang.split("-")[0] in ("de", "es", "it", "pt", "nl", "tr", "id", "da") else "\u00a0"
    return text.replace(",", "|").replace(".", ",").replace("|", thousands)


def sentences(page):
    """The board in words: for readers without scripts, search engines and AI."""
    for section in page["sections"]:
        for tile in section["tiles"]:
            number = tile.get("number")
            about = "~" if tile.get("exact") is False else ""
            shown = tile.get("text") or f"{about}{tile.get('prefix', '')}{spelled(number, page['lang'])}{tile.get('suffix', '')}"
            rows = "; ".join(
                f"{row['name']}{' ' + str(row.get('text') or row.get('value')) if row.get('text') or row.get('value') is not None else ''}"
                for row in tile.get("list", [])
            )
            named = ", ".join(item.get("title") or item.get("name") for item in tile.get("books", tile.get("places", [])))
            yield f"{shown} {tile['words']}" + "".join(f": {more}" for more in (rows, named) if more)


def load(folder: Path) -> tuple[dict, Problems]:
    problems = Problems()
    file = folder / "wrapped.json"
    if not file.exists():
        sys.exit(f"There is no wrapped.json in {folder}. Copy one from the examples of this skill to begin")
    try:
        page = json.loads(file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as problem:
        sys.exit(f"wrapped.json is not JSON: {problem}")
    for name in ("year", "name", "title", "sections"):
        if not page.get(name):
            problems.error("the page", f"needs {name}")
    if set(page) - PAGE:
        problems.error("the page", f"does not know {', '.join(sorted(set(page) - PAGE))}")
    if not isinstance(page.get("year"), int):
        problems.error("the page", "year is a number, like 2026")
    if page.get("until") and not is_day(page["until"]):
        problems.error("the page", "until is a date like 2026-12-22")
    problems.stop()
    if page.get("until") and not page["until"].startswith(str(page["year"])):
        # The year is over.
        del page["until"]
    page.setdefault("lang", "en-GB")
    language = page["lang"].split("-")[0]
    page["strings"] = {**STRINGS, **TRANSLATED.get(language, {}), **page.get("strings", {})}
    if language != "en" and language not in TRANSLATED:
        left = [name for name in STRINGS if page["strings"][name] == STRINGS[name]]
        if left:
            problems.note(f"the page still says these in English. Translate them in strings: {json.dumps({name: STRINGS[name] for name in left})}")
    credit = page.get("credit", True)
    page["credit"] = CREDIT if credit is True else credit or ""
    n = 0
    for section in page["sections"]:
        name = section.get("name") or "a section without a name"
        if not section.get("tiles"):
            problems.error(name, "has no tiles")
            continue
        for tile in section["tiles"]:
            n += 1
            check_tile(tile, f"tile {n}", page, folder, problems)
    problems.stop()
    for section in page["sections"]:
        lay_out(section, section.get("name") or "a section", problems)
    return page, problems


def build(folder: Path, every_look=False) -> tuple[Path, Problems]:
    page, problems = load(folder)
    cache = folder / ".cache"
    for section in page["sections"]:
        for tile in section["tiles"]:
            logos(tile, cache, problems)

    look = page.get("look", "ember")
    look = dict(looks.LOOKS[look]) if isinstance(look, str) and look in looks.LOOKS else look
    if isinstance(look, str):
        sys.exit(f"There is no look called '{look}'. There are {', '.join(looks.LOOKS)}")
    if "from" in look:
        look = {**looks.LOOKS[look["from"]], **look}

    letters = {ord(c) for c in json.dumps(page, ensure_ascii=False)} | {ord(c) for c in "0123456789.,~–−ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"}
    if page["lang"].split("-")[0] in ("ru", "uk", "bg", "sr", "be"):
        letters |= set(range(0x410, 0x450))
    chosen = [{"id": "", **look}]
    if every_look:
        chosen = [{"id": name, **all_} for name, all_ in looks.LOOKS.items()]
        if isinstance(page.get("look"), dict):
            # What was mixed so far, to compare with.
            chosen.insert(0, {**look, "id": "yours", "about": "as it is in wrapped.json"})
    css, done = [], {}
    for one in chosen:
        try:
            day, night = looks.colours(one, problems.notes)
            variables, faces = looks.typography(one, letters, folder, cache, problems.notes, done, page["name"])
        except (ValueError, KeyError) as problem:
            sys.exit(f"the look: {problem}")
        here = f'[data-look="{one["id"]}"]' if every_look else ":root"
        theme = one.get("theme", "auto")
        css.append(f"{faces}{here}{{{variables};{night if theme == 'dark' else day}}}")
        if theme == "auto":
            css.append(f"@media (prefers-color-scheme:dark){{{here}{{{night}}}}}")
    page["hand"] = look.get("hand", "Caveat") is not None

    shown = {key: value for key, value in page.items() if key not in ("look", "noindex")}
    if every_look:
        shown["looks"] = [{"id": one["id"], "about": one["about"]} for one in chosen]
    # Where a number is from is between the two of you. It does not go on the page.
    shown["sections"] = [{**s, "tiles": [{k: v for k, v in t.items() if k not in ("source", "logo", "logo_svg")} for t in s["tiles"]]} for s in page["sections"]]

    title = html.escape(f"{page['title']} | {page['name']}")
    about = html.escape(page.get("description") or page.get("lede") or f"{page['name']}, {page['year']}")
    url = page.get("url", "").rstrip("/")
    accent = look.get("accent", "#ff6900").replace("#", "%23")
    out = folder / ("looks.html" if every_look else "site/index.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    image = ""
    if url and not every_look:
        image = f'<meta property="og:url" content="{html.escape(url)}/"><link rel="canonical" href="{html.escape(url)}/"><meta property="og:image" content="{html.escape(url)}/og.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">'
    own_css = (folder / "own.css").read_text(encoding="utf-8") if (folder / "own.css").exists() else ""
    day_paper = re.search(r"--paper:(#\w+)", css[0])[1]
    head = f"""<!doctype html>
<html lang="{html.escape(page['lang'])}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{about}">
<meta name="author" content="{html.escape(page['name'])}">
<meta property="og:type" content="article"><meta property="og:title" content="{title}"><meta property="og:description" content="{about}">{image}
{'<meta name="robots" content="noindex">' if page.get("noindex") else ""}
<meta name="theme-color" content="{day_paper}">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Ccircle cx='16' cy='16' r='13' fill='{accent}'/%3E%3C/svg%3E">
<style>
{"".join(css)}
{(APP / 'board.css').read_text(encoding='utf-8')}{own_css}</style>
</head>
"""
    words = "".join(f"<li>{html.escape(sentence)}</li>" for sentence in sentences(page))
    plain = f"<noscript><main class=\"column\"><h1>{html.escape(page['title'])}</h1><p class=\"lede\">{html.escape(page.get('lede', ''))}</p><ul>{words}</ul></main></noscript>"
    # "</script" in the data would end the script.
    body = json.dumps(shown, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    script = "\n".join(file.read_text(encoding="utf-8") for file in (APP / "board.js", APP / "pictures.js", folder / "own.js") if file.exists())
    out.write_text(
        f'{head}<body>\n<div class="page">{plain}</div>\n<script type="application/json" id="wrapped">{body}</script>\n<script type="module">\n{script}\nbegin();\n</script>\n</body>\n</html>\n',
        encoding="utf-8",
    )
    return out, problems


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("folder", type=Path, help="where wrapped.json is")
    ask.add_argument("--looks", action="store_true", help="write looks.html instead")
    options = ask.parse_args()
    folder = options.folder.expanduser().resolve()
    out, problems = build(folder, options.looks)
    for note in problems.notes:
        print(f"note: {note}")
    print(f"{out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
