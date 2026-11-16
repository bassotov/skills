#!/usr/bin/env python3
"""iMessage + SMS/RCS texting -> W/sources/imessage/people.json   ("who do I actually text")

Reads a COPY of ~/Library/Messages/chat.db. Only handles (phone/email), message counts, directions and dates are read:
the message text / attributedBody columns are never selected. Group chats are ignored (only 1:1 conversations count).

    imessage.py --workspace W [--db ~/Library/Messages/chat.db] [--keep-copy] [--include-short-codes]

Needs Full Disk Access for the app you run it from (Terminal, iTerm, T3 Code, ...) - macOS protects ~/Library/Messages.
Alternative without FDA: copy chat.db (+ chat.db-wal, chat.db-shm) in Finder to the workspace and pass --db <copy>.
(Finder: Go > Go to Folder... > ~/Library/Messages. Finder itself may also need to be allowed; if it is not, use FDA.)

Exit codes: 0 ok, 2 not found/usage, 4 permission denied, 5 unexpected schema.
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

DEFAULT_DB = "~/Library/Messages/chat.db"
NEED_TABLES = {"message", "handle", "chat", "chat_handle_join", "chat_message_join"}


def explain_fda(path):
    return (
        "macOS blocked access to %s.\n"
        "Reading your Messages history needs Full Disk Access (Privacy & Security) for the app you run this from.\n"
        "  1. System Settings > Privacy & Security > Full Disk Access > switch on Terminal / iTerm / T3 Code / Claude (whichever runs the command)\n"
        "  2. Quit and reopen that app, run again. You can switch it off again afterwards.\n"
        "No FDA? Copy chat.db, chat.db-wal and chat.db-shm in Finder (Go > Go to Folder > ~/Library/Messages) into the workspace and use --db.\n"
        "Skipping iMessage is fine: it is an optional signal." % path
    )


def read_people(con, include_short_codes, warnings):
    tabs = C.table_names(con)
    if not NEED_TABLES <= tabs:
        raise SystemExit("ERROR: chat.db is missing tables %s (found %s)" % (sorted(NEED_TABLES - tabs), sorted(tabs)[:15]) + "\n(schema not understood)")
    mcols, hcols, ccols = (set(C.table_columns(con, t)) for t in ("message", "handle", "chat"))
    for t, cols, need in (("message", mcols, {"date", "is_from_me"}), ("handle", hcols, {"id"}), ("chat", ccols, set())):
        if not need <= cols:
            raise SystemExit("ERROR: %s lacks columns %s (found: %s)" % (t, sorted(need - cols), sorted(cols)[:20]))
    room = "AND (c.room_name IS NULL OR c.room_name = '')" if "room_name" in ccols else ""
    if not room:
        warnings.append("chat.room_name missing: group chats with a single remaining member may be counted as 1:1")
    country = "h.country" if "country" in hcols else "NULL"
    hservice = "h.service" if "service" in hcols else "NULL"
    # 1:1 = chat with exactly one handle and no room name. `chat.style` is deliberately NOT used: sources disagree on 43/45.
    sql = """
      SELECT h.id, %s, %s, COUNT(m.ROWID), SUM(CASE WHEN m.is_from_me = 1 THEN 1 ELSE 0 END), MAX(m.date), MIN(m.date)
      FROM chat c
      JOIN chat_handle_join chj ON chj.chat_id = c.ROWID
      JOIN handle h ON h.ROWID = chj.handle_id
      JOIN chat_message_join cmj ON cmj.chat_id = c.ROWID
      JOIN message m ON m.ROWID = cmj.message_id
      WHERE c.ROWID IN (SELECT chat_id FROM chat_handle_join GROUP BY chat_id HAVING COUNT(DISTINCT handle_id) = 1)
        %s
      GROUP BY h.ROWID
    """ % (hservice, country, room)
    rows = con.execute(sql).fetchall()
    n_group = con.execute("SELECT COUNT(*) FROM chat c WHERE c.ROWID IN (SELECT chat_id FROM chat_handle_join GROUP BY chat_id HAVING COUNT(DISTINCT handle_id) > 1) %s" % (
        "OR (c.room_name IS NOT NULL AND c.room_name <> '')" if room else "")).fetchone()[0]
    cov = con.execute("SELECT MIN(date), MAX(date) FROM message WHERE date > 0").fetchone()

    agg, skipped = {}, {"short_code": 0, "business": 0, "alnum": 0, "empty": 0}
    for hid, service, region, n, sent, mx, mn in rows:
        kind, key, phone, email = C.classify_address(hid, region)
        if kind in skipped:
            if kind == "short_code" and include_short_codes:
                key, phone, email = "short:" + C.digits(hid), None, None
            else:
                skipped[kind] += 1
                continue
        a = agg.setdefault(key, {"phones": [], "emails": [], "n": 0, "sent": 0, "max": None, "min": None, "services": [], "raw": []})
        if phone:
            a["phones"].append(phone)
        if email:
            a["emails"].append(email)
        a["n"] += n or 0
        a["sent"] += sent or 0
        a["max"] = max(filter(None, [a["max"], mx]), default=None)
        a["min"] = min(filter(None, [a["min"], mn]), default=None)
        if service and service not in a["services"]:
            a["services"].append(service)
        a["raw"].append(hid)

    people = []
    for key, a in agg.items():
        sent = a["sent"]
        people.append(C.new_person(
            key, "imessage", phones=a["phones"], emails=a["emails"],
            last_contact=C.iso_day(C.core_data_to_dt(a["max"])), count=a["n"],
            sent=sent, received=a["n"] - sent, first_contact=C.iso_day(C.core_data_to_dt(a["min"])),
            one_way=(sent == 0), services=a["services"], handles=a["raw"]))
    people.sort(key=lambda p: p["last_contact"] or "", reverse=True)
    if not people:
        warnings.append("No 1:1 conversations found: chat.db is empty, Messages history was removed, or the schema differs from what this reader expects")
    meta = {"one_to_one_people": len(people), "group_chats_ignored": n_group, "skipped": skipped,
            "coverage_first_message": C.iso_day(C.core_data_to_dt(cov[0])) if cov else None,
            "coverage_last_message": C.iso_day(C.core_data_to_dt(cov[1])) if cov else None,
            "note": "Messages may keep only 30 days / 1 year of history depending on Settings > General > Keep Messages"}
    return people, meta


def main():
    ap = argparse.ArgumentParser(description="iMessage/SMS 1:1 history -> sources/imessage/people.json (counts and dates only)")
    ap.add_argument("--workspace", "-w", default="~/ContactsCleanup")
    ap.add_argument("--db", default=DEFAULT_DB, help="chat.db or a copy of it")
    ap.add_argument("--keep-copy", action="store_true", help="keep the working copy under sources/imessage/_work")
    ap.add_argument("--include-short-codes", action="store_true", help="also list SMS short codes (2FA / marketing senders)")
    a = ap.parse_args()
    W = C.workspace(a.workspace)
    src = Path(os.path.expanduser(a.db))
    work = C.source_dir(W, "imessage") / "_work"
    if work.exists():
        shutil.rmtree(work)
    warnings = []
    try:
        try:
            os.stat(src)
        except PermissionError:
            C.eprint("ERROR: " + explain_fda(src))
            return 4
        except FileNotFoundError:
            C.eprint("ERROR: %s not found" % src)
            return 2
        try:
            dbcopy = C.copy_sqlite_with_sidecars(src, work, "chat.db")
        except PermissionError:
            C.eprint("ERROR: " + explain_fda(src))
            return 4
        except OSError as e:
            if getattr(e, "errno", None) in (1, 13):
                C.eprint("ERROR: " + explain_fda(src))
                return 4
            raise
        con = C.open_copy_readonly(dbcopy)
        try:
            people, meta = read_people(con, a.include_short_codes, warnings)
        finally:
            con.close()
    except sqlite3.DatabaseError as e:
        C.eprint("ERROR: could not read chat.db (%s)" % e)
        return 5
    except SystemExit as e:
        if isinstance(e.code, str):
            C.eprint(e.code)
            return 5
        raise
    finally:
        if not a.keep_copy and work.exists():
            shutil.rmtree(work, ignore_errors=True)
    meta["warnings"] = warnings
    meta["status"] = "schema from research + synthetic fixture; live read needs Full Disk Access"
    out = C.write_people(W, "imessage", people, meta)
    print("iMessage/SMS: %d people you text 1:1 (%d group chats ignored; skipped %s) -> %s" % (len(people), meta["group_chats_ignored"], meta["skipped"], out))
    print("  history covers %s .. %s" % (meta["coverage_first_message"], meta["coverage_last_message"]))
    for w in warnings:
        print("  warning:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
