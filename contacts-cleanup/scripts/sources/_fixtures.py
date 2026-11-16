#!/usr/bin/env python3
"""SYNTHETIC fixtures (no real data) for imessage.py, calls.py, linkedin.py and combine.py.

    python3 _fixtures.py --out /tmp/src-fixture

Creates: chat.db (Messages schema as researched), CallHistory.storedata, Connections.csv (with LinkedIn's "Notes:" preamble)
and contacts-snapshot.json. Phone numbers use the reserved fictional ranges (+44 7700 900xxx, +1 555 555 01xx).
"""
import argparse
import csv
import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

EPOCH = 978307200


def ns(day, hour=12):
    return int((datetime.strptime(day, "%Y-%m-%d").replace(hour=hour, tzinfo=timezone.utc).timestamp() - EPOCH) * 1e9)


def secs(day, hour=12):
    return datetime.strptime(day, "%Y-%m-%d").replace(hour=hour, tzinfo=timezone.utc).timestamp() - EPOCH


def make_chat_db(path):
    con = sqlite3.connect(path)
    con.executescript("""
    CREATE TABLE handle (ROWID INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT, country TEXT, service TEXT, uncanonicalized_id TEXT, person_centric_id TEXT);
    CREATE TABLE chat (ROWID INTEGER PRIMARY KEY AUTOINCREMENT, guid TEXT, style INTEGER, state INTEGER, chat_identifier TEXT, service_name TEXT, room_name TEXT, display_name TEXT);
    CREATE TABLE message (ROWID INTEGER PRIMARY KEY AUTOINCREMENT, guid TEXT, text TEXT, attributedBody BLOB, handle_id INTEGER, service TEXT, date INTEGER, is_from_me INTEGER, item_type INTEGER DEFAULT 0, cache_roomnames TEXT);
    CREATE TABLE chat_handle_join (chat_id INTEGER, handle_id INTEGER);
    CREATE TABLE chat_message_join (chat_id INTEGER, message_id INTEGER, message_date INTEGER);
    """)
    handles = [  # rowid, id, country, service
        (1, "+447700900101", "gb", "iMessage"), (2, "+447700900101", "gb", "SMS"), (3, "harriet@example.com", None, "iMessage"),
        (4, "+447700900102", "gb", "iMessage"), (5, "07700900103", "gb", "SMS"), (6, "88022", "us", "SMS"), (7, "MyBank", None, "SMS"),
        (8, "urn:biz:abc-123", None, "iMessage"), (9, "+15555550104", "us", "iMessage"), (10, "+447700900105", "gb", "iMessage"), (11, "+447700900106", "gb", "iMessage")]
    con.executemany("INSERT INTO handle (ROWID,id,country,service) VALUES (?,?,?,?)", handles)
    # (chat rowid, guid, room_name, [handle ids], [(day, from_me, n)])
    chats = [
        (1, "iMessage;-;+447700900101", None, [1], [("2026-10-01", 0, 3), ("2026-11-10", 1, 4)]),
        (2, "SMS;-;+447700900101", None, [2], [("2026-11-12", 1, 2)]),
        (3, "iMessage;-;harriet@example.com", None, [3], [("2025-02-01", 0, 1)]),
        (4, "iMessage;-;+447700900102", None, [4], [("2026-09-01", 0, 5)]),       # one-way: never replied
        (5, "SMS;-;07700900103", None, [5], [("2024-06-01", 1, 2), ("2024-06-02", 0, 2)]),  # national format, needs country 'gb'
        (6, "SMS;-;88022", None, [6], [("2026-11-14", 0, 6)]),                      # short code
        (7, "SMS;-;MyBank", None, [7], [("2026-11-13", 0, 2)]),                     # alphanumeric sender
        (8, "iMessage;-;urn:biz:abc-123", None, [8], [("2026-11-01", 0, 1)]),       # Messages for Business
        (9, "iMessage;-;+15555550104", None, [9], [("2023-01-01", 1, 1), ("2023-01-02", 0, 1)]),
        (10, "chat123456789", "chat123456789", [1, 4, 9], [("2026-11-14", 0, 20)]),  # group: must be ignored
        (11, "chat987654321", "chat987654321", [10], [("2026-11-14", 0, 5)]),        # group with one remaining member: ignored via room_name
        (12, "iMessage;-;+447700900105", None, [10], [("2021-05-05", 1, 1)]),
    ]
    mid = 0
    for cid, guid, room, hs, msgs in chats:
        con.execute("INSERT INTO chat (ROWID,guid,style,chat_identifier,service_name,room_name) VALUES (?,?,?,?,?,?)", (cid, guid, 43 if room else 45, guid.split(";")[-1], guid.split(";")[0] if ";" in guid else "iMessage", room))
        for h in hs:
            con.execute("INSERT INTO chat_handle_join VALUES (?,?)", (cid, h))
        for day, from_me, n in msgs:
            for i in range(n):
                mid += 1
                d = ns(day, 8 + i % 14)
                con.execute("INSERT INTO message (ROWID,guid,text,handle_id,service,date,is_from_me) VALUES (?,?,?,?,?,?,?)", (mid, "g%d" % mid, "SECRET MESSAGE BODY", 0 if from_me else hs[0], "iMessage", d, from_me))
                con.execute("INSERT INTO chat_message_join VALUES (?,?,?)", (cid, mid, d))
    con.commit()
    con.close()


def make_calls(path):
    con = sqlite3.connect(path)
    con.executescript("""
    CREATE TABLE ZCALLRECORD (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, Z_OPT INTEGER, ZANSWERED INTEGER, ZCALLTYPE INTEGER, ZDISCONNECTED_CAUSE INTEGER,
        ZFACE_TIME_DATA INTEGER, ZNUMBER_AVAILABILITY INTEGER, ZORIGINATED INTEGER, ZREAD INTEGER, ZDATE TIMESTAMP, ZDURATION FLOAT,
        ZADDRESS BLOB, ZDEVICE_ID VARCHAR, ZISO_COUNTRY_CODE VARCHAR, ZLOCATION VARCHAR, ZNAME VARCHAR, ZSERVICE_PROVIDER VARCHAR);
    """)
    rows = [(1, 1, 1, secs("2026-11-02"), 300.0, b"+447700900101", "gb", "Harriet Lowe"), (1, 0, 1, secs("2026-08-02"), 60.0, b"+447700900101", "gb", "Harriet Lowe"),
            (0, 0, 0, secs("2026-10-30"), 0.0, b"+447700900102", "gb", None), (1, 1, 1, secs("2022-03-03"), 1200.0, b"+15555550104", "us", None),
            (1, 1, 1, secs("2026-11-01"), 20.0, b"\xff\xfe\x00", "us", None)]
    for i, (answered, orig, read, d, dur, addr, cc, name) in enumerate(rows, 1):
        con.execute("INSERT INTO ZCALLRECORD (Z_PK,Z_ENT,Z_OPT,ZANSWERED,ZORIGINATED,ZREAD,ZDATE,ZDURATION,ZADDRESS,ZISO_COUNTRY_CODE,ZNAME,ZCALLTYPE) VALUES (?,?,?,?,?,?,?,?,?,?,?,1)", (i, 2, 1, answered, orig, read, d, dur, addr, cc, name))
    con.commit()
    con.close()


NOTES = ('When exporting your connection data, you may notice that some of the email addresses are missing. '
         'You will only see email addresses for connections who have allowed their connections to see or download their email address '
         'using the setting found here: https://www.linkedin.com/psettings/privacy/email.\nSee more at https://www.linkedin.com/help.')


def make_linkedin(path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Notes:"])
        w.writerow([NOTES])
        w.writerow([])
        w.writerow(["First Name", "Last Name", "URL", "Email Address", "Company", "Position", "Connected On"])
        w.writerow(["Harriet", "Lowe", "https://www.linkedin.com/in/harriet-lowe-123", "harriet@example.com", "Initrode Ltd", "Head of Design", "11 Mar 2021"])
        w.writerow(["Sam", "Okafor", "https://www.linkedin.com/in/samokafor", "", "Globex", "VP Engineering", "02 Jan 2019"])
        w.writerow(["Lena", "Komarova", "https://www.linkedin.com/in/lena-b", "", "Hooli", "Product Manager", "30 Nov 2023"])
        w.writerow(["Jane", "Doe, PhD", "https://www.linkedin.com/in/jane-doe-phd", "", "", "Researcher", "05 May 2020"])
        w.writerow(["Priya", "Sharma", "https://www.linkedin.com/in/priya-s", "", "Initech", "", "2020-07-07"])
        w.writerow(["Nobody", "Knows", "https://www.linkedin.com/in/nk", "", "Soylent", "CEO", "01 Feb 2018"])


SNAPSHOT = [
    {"id": "A1:ABPerson", "name": "Harriet Lowe", "first": "Harriet", "last": "Lowe", "org": None, "phones": ["07700 900101"], "emails": ["harriet@example.com"]},
    {"id": "A2:ABPerson", "name": "Ben Okafor", "first": "Ben", "last": "Okafor", "org": "Acme", "phones": ["+65 9000 0002"], "emails": []},
    {"id": "A3:ABPerson", "name": "Zed Nobody", "first": "Zed", "last": "Nobody", "org": None, "phones": ["+44 7700 900199"], "emails": []},
    {"id": "A4:ABPerson", "name": "Marco Rossi", "first": "Marco", "last": "Rossi", "org": None, "phones": ["+44 7700 900102"], "emails": []},
    {"id": "A5:ABPerson", "name": "Lena Komarova", "first": "Lena", "last": "Komarova", "org": None, "phones": ["+7 913 555-00-11"], "emails": []},
    {"id": "A6:ABPerson", "name": "Sam Okafor", "first": "Sam", "last": "Okafor", "org": "Globex", "phones": ["+234 800 000 0001"], "emails": ["sam@globex.example"]},
    {"id": "A7:ABPerson", "name": "Priya Sharma", "first": "Priya", "last": "Sharma", "org": "Initech", "phones": ["+1 555 555 0107"], "emails": []},
    {"id": "A8:ABPerson", "name": "Chen", "first": "Dr", "last": "Chen", "org": None, "phones": ["+1 555 555 0104"], "emails": []},
    {"id": "A9:ABPerson", "name": "Dup Harriet", "first": "Harriet", "last": "L.", "org": None, "phones": ["+44 7700 900101"], "emails": []},
]


def build(out):
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    make_chat_db(out / "chat.db")
    make_calls(out / "CallHistory.storedata")
    make_linkedin(out / "Connections.csv")
    (out / "contacts-snapshot.json").write_text(json.dumps(SNAPSHOT, ensure_ascii=False, indent=1))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    o = build(ap.parse_args().out)
    print("synthetic fixtures written to", o, sorted(p.name for p in o.iterdir()))
