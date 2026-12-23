#!/usr/bin/env python3
"""Looks at the page in a browser nobody sees.

    python3 shoot.py check ~/Wrapped/2026     does everything fit, from a small phone to a desktop? Writes check/*.png
    python3 shoot.py share ~/Wrapped/2026     site/og.jpg, and share/ with a poster, a card per tile and a carousel PDF
    python3 shoot.py looks ~/Wrapped/2026     looks.png, for when the person cannot open looks.html
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from chrome import Tab

# name, width, dark
SIZES = [("desktop", 1100, False), ("desktop-dark", 1100, True), ("phone", 390, False), ("phone-dark", 390, True), ("small-phone", 320, False)]


def check(folder: Path, page: str) -> int:
    found = 0
    with Tab() as tab:
        for name, width, dark in SIZES:
            tab.open(f"{page}?still&check", width, 900, 1.5, dark)
            report = json.loads(tab.run("document.getElementById('check').textContent"))
            tab.picture(folder / "check" / f"{name}.png", whole=True)
            print(f"{name} ({width}px): {'fits' if not report['found'] else ''}")
            for problem in report["found"]:
                print(f"  - {problem}")
            found += len(report["found"])
        # And once as people see it, with everything moving, every month picked in turn.
        tab.open(page, 1100, 900)
        tab.run(
            """(async () => {
              const wait = (ms) => new Promise((done) => setTimeout(done, ms));
              const keys = document.querySelector(".keys");
              for (const key of keys ? ["Home", ...Array(11).fill("ArrowRight"), "Escape"] : []) {
                keys.dispatchEvent(new KeyboardEvent("keydown", { key }));
                await wait(40);
              }
              for (const chart of document.querySelectorAll(".chart, .chart *")) {
                const { left, top, width, height } = chart.getBoundingClientRect();
                const at = { clientX: left + width / 2, clientY: top + height / 2, pointerType: "mouse", bubbles: true };
                for (const type of ["pointerenter", "pointermove", "pointerleave"]) chart.dispatchEvent(new PointerEvent(type, at));
              }
              await wait(300);
            })()"""
        )
        for error in tab.errors:
            print(f"  - an error while pointing at things: {error}")
        found += len(tab.errors)
    print(f"Look at them: {folder / 'check'}")
    return min(found, 1)


def left_out(name: str, tab: Tab):
    missing = tab.run("document.documentElement.dataset.missing")
    if missing:
        print(f"note: no room on the {name} for tile {missing}. Choose fewer, or flatter ones")


def share(folder: Path, page: str) -> int:
    out = folder / "share"
    data = json.loads((folder / "wrapped.json").read_text(encoding="utf-8"))
    tiles = [tile for section in data["sections"] for tile in section["tiles"]]
    dark = (data.get("share") or {}).get("dark", False)
    # Cards of tiles that are gone.
    for old in out.glob("[0-9][0-9]-*.png"):
        old.unlink()
    with Tab() as tab:
        tab.open(f"{page}?card=og", 864, 454, 1200 / 864, dark)
        tab.picture(folder / "site" / "og.jpg", size=(864, 453.6))
        left_out("og", tab)
        tab.open(f"{page}?card=poster", 864, 1080, 1.25, dark)
        tab.picture(out / "poster.png")
        left_out("poster", tab)
        # As wide as a phone, so every tile is large enough to read in a feed.
        for i, name in enumerate(["title", *(tile["kind"] for tile in tiles)]):
            tab.open(f"{page}?card={i or 'title'}", 432, 540, 2.5, dark)
            tab.picture(out / f"{i:02d}-{name}.png")
        tab.open(f"{page}?card=all", 432, 540, 1, dark)
        tab.pdf(out / "carousel.pdf", 432, 540)
    print(f"{folder / 'site' / 'og.jpg'}   1200x630, what a link to the page shows")
    print(f"{out / 'poster.png'}   1080x1350, the board in one picture")
    print(f"{out}/00-title.png …   1080x1350, a card for each of the {len(tiles)} tiles")
    print(f"{out / 'carousel.pdf'}   all cards, for a LinkedIn document post")
    return 0


def looks(folder: Path, page: str) -> int:
    with Tab() as tab:
        tab.open((folder / "looks.html").as_uri() + "?still", 1360, 900, 1)
        print(tab.picture(folder / "looks.png", whole=True))
    return 0


def main() -> int:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("what", choices=("check", "share", "looks"))
    ask.add_argument("folder", type=Path)
    options = ask.parse_args()
    folder = options.folder.expanduser().resolve()
    file = folder / ("looks.html" if options.what == "looks" else "site/index.html")
    if not file.exists():
        ask.error(f"{file} is not there yet. Run build.py first")
    return {"check": check, "share": share, "looks": looks}[options.what](folder, file.as_uri())


if __name__ == "__main__":
    raise SystemExit(main())
