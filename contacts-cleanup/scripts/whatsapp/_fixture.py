#!/usr/bin/env python3
"""Build a SYNTHETIC WhatsApp data set (no real data) to test read.py / build.py end to end.

    python3 _fixture.py --out /tmp/wa-fixture

Creates under --out:
    mac/Group Containers/group.net.whatsapp.WhatsApp.shared/   ChatStorage.sqlite (+ -wal holding the newest rows),
                                                               ContactsV2.sqlite, Media/Profile/*.jpg|.thumb
    backups/<udid>/                                            an UNENCRYPTED iPhone backup (Manifest.db, hashed files)
    backups/<udid-enc>/                                        an ENCRYPTED-looking backup (read.py must refuse politely)
    contacts-snapshot.json                                     a fake Contacts.app export to match against

The ChatStorage schema mirrors what research reported for WhatsApp iOS / Mac Catalyst (Core Data, Z-prefixed tables,
timestamps = seconds since 2001-01-01). Column names of ZWACHATSESSION / ZWAMESSAGE / ZWAPROFILEPUSHNAME /
ZWAGROUPMEMBER come from forensic write-ups; ZWAADDRESSBOOKCONTACT columns other than ZWHATSAPPID / ZABOUTTEXT are guesses.
"""
import argparse
import base64
import hashlib
import json
import plistlib
import shutil
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path

EPOCH = 978307200
# not a decodable picture, but starts with the JPEG magic (FF D8 FF) which is all read.py checks
JPEG = base64.b64decode("/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA=")
DOMAIN = "AppDomainGroup-group.net.whatsapp.WhatsApp.shared"


def cd(day, hour=12):
    """'2026-11-01' -> Core Data seconds."""
    d = datetime.strptime(day, "%Y-%m-%d").replace(hour=hour, tzinfo=timezone.utc)
    return d.timestamp() - EPOCH


# (jid, ZPARTNERNAME, session type, first message day, last message day, message count, push name)
SESSIONS = [
    ("447700900101@s.whatsapp.net", "Harriet Lowe", 0, "2025-01-05", "2026-11-01", 40, "Hattie"),
    ("447700900102@s.whatsapp.net", "+44 7700 900102", 0, "2026-08-02", "2026-10-20", 33, "Marco R"),
    ("79120000003@s.whatsapp.net", "+7 912 000-00-03", 0, "2026-03-01", "2026-04-02", 9, "Лена Комарова"),
    ("15555550104@s.whatsapp.net", "Dr Chen", 0, "2023-12-01", "2024-03-10", 4, "Chen"),
    ("447700900105@s.whatsapp.net", "+44 7700 900105", 0, "2022-01-01", "2022-01-01", 2, None),
    ("120363000000000001@g.us", "Book club", 1, "2025-06-01", "2026-11-10", 50, None),
    ("status@broadcast", "Status", 3, "2026-11-01", "2026-11-01", 3, None),
    ("236000000000001@lid", "~Sam Okafor", 0, "2026-07-01", "2026-09-30", 15, "Sam Okafor"),
    ("447700900109@s.whatsapp.net", "Benjamin Okafor", 0, "2024-02-01", "2026-06-15", 21, "Ben"),
    ("447700900110@s.whatsapp.net", "+44 7700 900110", 0, None, None, 0, "No Messages"),
    ("447700900111:7@s.whatsapp.net", "+44 7700 900111", 0, "2026-10-01", "2026-10-02", 3, "Device Suffix"),
    ("120363000000000002@newsletter", "Some Channel", 0, "2026-10-01", "2026-10-02", 2, None),
]


def make_chatstorage(path):
    con = sqlite3.connect(path)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA wal_autocheckpoint=0")
    con.executescript(
        """
        CREATE TABLE ZWACHATSESSION (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, Z_OPT INTEGER, ZARCHIVED INTEGER, ZMESSAGECOUNTER INTEGER,
            ZPIN INTEGER, ZSESSIONTYPE INTEGER, ZUNREADCOUNT INTEGER, ZGROUPINFO INTEGER, ZLASTMESSAGE INTEGER,
            ZCREATIONDATE TIMESTAMP, ZLASTMESSAGEDATE TIMESTAMP, ZCONTACTJID VARCHAR, ZLASTMESSAGETEXT VARCHAR, ZPARTNERNAME VARCHAR);
        CREATE TABLE ZWAMESSAGE (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, Z_OPT INTEGER, ZCHATSESSION INTEGER, ZGROUPMEMBER INTEGER,
            ZISFROMME INTEGER, ZMESSAGETYPE INTEGER, ZMESSAGESTATUS INTEGER, ZMEDIAITEM INTEGER,
            ZMESSAGEDATE TIMESTAMP, ZSENTDATE TIMESTAMP, ZFROMJID VARCHAR, ZTOJID VARCHAR, ZPUSHNAME VARCHAR, ZSTANZAID VARCHAR, ZTEXT VARCHAR);
        CREATE TABLE ZWAPROFILEPUSHNAME (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, Z_OPT INTEGER, ZJID VARCHAR, ZPUSHNAME VARCHAR);
        CREATE TABLE ZWAGROUPMEMBER (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, Z_OPT INTEGER, ZCHATSESSION INTEGER, ZISADMIN INTEGER,
            ZMEMBERJID VARCHAR, ZCONTACTNAME VARCHAR);
        CREATE TABLE ZWAPROFILEPICTUREITEM (Z_PK INTEGER PRIMARY KEY, ZJID VARCHAR, ZPATH VARCHAR);
        CREATE TABLE Z_PRIMARYKEY (Z_ENT INTEGER PRIMARY KEY, Z_NAME VARCHAR, Z_SUPER INTEGER, Z_MAX INTEGER);
        """
    )
    mid = 0
    for pk, (jid, pname, stype, first, last, n, push) in enumerate(SESSIONS, start=1):
        # the newest message of the very first chat is written LAST, after the "checkpoint boundary" (see main()),
        # so it only exists in the -wal file: proves that read.py copies and reads the WAL.
        con.execute("INSERT INTO ZWACHATSESSION (Z_PK,Z_ENT,Z_OPT,ZSESSIONTYPE,ZMESSAGECOUNTER,ZCONTACTJID,ZPARTNERNAME,ZLASTMESSAGEDATE,ZLASTMESSAGETEXT) VALUES (?,?,?,?,?,?,?,?,?)",
                    (pk, 8, 1, stype, n, jid, pname, cd(last) if last else None, "SECRET MESSAGE BODY must never leave the db" if n else None))
        if push:
            con.execute("INSERT INTO ZWAPROFILEPUSHNAME (Z_ENT,Z_OPT,ZJID,ZPUSHNAME) VALUES (10,1,?,?)", (jid, push))
        if n:
            f, l = datetime.strptime(first, "%Y-%m-%d"), datetime.strptime(last, "%Y-%m-%d")
            span = (l - f).days
            for i in range(n):
                day = (f.fromordinal(f.toordinal() + (span * i // max(1, n - 1)))).strftime("%Y-%m-%d")
                mid += 1
                con.execute("INSERT INTO ZWAMESSAGE (Z_PK,Z_ENT,Z_OPT,ZCHATSESSION,ZISFROMME,ZMESSAGETYPE,ZMESSAGEDATE,ZFROMJID,ZTEXT) VALUES (?,?,?,?,?,?,?,?,?)",
                            (mid, 9, 1, pk, i % 2, 0, cd(day, 9 + i % 10), jid, "SECRET MESSAGE BODY"))
    con.execute("INSERT INTO ZWAGROUPMEMBER (Z_ENT,Z_OPT,ZCHATSESSION,ZISADMIN,ZMEMBERJID,ZCONTACTNAME) VALUES (12,1,6,0,'447700900101@s.whatsapp.net','Harriet Lowe')")
    con.commit()
    return con, mid


def make_contacts_v2(path):
    con = sqlite3.connect(path)
    con.executescript(
        """
        CREATE TABLE ZWAADDRESSBOOKCONTACT (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, Z_OPT INTEGER, ZABOUTTEXT VARCHAR, ZFULLNAME VARCHAR,
            ZGIVENNAME VARCHAR, ZPHONENUMBER VARCHAR, ZWHATSAPPID VARCHAR, ZIDENTIFIER VARCHAR);
        """
    )
    rows = [("Hey there! I am using WhatsApp.", "Harriet Lowe", "Harriet", "+44 7700 900101", "447700900101@s.whatsapp.net"),
            ("Busy", "Benjamin Okafor", "Benjamin", "+44 7700 900109", "447700900109@s.whatsapp.net"),
            ("At the gym", "Dr Chen", "Dr", "+1 555 555 0104", "15555550104@s.whatsapp.net")]
    for t, full, given, ph, wid in rows:
        con.execute("INSERT INTO ZWAADDRESSBOOKCONTACT (Z_ENT,Z_OPT,ZABOUTTEXT,ZFULLNAME,ZGIVENNAME,ZPHONENUMBER,ZWHATSAPPID) VALUES (3,1,?,?,?,?,?)", (t, full, given, ph, wid))
    con.commit()
    con.close()


PROFILE_FILES = ["447700900101-1700000000.jpg", "447700900101-1700000000.thumb", "447700900101-1650000000.jpg",
                 "447700900102-1710000000.jpg", "447700900109-1710000009.thumb", "120363000000000001-1500000000-1710000001.jpg",
                 "Photo.jpg", "not-a-photo-447700900105-1.jpg"]


def make_profile(dirpath):
    dirpath.mkdir(parents=True, exist_ok=True)
    for name in PROFILE_FILES:
        (dirpath / name).write_bytes(JPEG if not name.startswith("not-a-photo") else b"nope")


def make_backup(root, udid, chat_files, encrypted=False):
    """chat_files: {relativePath: Path of real file}. Builds a minimal Finder-style backup folder."""
    bk = root / udid
    bk.mkdir(parents=True, exist_ok=True)
    (bk / "Info.plist").write_bytes(plistlib.dumps({"Device Name": "Synthetic iPhone", "Product Type": "iPhone15,2",
                                                    "Last Backup Date": datetime(2026, 11, 14, 9, 0, 0), "Unique Identifier": udid}))
    (bk / "Manifest.plist").write_bytes(plistlib.dumps({"IsEncrypted": encrypted, "Version": "10.0"}))
    if encrypted:
        (bk / "Manifest.db").write_bytes(b"\x8a\x13not-a-sqlite-file-" * 50)
        return bk
    db = sqlite3.connect(bk / "Manifest.db")
    db.execute("CREATE TABLE Files (fileID TEXT PRIMARY KEY, domain TEXT, relativePath TEXT, flags INTEGER, file BLOB)")
    for rel, src in chat_files.items():
        fid = hashlib.sha1(("%s-%s" % (DOMAIN, rel)).encode()).hexdigest()
        (bk / fid[:2]).mkdir(exist_ok=True)
        shutil.copy2(src, bk / fid[:2] / fid)
        db.execute("INSERT INTO Files VALUES (?,?,?,1,NULL)", (fid, DOMAIN, rel))
    db.execute("INSERT INTO Files VALUES (?,?,?,1,NULL)", ("ab" * 20, "CameraRollDomain", "Media/DCIM/100APPLE/IMG_0001.JPG"))
    db.commit()
    db.close()
    return bk


SNAPSHOT = [
    {"id": "A1:ABPerson", "name": "Harriet Lowe", "first": "Harriet", "last": "Lowe", "org": None, "phones": ["07700 900101"], "emails": ["harriet@example.com"], "has_image": False},
    {"id": "A2:ABPerson", "name": "Ben Okafor", "first": "Ben", "last": "Okafor", "org": "Acme", "phones": ["+65 9000 0002"], "emails": [], "has_image": True},
    {"id": "A3:ABPerson", "name": "Zed Nobody", "first": "Zed", "last": "Nobody", "org": None, "phones": ["+44 7700 900199"], "emails": [], "has_image": False},
    {"id": "A4:ABPerson", "name": "Marco Rossi", "first": "Marco", "last": "Rossi", "org": None, "phones": [], "emails": ["marco@example.com"], "has_image": False},
    {"id": "A5:ABPerson", "name": "Lena Komarova", "first": "Lena", "last": "Komarova", "org": None, "phones": ["+7 913 555-00-11"], "emails": [], "has_image": False},
    {"id": "A6:ABPerson", "name": "Sam Okafor", "first": "Sam", "last": "Okafor", "org": "Globex", "phones": ["+234 800 000 0001"], "emails": ["sam@globex.example"], "has_image": False},
    {"id": "A7:ABPerson", "name": "Priya Sharma", "first": "Priya", "last": "Sharma", "org": "Initech", "phones": ["+1 555 555 0107"], "emails": [], "has_image": False},
]


def build(out):
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    cont = out / "mac" / "Group Containers" / "group.net.whatsapp.WhatsApp.shared"
    cont.mkdir(parents=True)
    work = Path(tempfile.mkdtemp(prefix="wa-fixture-"))
    con, mid = make_chatstorage(work / "ChatStorage.sqlite")
    # rows written after this point only live in the WAL
    con.execute("INSERT INTO ZWAMESSAGE (Z_PK,Z_ENT,Z_OPT,ZCHATSESSION,ZISFROMME,ZMESSAGETYPE,ZMESSAGEDATE,ZFROMJID,ZTEXT) VALUES (?,?,?,?,?,?,?,?,?)",
                (mid + 1, 9, 1, 1, 0, 0, cd("2026-11-14", 18), "447700900101@s.whatsapp.net", "SECRET WAL-ONLY MESSAGE"))
    con.execute("UPDATE ZWACHATSESSION SET ZLASTMESSAGEDATE=? WHERE Z_PK=1", (cd("2026-11-14", 18),))
    con.commit()
    for suf in ("", "-wal", "-shm"):  # copy while the connection is open => the -wal is non-empty
        p = work / ("ChatStorage.sqlite" + suf)
        if p.exists():
            shutil.copy2(p, cont / ("ChatStorage.sqlite" + suf))
    con.close()
    make_contacts_v2(cont / "ContactsV2.sqlite")
    make_profile(cont / "Media" / "Profile")

    # iPhone backups (checkpointed single-file copy of the databases)
    flat = work / "flat"
    flat.mkdir()
    for suf in ("", "-wal", "-shm"):  # checkpoint a private copy so the container copy keeps its -wal
        if (cont / ("ChatStorage.sqlite" + suf)).exists():
            shutil.copy2(cont / ("ChatStorage.sqlite" + suf), flat / ("ChatStorage.sqlite" + suf))
    chk = sqlite3.connect(flat / "ChatStorage.sqlite")
    chk.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    chk.close()
    for suf in ("-wal", "-shm"):
        (flat / ("ChatStorage.sqlite" + suf)).unlink(missing_ok=True)
    files = {"ChatStorage.sqlite": flat / "ChatStorage.sqlite", "ContactsV2.sqlite": cont / "ContactsV2.sqlite"}
    for n in PROFILE_FILES:
        files["Media/Profile/" + n] = cont / "Media" / "Profile" / n
    make_backup(out / "backups", "00008110-000A1B2C3D4E5F60", files)
    make_backup(out / "backups", "00008110-000ENCRYPTED00", {}, encrypted=True)
    (out / "contacts-snapshot.json").write_text(json.dumps(SNAPSHOT, ensure_ascii=False, indent=1))
    shutil.rmtree(work, ignore_errors=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    o = build(a.out)
    print("synthetic WhatsApp fixture written to", o)
    print("  mac container :", o / "mac" / "Group Containers" / "group.net.whatsapp.WhatsApp.shared")
    print("  iphone backups:", o / "backups")
    print("  snapshot      :", o / "contacts-snapshot.json")
