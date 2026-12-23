#!/usr/bin/env python3
"""Every day of a year on GitHub, for a calendar tile.

    python3 github.py ada --year 2026 --out ~/Wrapped/2026/data/github.json
    python3 github.py ada ada-at-work --year 2026 --out …      two accounts, added up

Reads the public profile page, so it needs no key. That page leaves out private work unless the person shows it there.
With GitHub's own `gh` signed in as that person it asks the API instead, which says the same but never changes its layout.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

QUERY = "query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){contributionsCollection(from:$from,to:$to){contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"


def from_api(login: str, year: int) -> dict[str, int] | None:
    if not shutil.which("gh"):
        return None
    asked = subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"login={login}", "-f", f"from={year}-01-01T00:00:00Z", "-f", f"to={year}-12-31T23:59:59Z"],
        capture_output=True, text=True,
    )
    if asked.returncode:
        return None
    user = json.loads(asked.stdout)["data"]["user"]
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"] if user else []
    return {day["date"]: day["contributionCount"] for week in weeks for day in week["contributionDays"]}


def from_page(login: str, year: int) -> dict[str, int]:
    url = f"https://github.com/users/{login}/contributions?from={year}-01-01&to={year}-12-31"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "wrapped-skill"}), timeout=20) as answer:
            page = answer.read().decode()
    except urllib.error.HTTPError as problem:
        sys.exit(f"GitHub has no profile called {login}" if problem.code == 404 else f"GitHub answered {problem.code}")
    except OSError as problem:
        sys.exit(f"github.com cannot be reached from here ({getattr(problem, 'reason', problem)}). Ask them for a screenshot of their profile's calendar, or run this on their own computer")
    # A cell has the date, and a tooltip that points at the cell has the count.
    cells = {}
    for cell in re.findall(r"<td[^>]*data-date[^>]*>", page):
        cells[re.search(r'\bid="([^"]+)"', cell)[1]] = re.search(r'data-date="([^"]+)"', cell)[1]
    days = {}
    for cell, text in re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)<', page):
        if cell in cells:
            count = re.match(r"\s*([\d,]+) contribution", text)
            days[cells[cell]] = int(count[1].replace(",", "")) if count else 0
    if not days:
        sys.exit("GitHub's page looks different now. Sign in with `gh auth login` and run this again")
    return days


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("login", nargs="+")
    ask.add_argument("--year", type=int, default=datetime.date.today().year)
    ask.add_argument("--out", type=Path, required=True)
    options = ask.parse_args()
    days: dict[str, int] = {}
    for login in options.login:
        login = login.strip("@/ ").rsplit("/", 1)[-1]
        if not re.fullmatch(r"[A-Za-z0-9-]+", login):
            sys.exit(f"'{login}' is not a GitHub name")
        found = from_api(login, options.year) or from_page(login, options.year)
        for day, count in found.items():
            days[day] = days.get(day, 0) + count
        print(f"{login}: {sum(found.values()):,} contributions in {options.year}")
    kept = {day: count for day, count in sorted(days.items()) if count and day.startswith(str(options.year))}
    out = options.out.expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"source": f"GitHub, {' and '.join(options.login)}, fetched {datetime.date.today()}", "total": sum(kept.values()), "days": kept}))
    print(f"{out}: {sum(kept.values()):,} on {len(kept)} days. In the tile: \"days\": \"data/{out.name}\"")


if __name__ == "__main__":
    main()
