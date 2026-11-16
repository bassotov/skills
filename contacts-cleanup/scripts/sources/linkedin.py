#!/usr/bin/env python3
"""LinkedIn Connections.csv -> W/sources/linkedin/people.json   (enrichment: company + job title, sometimes email)

    linkedin.py --workspace W --input <Connections.csv | LinkedIn archive .zip | extracted folder>

How to get the file (about 10 minutes of waiting): linkedin.com > Me > Settings & Privacy > Data privacy > "Get a copy of your data"
> choose the larger archive (connections included) > Request archive > download the zip from the e-mail LinkedIn sends.
Only Connections.csv is read, straight out of the zip in memory (nothing is extracted to disk).

LinkedIn puts a few "Notes:" lines above the real header; the reader finds the header row ("First Name", "Last Name", ...) itself.
There is no "last contact" for LinkedIn: `connected_on` is kept in extra and combine.py treats LinkedIn as an enrichment/weak signal only.
"""
from __future__ import annotations

import argparse
import csv
import glob
import io
import os
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def decode(raw):
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def parse_connected_on(s):
    """'11 Mar 2026' (LinkedIn's format) or ISO -> 'YYYY-MM-DD'; None when unknown."""
    s = (s or "").strip()
    m = re.fullmatch(r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?,?\s+(\d{4})", s)
    if m and m.group(2).lower() in MONTHS:
        return "%s-%02d-%02d" % (m.group(3), MONTHS[m.group(2).lower()], int(m.group(1)))
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s[:10]) if s else None
    return m.group(0) if m else None


def locate(inp):
    """-> bytes of Connections.csv."""
    p = Path(os.path.expanduser(inp)) if inp else None
    if p is None:
        cands = []
        try:
            cands = sorted(glob.glob(os.path.expanduser("~/Downloads/Connections*.csv")) + glob.glob(os.path.expanduser("~/Downloads/*LinkedInDataExport*.zip")), key=os.path.getmtime)
        except OSError:
            pass
        if not cands:
            C.die("Pass --input <Connections.csv | LinkedIn .zip | folder>. (Nothing found in ~/Downloads.)")
        p = Path(cands[-1])
        C.eprint("using %s" % p)
    if p.is_dir():
        hits = [f for f in p.rglob("*") if f.is_file() and f.name.lower() == "connections.csv"]
        if not hits:
            C.die("No Connections.csv inside %s" % p)
        return hits[0].read_bytes(), str(hits[0])
    if p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as z:
            names = [n for n in z.namelist() if n.lower().rsplit("/", 1)[-1] == "connections.csv"]
            if not names:
                C.die("No Connections.csv in %s (it has: %s). Request the larger archive, not the 'fast' one." % (p, ", ".join(z.namelist()[:12])))
            info = z.getinfo(names[0])
            if info.file_size > 200 * 1024 * 1024:
                C.die("Connections.csv in the archive is unexpectedly large; refusing to read it.")
            return z.read(names[0]), "%s!%s" % (p, names[0])
    return p.read_bytes(), str(p)


def parse_rows(text):
    def scan(t):
        rows = list(csv.reader(io.StringIO(t, newline="")))
        for i, r in enumerate(rows):
            cells = [c.strip().lower() for c in r]
            if "first name" in cells and "last name" in cells:
                return i, cells, rows[i + 1:]
        return None

    hit = scan(text)
    if hit:
        return hit
    # fallback: the preamble has unbalanced quotes that swallowed the header -> restart at the first physical line that looks like it
    lines = text.splitlines(keepends=True)
    for n, line in enumerate(lines):
        if line.lstrip("\ufeff").lower().startswith("first name"):
            hit = scan("".join(lines[n:]))
            if hit:
                return n, hit[1], hit[2]
    raise ValueError("header row not found (expected columns 'First Name', 'Last Name', ...)")


def main():
    ap = argparse.ArgumentParser(description="LinkedIn Connections.csv -> sources/linkedin/people.json")
    ap.add_argument("--workspace", "-w", default="~/ContactsCleanup")
    ap.add_argument("--input", "-i", help="Connections.csv, the LinkedIn data-export .zip, or the extracted folder")
    a = ap.parse_args()
    W = C.workspace(a.workspace)
    raw, label = locate(a.input)
    try:
        skipped_lines, header, rows = parse_rows(decode(raw))
    except ValueError as e:
        C.die("ERROR: %s: %s" % (label, e), 5)
    col = {name: i for i, name in enumerate(header)}

    def get(r, *names):
        for n in names:
            i = col.get(n)
            if i is not None and i < len(r) and r[i].strip():
                return r[i].strip()
        return None

    people, no_name = [], 0
    for r in rows:
        if not any(c.strip() for c in r):
            continue
        first, last = get(r, "first name") or "", get(r, "last name") or ""
        raw_name = ("%s %s" % (first, last)).strip()
        if not raw_name:
            no_name += 1  # LinkedIn exports members who hid their name as empty rows
            continue
        clean = re.sub(r"\s+", " ", ("%s %s" % (first, re.split(r",", last)[0])).strip())  # drop ', PhD' style credentials
        url = get(r, "url", "profile url")
        slug = None
        if url:
            m = re.search(r"/in/([^/?#]+)", url)
            slug = m.group(1) if m else None
        key = "linkedin:" + (slug or re.sub(r"\W+", "-", clean.lower()))
        email = C.clean_email(get(r, "email address", "email") or "")
        people.append(C.new_person(
            key, "linkedin", names=[clean] + ([raw_name] if raw_name != clean else []), emails=[email] if email else [],
            last_contact=None, count=None, company=get(r, "company"), position=get(r, "position"), username=slug, url=url,
            connected_on=parse_connected_on(get(r, "connected on"))))
    meta = {"input": label, "preamble_lines_skipped": skipped_lines, "rows": len(people), "empty_name_rows": no_name,
            "with_email": sum(1 for p in people if p["emails"]), "with_company": sum(1 for p in people if p["extra"]["company"]),
            "with_position": sum(1 for p in people if p["extra"]["position"]), "role": "enrichment (no last-contact signal)"}
    out = C.write_people(W, "linkedin", people, meta)
    print("LinkedIn: %d connections (%d with company, %d with position, %d with email; %d preamble rows skipped) -> %s" % (
        len(people), meta["with_company"], meta["with_position"], meta["with_email"], skipped_lines, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
