#!/usr/bin/env python3
"""Phone / FaceTime call history -> W/sources/calls/people.json   (BETA: schema from research only, see reference/sources.md)

Reads a COPY of ~/Library/Application Support/CallHistoryDB/CallHistory.storedata (Core Data SQLite, table ZCALLRECORD).
Only number/email, call count, direction, answered flag and dates are read. The file exists only when "Calls from iPhone"
(iPhone: Settings > Phone > Calls on Other Devices) or FaceTime is set up on this Mac, and needs Full Disk Access.

    calls.py --workspace W [--db "~/Library/Application Support/CallHistoryDB/CallHistory.storedata"] [--keep-copy]

Exit codes: 0 ok, 2 not found, 4 permission denied, 5 unexpected schema.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

DEFAULT_DB = "~/Library/Application Support/CallHistoryDB/CallHistory.storedata"


def addr_text(v):
    """ZADDRESS is a BLOB holding the number/email as UTF-8 text (research; unverified on macOS 27)."""
    if v is None:
        return None
    if isinstance(v, bytes):
        try:
            return v.decode("utf-8").strip("\x00 ")
        except UnicodeDecodeError:
            return None
    return str(v)


def main():
    ap = argparse.ArgumentParser(description="Call history -> sources/calls/people.json (beta)")
    ap.add_argument("--workspace", "-w", default="~/ContactsCleanup")
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--keep-copy", action="store_true")
    a = ap.parse_args()
    W = C.workspace(a.workspace)
    src = Path(os.path.expanduser(a.db))
    work = C.source_dir(W, "calls") / "_work"
    if work.exists():
        shutil.rmtree(work)
    try:
        try:
            os.stat(src)
        except PermissionError:
            C.eprint("ERROR: " + C.explain_permission_error(src))
            return 4
        except FileNotFoundError:
            C.eprint("ERROR: %s not found. This file only exists when iPhone calls (or FaceTime) are enabled on this Mac." % src)
            return 2
        try:
            dbcopy = C.copy_sqlite_with_sidecars(src, work, "CallHistory.storedata")
        except PermissionError:
            C.eprint("ERROR: " + C.explain_permission_error(src))
            return 4
        con = C.open_copy_readonly(dbcopy)
        try:
            tabs = C.table_names(con)
            if "ZCALLRECORD" not in tabs:
                C.eprint("ERROR: no ZCALLRECORD table (found: %s)" % sorted(tabs)[:15])
                return 5
            cols = set(C.table_columns(con, "ZCALLRECORD"))
            if not {"ZADDRESS", "ZDATE"} <= cols:
                C.eprint("ERROR: ZCALLRECORD lacks ZADDRESS/ZDATE (found %s)" % sorted(cols))
                return 5
            opt = lambda c, expr: expr if c in cols else "NULL"  # noqa: E731
            rows = con.execute("SELECT ZADDRESS, ZDATE, %s, %s, %s, %s, %s FROM ZCALLRECORD" % (
                opt("ZORIGINATED", "ZORIGINATED"), opt("ZANSWERED", "ZANSWERED"), opt("ZDURATION", "ZDURATION"),
                opt("ZISO_COUNTRY_CODE", "ZISO_COUNTRY_CODE"), opt("ZNAME", "ZNAME"))).fetchall()
        finally:
            con.close()
    except sqlite3.DatabaseError as e:
        C.eprint("ERROR: could not read the database (%s)" % e)
        return 5
    finally:
        if not a.keep_copy and work.exists():
            shutil.rmtree(work, ignore_errors=True)

    agg, skipped = {}, {"undecodable": 0, "short_code": 0, "alnum": 0, "business": 0, "empty": 0}
    for addr, d, orig, ans, dur, cc, name in rows:
        text = addr_text(addr)
        if text is None:
            skipped["undecodable"] += 1
            continue
        kind, key, phone, email = C.classify_address(text, cc)
        if kind in skipped:
            skipped[kind] += 1
            continue
        day = C.iso_day(C.core_data_to_dt(d))
        x = agg.setdefault(key, {"phones": [], "emails": [], "names": [], "n": 0, "out": 0, "answered": 0, "dur": 0.0, "last": None, "first": None, "last_answered": None})
        if phone and phone not in x["phones"]:
            x["phones"].append(phone)
        if email and email not in x["emails"]:
            x["emails"].append(email)
        if name and name not in x["names"]:
            x["names"].append(name)
        x["n"] += 1
        x["out"] += 1 if orig else 0
        x["answered"] += 1 if ans else 0
        x["dur"] += float(dur or 0)
        x["last"] = C.max_day(x["last"], day)
        x["first"] = C.min_day(x["first"], day)
        if ans:
            x["last_answered"] = C.max_day(x["last_answered"], day)
    people = [C.new_person(k, "calls", names=x["names"], phones=x["phones"], emails=x["emails"], last_contact=x["last"], count=x["n"],
                           outgoing=x["out"], answered=x["answered"], total_seconds=round(x["dur"]), first_contact=x["first"],
                           last_answered=x["last_answered"], one_way=(x["out"] == 0 and x["answered"] == 0))
              for k, x in agg.items()]
    people.sort(key=lambda p: p["last_contact"] or "", reverse=True)
    meta = {"records": len(rows), "skipped": skipped, "status": "beta-unverified (schema from research + synthetic fixture)"}
    out = C.write_people(W, "calls", people, meta)
    print("Calls: %d people from %d call records (skipped %s) -> %s" % (len(people), len(rows), skipped, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
