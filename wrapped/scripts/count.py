#!/usr/bin/env python3
"""Counts any export with a date in it: CSV, TSV or JSON (Goodreads, Letterboxd, Strava, Spotify, Netflix, a bank, a notebook).

    python3 count.py export.csv                                       shows the columns and three rows. Start with this
    python3 count.py export.csv --date "Date Read" --year 2026
    python3 count.py activities.csv --date "Activity Date" --by "Activity Type" --sum Distance
    python3 count.py Streaming_History_Audio_*.json --date ts --by artist --sum minutes --out data/spotify.json

Prints the total, the months, the best day and the top of --by. With --out it writes a file that tiles can name:
days, months, kinds (for blocks), list (the top ten), hours (for a clock), dates (for a days tile).
Everything is read on this computer and nothing is sent anywhere.
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime
import io
import json
import re
import sys
from pathlib import Path

DATES = ("%Y-%m-%d", "%Y/%m/%d", "%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%d %B %Y", "%d.%m.%Y", "%d-%b-%Y", "%d.%m.%y")
DAY_FIRST, MONTH_FIRST = ("%d/%m/%Y", "%d/%m/%y"), ("%m/%d/%Y", "%m/%d/%y")
TIMES = ("", " %H:%M", " %H:%M:%S", " %I:%M %p", " %I:%M:%S %p")


def table(text: str) -> list[dict]:
    """A table with commas, semicolons or tabs, and maybe a few lines of something else before it."""
    csv.field_size_limit(10**8)
    best = (0, 0, [])
    for mark in ",;\t":
        # Whole records, because a review can have line breaks and commas of its own.
        records = [record for record in csv.reader(io.StringIO(text), delimiter=mark) if any(record)]
        width, count = collections.Counter(len(record) for record in records if len(record) > 1).most_common(1)[0] if any(len(r) > 1 for r in records) else (1, 0)
        best = max(best, (count / len(records), width, [record for record in records if len(record) == width]), key=lambda found: found[:2])
    _, width, records = best
    if not records:
        # One column.
        records = [[line] for line in text.splitlines() if line.strip()]
    names: list[str] = []
    for name in records[0]:
        # Strava has Distance twice, in kilometres and then in metres. The first one is the one on its page.
        n = sum(re.sub(r" \(\d+\)$", "", other) == name.strip() for other in names)
        names.append(f"{name.strip()} ({n + 1})" if n else name.strip())
    return [dict(zip(names, record)) for record in records[1:]]


def rows_of(file: Path) -> list[dict]:
    body = file.read_bytes()
    text = body.decode("utf-16" if body[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="replace")
    if not text.strip():
        return []
    if file.suffix.lower() == ".json":
        data = json.loads(text)
        if isinstance(data, dict):
            # The longest list in it is the export.
            data = max((value for value in data.values() if isinstance(value, list)), key=len, default=[])
        rows = [row for row in data if isinstance(row, dict)]
    else:
        rows = table(text)
    for row in rows:
        spotify(row)
    return rows


def spotify(row: dict):
    """Both of Spotify's exports, with names people can guess."""
    ms = row.get("ms_played", row.get("msPlayed"))
    if ms is not None:
        row["minutes"] = int(ms) / 60000
        row["artist"] = row.get("master_metadata_album_artist_name") or row.get("artistName") or row.get("episode_show_name")
        row["track"] = row.get("master_metadata_track_name") or row.get("trackName") or row.get("episode_name")


def when(text, slashes) -> datetime.datetime | None:
    text = re.sub(r"\s+", " ", str(text or "").strip())
    try:
        if re.fullmatch(r"\d{10}(\d{3})?", text):
            return datetime.datetime.fromtimestamp(int(text[:10]))
        if re.match(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d", text):
            text = re.sub(r"\.\d+", "", text).replace(" UTC", "Z").replace("Z", "+00:00")
            moment = datetime.datetime.fromisoformat(re.sub(r" ?([+-]\d\d):?(\d\d)$", r"\1:\2", text))
            # Where this computer is, or an evening counts as the next day.
            return moment.astimezone().replace(tzinfo=None) if moment.tzinfo else moment
    except (ValueError, OverflowError, OSError):
        return None
    text = re.sub(r" ?(UTC|GMT|Z|[+-]\d\d:?\d\d)$", "", text)
    # "Jan 5, 2026, 7:01:12 AM" has a comma before the time.
    text = re.sub(r",? (?=\d{1,2}:\d\d)", " ", text)
    for date in (*DATES, *slashes):
        for time in TIMES:
            try:
                return datetime.datetime.strptime(text, date + time)
            except ValueError:
                continue
    return None


def decimal_of(texts: list[str]) -> tuple[str, str | None]:
    """Whether 1,234 is a thousand or one and a bit: the whole column knows, one number does not."""
    votes, unsure = collections.Counter(), None
    for text in texts:
        marks = re.sub(r"[^.,]", "", text)
        if "." in marks and "," in marks:
            votes[marks[-1]] += 1
        elif len(marks) > 1:
            votes["," if marks[0] == "." else "."] += 1
        elif marks:
            if re.search(r"[.,]\d{3}\D*$", text) and not re.match(r"\D*0[.,]", text):
                unsure = unsure or text
            else:
                votes[marks] += 1
    if votes:
        return votes.most_common(1)[0][0], None
    return ".", unsure


def amount(text, decimal=".") -> float | None:
    if isinstance(text, (int, float)):
        return float(text)
    text = str(text or "").strip()
    if not text:
        return 0.0
    # Lengths of time come out in minutes: 1:32:10, 32:10, 1h 30m.
    if re.fullmatch(r"\d+(:\d\d){1,2}", text):
        parts = [int(part) for part in text.split(":")]
        return parts[0] * 60 + parts[1] + parts[2] / 60 if len(parts) == 3 else parts[0] + parts[1] / 60
    spans = re.findall(r"(\d+(?:[.,]\d+)?)\s*(h|m|s)[a-z]*", text.lower())
    if spans and re.fullmatch(r"(\s*\d+(?:[.,]\d+)?\s*(h|hrs?|hours?|m|mins?|minutes?|s|secs?|seconds?)\s*)+", text.lower()) and (len(spans) > 1 or "h" in text.lower() or "min" in text.lower()):
        return sum(float(value.replace(",", ".")) * {"h": 60, "m": 1, "s": 1 / 60}[unit] for value, unit in spans)
    number = re.search(r"[-\u2212]?\s*[^\d\s.,-]{0,3}\s*(\d[\d.,\s'\u2019]*)", text)
    if not number:
        return None
    plain = re.sub(r"[\s'\u2019]", "", number[1]).rstrip(".,")
    plain = plain.replace("." if decimal == "," else ",", "").replace(",", ".")
    try:
        return float(plain) * (-1 if re.match(r"\D*[-\u2212(]", text) else 1)
    except ValueError:
        return None


def column(rows, wanted):
    names = list(dict.fromkeys(name for row in rows[:200] for name in row if name))
    for name in names:
        if name.lower().strip() == wanted.lower().strip():
            return name
    sys.exit(f"There is no column '{wanted}'. There are: {', '.join(names)}")


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("files", nargs="+", type=Path)
    ask.add_argument("--date", help="the column with the date")
    ask.add_argument("--year", type=int, default=datetime.date.today().year)
    ask.add_argument("--by", help="the column that says what it was, for kinds and the top list")
    ask.add_argument("--sum", help="add this column up instead of counting rows")
    ask.add_argument("--where", action="append", default=[], metavar="COLUMN=TEXT", help="only rows with this text in that column")
    ask.add_argument("--kinds", type=int, default=5, help="how many kinds before the rest is Other (5)")
    ask.add_argument("--day-first", action="store_true", help="31/12/2026")
    ask.add_argument("--month-first", action="store_true", help="12/31/2026")
    ask.add_argument("--decimal", choices=(".", ","), help="the sign before the decimals, when the numbers do not say")
    ask.add_argument("--absolute", action="store_true", help="a bank writes what you spent with a minus. Leave the minus out")
    ask.add_argument("--out", type=Path)
    options = ask.parse_args()

    rows = [row for file in options.files for row in rows_of(file.expanduser())]
    if not rows:
        sys.exit("No rows in there")
    if not options.date:
        print(f"{len(rows):,} rows. Columns: {', '.join(name for name in rows[0] if name)}")
        for row in rows[:3]:
            print(json.dumps({name: value for name, value in row.items() if value not in (None, "")}, ensure_ascii=False)[:400])
        return

    date = column(rows, options.date)
    by = options.by and column(rows, options.by)
    add = options.sum and column(rows, options.sum)
    for rule in options.where:
        name, _, text = rule.partition("=")
        name = column(rows, name)
        rows = [row for row in rows if text.lower() in str(row.get(name) or "").lower()]
    slashes = MONTH_FIRST if options.month_first else DAY_FIRST if options.day_first else ()
    if not slashes:
        both = [match for row in rows if (match := re.match(r"\s*(\d{1,2})/(\d{1,2})/\d{2,4}", str(row.get(date) or "")))]
        if both:
            day, month = any(int(m[1]) > 12 for m in both), any(int(m[2]) > 12 for m in both)
            if day == month:
                sys.exit(f"'{rows[0].get(date)}' can be read two ways. Say --day-first or --month-first")
            slashes = DAY_FIRST if day else MONTH_FIRST

    days, hours, kinds = collections.Counter(), [0.0] * 24, collections.defaultdict(lambda: [0.0] * 12)
    unread, outside, without, unclear = [], 0, 0, []
    decimal, unsure = options.decimal or ".", None
    if add and not options.decimal:
        decimal, unsure = decimal_of([str(row.get(add) or "") for row in rows if not isinstance(row.get(add), (int, float))])
    for row in rows:
        moment = when(row.get(date), slashes)
        if not moment:
            if row.get(date):
                unread.append(row[date])
            else:
                without += 1
            continue
        if moment.year != options.year:
            outside += 1
            continue
        value = amount(row.get(add), decimal) if add else 1
        if value is None:
            unclear.append(row[add])
            continue
        value = abs(value) if options.absolute else value
        days[moment.date().isoformat()] += value
        hours[moment.hour] += value
        if by:
            kinds[str(row.get(by) or "Unknown")][moment.month - 1] += value

    if unread:
        print(f"note: {len(unread)} dates could not be read, such as '{unread[0]}'")
    if without:
        print(f"note: rows without a {date}: {without}")
    if unclear:
        print(f"note: left out {len(unclear)} rows with a {add} that is no number, such as '{unclear[0]}'")
    if unsure:
        print(f"note: '{unsure}' was read as {amount(unsure, decimal):,}. If that is wrong, say --decimal ,")
    if not days:
        sys.exit(f"Nothing in {options.year}. {outside} rows are from other years")
    tidy = lambda value: round(value) if add is None or abs(value) >= 100 else round(value, 1)
    months = [tidy(sum(value for day, value in days.items() if int(day[5:7]) == m)) for m in range(1, 13)]
    ranked = sorted(kinds.items(), key=lambda kind: -sum(kind[1]))
    best = max(days, key=days.get)
    print(f"{options.year}: {tidy(sum(days.values())):,} on {len(days)} days (left out {outside} from other years)")
    print(f"months: {months}")
    print(f"best day: {best} with {tidy(days[best]):,}")
    if any(hours[1:]):
        print(f"best hour: {hours.index(max(hours))}:00")
    for name, values in ranked[:10]:
        print(f"  {tidy(sum(values)):>8,}  {name}")

    if options.out:
        out = options.out.expanduser()
        shown = [{"name": name, "months": [tidy(v) for v in values]} for name, values in ranked[: options.kinds]]
        rest = [sum(values[m] for _, values in ranked[options.kinds :]) for m in range(12)]
        if any(rest):
            # The export can have an Other of its own.
            own = next((kind for kind in shown if kind["name"] == "Other"), None)
            if own:
                shown.remove(own)
                rest = [a + b for a, b in zip(rest, own["months"])]
            shown.append({"name": "Other", "months": [tidy(v) for v in rest]})
        out.parent.mkdir(parents=True, exist_ok=True)
        written = {
            "source": f"{', '.join(file.name for file in options.files)}, counted {datetime.date.today()}",
            "total": tidy(sum(days.values())),
            "days": {day: tidy(value) for day, value in sorted(days.items())},
            "dates": sorted(days),
            "months": months,
            "hours": [tidy(v) for v in hours],
            "kinds": shown,
            "list": [{"name": name, "value": tidy(sum(values))} for name, values in ranked[:10]],
        }
        out.write_text(json.dumps(written, ensure_ascii=False))
        print(f"{out}. In a tile: \"months\": \"data/{out.name}\", and the same for days, dates, hours, kinds and list")


if __name__ == "__main__":
    main()
