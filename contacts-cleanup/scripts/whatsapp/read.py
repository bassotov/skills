#!/usr/bin/env python3
"""WhatsApp -> W/sources/whatsapp/people.json   (BETA / unverified against a live WhatsApp install; see README.md)

Reads people you chatted 1:1 with (JID/phone, names seen, first/last chat date, message counts, profile photo) from a
COPY of WhatsApp's ChatStorage.sqlite. No message text is ever read or written; groups/broadcasts/channels are skipped
(and counted in meta).

    read.py --workspace W                          # auto-detect the Mac app's container
    read.py --workspace W --db <file-or-folder>    # a database you copied yourself (Finder copy, FDA-less route)
    read.py --workspace W --from-iphone-backup     # newest UNENCRYPTED Finder backup in ~/Library/Application Support/MobileSync/Backup
                       [--backup-dir DIR] [--udid UDID]
Options: --keep-copy (keep the working copy of the db under sources/whatsapp/_work), --no-photos.

Exit codes: 0 ok · 2 usage/not found · 3 encrypted backup (needs password + library) · 4 permission denied (macOS privacy)
            5 database found but it is not a WhatsApp ChatStorage db / schema not understood.
"""
from __future__ import annotations

import argparse
import glob
import os
import plistlib
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sources"))
import _common as C  # noqa: E402

WA_DOMAINS = ["AppDomainGroup-group.net.whatsapp.WhatsApp.shared", "AppDomainGroup-group.net.whatsapp.WhatsAppSMB.shared"]
BACKUP_ROOT = "~/Library/Application Support/MobileSync/Backup"
MAC_CONTAINER_GLOBS = [
    "~/Library/Group Containers/*whatsapp*",   # group.net.whatsapp.WhatsApp.shared (researched) or <TeamID>.…whatsapp… (inferred from macOS 15+ rules)
    "~/Library/Group Containers/*WhatsApp*",
]
PHONE_LIKE = re.compile(r"^[\s+\-().  0-9]+$")


class Fail(Exception):
    def __init__(self, msg, code=2):
        super().__init__(msg)
        self.code = code


# ------------------------------------------------------------------ locating the database


def find_chat_db(folder):
    """Return the sqlite file in `folder` that contains ZWACHATSESSION (ChatStorage.sqlite normally; any name tolerated,
    because press reports name the Mac file differently: ChatStorage.sqlite vs Axolotl.sqlite)."""
    folder = Path(folder)
    cands = sorted(folder.glob("*.sqlite")) + sorted(folder.glob("*.db"))
    cands.sort(key=lambda p: (p.name != "ChatStorage.sqlite", p.name))
    seen = []
    for p in cands:
        seen.append(p.name)
        if C.has_tables(str(p), "ZWACHATSESSION"):
            return p
    raise Fail("No WhatsApp chat database (a sqlite file with a ZWACHATSESSION table) in %s.\n  sqlite files found: %s" % (folder, ", ".join(seen) or "none"), 5)


def locate_mac_container():
    found = []
    for pat in MAC_CONTAINER_GLOBS:
        for p in glob.glob(os.path.expanduser(pat)):
            if p not in found:
                found.append(p)
    return found


def source_from_path(arg):
    p = Path(os.path.expanduser(arg))
    if not p.exists():
        raise Fail("--db path does not exist: %s" % p)
    if p.is_dir():
        db = find_chat_db(p)
    else:
        db = p
    root = db.parent
    contacts = root / "ContactsV2.sqlite"
    prof = root / "Media" / "Profile"
    return {"origin": "file", "db": db, "contacts": contacts if contacts.exists() else None,
            "profile_dir": prof if prof.is_dir() else None, "profile_files": None, "label": str(db)}


def source_from_mac():
    cont = locate_mac_container()
    iccloud = glob.glob(os.path.expanduser("~/Library/Mobile Documents/*whatsapp*"))
    if not cont:
        hint = ""
        if iccloud:
            hint = ("\nNote: this Mac has WhatsApp's iCloud backup folder (%s) but it only holds encrypted *.enc files that cannot be read "
                    "without WhatsApp's backup key - it is not a usable source." % iccloud[0])
        raise Fail("WhatsApp Desktop's data folder was not found (looked for ~/Library/Group Containers/*whatsapp*).\n"
                   "Is the native WhatsApp app (Mac App Store / whatsapp.com) installed and logged in? Otherwise use --from-iphone-backup." + hint)
    errors = []
    for c in cont:
        try:
            db = find_chat_db(c)
        except PermissionError:
            raise Fail(C.explain_permission_error(c), 4)
        except Fail as e:
            errors.append(str(e))
            continue
        except OSError as e:
            if getattr(e, "errno", None) in (1, 13):
                raise Fail(C.explain_permission_error(c), 4)
            errors.append("%s: %s" % (c, e))
            continue
        root = db.parent
        return {"origin": "mac-app", "db": db, "contacts": root / "ContactsV2.sqlite" if (root / "ContactsV2.sqlite").exists() else None,
                "profile_dir": root / "Media" / "Profile" if (root / "Media" / "Profile").is_dir() else None,
                "profile_files": None, "label": str(db)}
    raise Fail("Found WhatsApp folder(s) but no chat database:\n" + "\n".join(errors), 5)


def list_backups(root):
    out = []
    root = Path(os.path.expanduser(root))
    try:
        entries = sorted(root.iterdir())
    except PermissionError:
        raise Fail(C.explain_permission_error(root), 4)
    except FileNotFoundError:
        raise Fail("No iPhone backup folder at %s. Make a backup first: Finder > your iPhone > General > Back Up Now "
                   "(leave 'Encrypt local backup' OFF)." % root)
    except OSError as e:
        if getattr(e, "errno", None) in (1, 13):
            raise Fail(C.explain_permission_error(root), 4)
        raise
    for d in entries:
        if not (d / "Manifest.db").exists():
            continue
        info, man = {}, {}
        for name, store in (("Info.plist", info), ("Manifest.plist", man)):
            try:
                store.update(plistlib.loads((d / name).read_bytes()))
            except Exception:
                pass
        when = info.get("Last Backup Date")
        out.append({"dir": d, "udid": d.name, "device": info.get("Device Name") or "?", "product": info.get("Product Type"),
                    "when": when if isinstance(when, datetime) else datetime.fromtimestamp((d / "Manifest.db").stat().st_mtime),
                    "encrypted": bool(man.get("IsEncrypted"))})
    out.sort(key=lambda b: b["when"], reverse=True)
    return out


def source_from_backup(root, udid, work):
    bks = list_backups(root)
    if udid:
        bks = [b for b in bks if b["udid"] == udid]
    if not bks:
        raise Fail("No iPhone backups found in %s%s." % (root, " matching --udid " + udid if udid else ""))
    enc = [b for b in bks if b["encrypted"]]
    plain = [b for b in bks if not b["encrypted"]]
    notes = []
    for b in plain:
        dbp = b["dir"] / "Manifest.db"
        try:
            con = sqlite3.connect("file:%s?mode=ro" % dbp, uri=True)
            rows = con.execute("SELECT fileID, domain, relativePath FROM Files WHERE domain IN (?,?) AND (relativePath IN ('ChatStorage.sqlite','ContactsV2.sqlite') OR relativePath LIKE 'Media/Profile/%')", WA_DOMAINS).fetchall()
            con.close()
        except sqlite3.Error as e:
            notes.append("%s: cannot read Manifest.db (%s)" % (b["udid"], e))
            continue
        chat = [r for r in rows if r[2] == "ChatStorage.sqlite"]
        if not chat:
            notes.append("%s (%s, %s): no WhatsApp data in this backup" % (b["udid"], b["device"], b["when"].date()))
            continue

        def path_of(fid):
            for cand in (b["dir"] / fid[:2] / fid, b["dir"] / fid):
                if cand.exists():
                    return cand
            return None

        work.mkdir(parents=True, exist_ok=True)
        src = path_of(chat[0][0])
        if not src:
            notes.append("%s: ChatStorage.sqlite listed in Manifest.db but its hashed file is missing" % b["udid"])
            continue
        shutil.copy2(src, work / "ChatStorage.sqlite")
        contacts = None
        for r in rows:
            if r[2] == "ContactsV2.sqlite" and path_of(r[0]):
                shutil.copy2(path_of(r[0]), work / "ContactsV2.sqlite")
                contacts = work / "ContactsV2.sqlite"
                break
        files = {}
        for fid, _dom, rel in rows:
            if rel.startswith("Media/Profile/") and path_of(fid):
                files[rel[len("Media/Profile/"):]] = path_of(fid)
        return {"origin": "iphone-backup", "db": work / "ChatStorage.sqlite", "contacts": contacts, "profile_dir": None,
                "profile_files": files, "label": "iPhone backup %s (%s, %s)" % (b["udid"], b["device"], b["when"].date()), "prepared": True}
    if enc and not plain:
        names = ", ".join("%s (%s, %s)" % (b["device"], b["when"].date(), b["udid"]) for b in enc)
        raise Fail("The iPhone backup(s) found are ENCRYPTED: %s.\n"
                   "Encrypted backups cannot be read without the backup password plus a decryption library; this skill does not do that.\n"
                   "Options: (a) make an unencrypted local backup (Finder > iPhone > General > untick 'Encrypt local backup' > Back Up Now; "
                   "re-tick it afterwards if you like), or (b) if you know the password: pip install iphone-backup-decrypt, extract\n"
                   "  domain %s, relative path ChatStorage.sqlite (and ContactsV2.sqlite)\n"
                   "into the workspace's sources/whatsapp/raw/ folder and run this script with --db <that folder>." % (names, WA_DOMAINS[0]), 3)
    raise Fail("No usable WhatsApp data in the iPhone backup(s):\n  " + "\n  ".join(notes or ["(none)"]) +
               ("\nAlso skipped encrypted backups: " + ", ".join(b["udid"] for b in enc) if enc else ""))


# ------------------------------------------------------------------ reading


def classify_jid(jid, stype):
    """-> (kind, phone_digits|None, lid|None). kind: person | lid | group | broadcast | status | channel | other"""
    if stype == 1:
        return "group", None, None
    if stype == 2:
        return "broadcast", None, None
    if stype == 3:
        return "status", None, None
    jid = (jid or "").strip()
    if "@" not in jid:
        return "other", None, None
    user, server = jid.rsplit("@", 1)
    user = user.split(":")[0].split(".")[0] if server in ("s.whatsapp.net", "c.us", "lid") else user
    server = server.lower()
    if server == "g.us":
        return "group", None, None
    if server == "broadcast":
        return ("status" if user == "status" else "broadcast"), None, None
    if server == "newsletter":
        return "channel", None, None
    if server == "lid":
        return "lid", None, user
    if server in ("s.whatsapp.net", "c.us"):
        d = C.digits(user)
        if d and d == user and 7 <= len(d) <= 15:
            return "person", d, None
    return "other", None, None


def read_people(con, contacts_path, photos_index, warnings):
    tabs = C.table_names(con)
    if "ZWACHATSESSION" not in tabs:
        raise Fail("This database has no ZWACHATSESSION table - not a WhatsApp chat database (tables: %s)" % ", ".join(sorted(tabs)[:20]), 5)
    scols = set(C.table_columns(con, "ZWACHATSESSION"))
    need = {"Z_PK", "ZCONTACTJID"}
    if not need <= scols:
        raise Fail("ZWACHATSESSION lacks expected columns %s (found: %s). WhatsApp may have changed its schema." % (sorted(need - scols), sorted(scols)), 5)
    sel = ["Z_PK", "ZCONTACTJID"] + [c for c in ("ZPARTNERNAME", "ZSESSIONTYPE", "ZLASTMESSAGEDATE", "ZMESSAGECOUNTER") if c in scols]
    for c in ("ZPARTNERNAME", "ZSESSIONTYPE", "ZLASTMESSAGEDATE"):
        if c not in scols:
            warnings.append("ZWACHATSESSION.%s missing - falling back" % c)
    sessions = [dict(zip(sel, r)) for r in con.execute("SELECT %s FROM ZWACHATSESSION" % ",".join(sel))]

    # per-session message stats (counts/dates only - the text column is never selected)
    stats = {}
    mcols = set(C.table_columns(con, "ZWAMESSAGE")) if "ZWAMESSAGE" in tabs else set()
    if {"ZCHATSESSION", "ZMESSAGEDATE"} <= mcols:
        sent = "SUM(CASE WHEN ZISFROMME=1 THEN 1 ELSE 0 END)" if "ZISFROMME" in mcols else "NULL"
        for pk, n, mx, mn, s in con.execute("SELECT ZCHATSESSION, COUNT(*), MAX(ZMESSAGEDATE), MIN(ZMESSAGEDATE), %s FROM ZWAMESSAGE GROUP BY ZCHATSESSION" % sent):
            stats[pk] = (n, mx, mn, s)
    else:
        warnings.append("ZWAMESSAGE (or ZCHATSESSION/ZMESSAGEDATE) missing - using the session's own last-message date and counter only")

    push = {}
    if "ZWAPROFILEPUSHNAME" in tabs and {"ZJID", "ZPUSHNAME"} <= set(C.table_columns(con, "ZWAPROFILEPUSHNAME")):
        for jid, nm in con.execute("SELECT ZJID, ZPUSHNAME FROM ZWAPROFILEPUSHNAME WHERE ZPUSHNAME IS NOT NULL AND ZPUSHNAME<>''"):
            push.setdefault(jid, []).append(nm)

    wa_contacts = {}
    if contacts_path:
        try:
            wa_contacts = read_contacts_v2(contacts_path, warnings)
        except Exception as e:
            warnings.append("ContactsV2.sqlite not usable: %s" % e)

    meta_counts = {"sessions": len(sessions), "person": 0, "lid": 0, "group": 0, "broadcast": 0, "status": 0, "channel": 0, "other": 0}
    cov_first, cov_last = None, None
    people = []
    for s in sessions:
        jid = s.get("ZCONTACTJID")
        kind, phone, lid = classify_jid(jid, s.get("ZSESSIONTYPE"))
        meta_counts[kind] += 1
        n, mx, mn, sent = stats.get(s["Z_PK"], (None, None, None, None))
        cov_first = C.min_day(cov_first, C.iso_day(C.core_data_to_dt(mn)))
        cov_last = C.max_day(cov_last, C.iso_day(C.core_data_to_dt(mx)))
        if kind not in ("person", "lid"):
            continue
        last = C.max_day(C.iso_day(C.core_data_to_dt(mx)), C.iso_day(C.core_data_to_dt(s.get("ZLASTMESSAGEDATE"))))
        first = C.iso_day(C.core_data_to_dt(mn))
        count = n if n is not None else s.get("ZMESSAGECOUNTER")
        partner = (s.get("ZPARTNERNAME") or "").strip()
        saved = bool(partner) and not PHONE_LIKE.match(partner) and not partner.startswith("~")
        names = []
        if partner and (saved or partner.startswith("~")):
            names.append(partner.lstrip("~").strip())
        names += push.get(jid, [])
        wc = wa_contacts.get(jid) or wa_contacts.get(phone or "") or {}
        names += wc.get("names", [])
        if phone:
            e164 = "+" + phone
            key, phones = e164, [e164]
        else:
            key, phones = "lid:" + lid, []
        extra = {"jid": jid, "saved_in_phone": saved, "sent": sent, "received": (count - sent) if (count is not None and sent is not None) else None,
                 "first_contact": first, "push_names": list(dict.fromkeys(push.get(jid, []))), "lid_only": bool(lid)}
        if wc.get("about"):
            extra["about"] = wc["about"]
        p = C.new_person(key, "whatsapp", names=names, phones=phones, last_contact=last, count=count, **extra)
        if phone and photos_index:
            ph = photos_index.get(phone)
            if ph:
                p["extra"]["_photo_src"] = str(ph)
        people.append(p)
    meta_counts["coverage_first_message"] = cov_first
    meta_counts["coverage_last_message"] = cov_last
    return people, meta_counts


def read_contacts_v2(path, warnings):
    """jid -> {names, about} from ContactsV2.sqlite (WhatsApp's own copy of the address book). Schema-tolerant."""
    con = C.open_copy_readonly(path)
    out = {}
    try:
        for t in C.table_names(con):
            cols = set(C.table_columns(con, t))
            if "ZWHATSAPPID" not in cols:
                continue
            name_cols = [c for c in ("ZFULLNAME", "ZGIVENNAME", "ZBUSINESSNAME", "ZNAME") if c in cols]
            sel = ["ZWHATSAPPID"] + name_cols + (["ZABOUTTEXT"] if "ZABOUTTEXT" in cols else [])
            for r in con.execute("SELECT %s FROM %s" % (",".join(sel), t)):
                d = dict(zip(sel, r))
                wid = d["ZWHATSAPPID"]
                if not wid:
                    continue
                nm = [d[c] for c in name_cols if d.get(c)]
                out[wid] = {"names": nm[:1], "about": d.get("ZABOUTTEXT")}
                if "@" not in wid:
                    out[wid + "@s.whatsapp.net"] = out[wid]
    finally:
        con.close()
    return out


PHOTO_RE = re.compile(r"^(?P<id>\d{7,15})(?:-(?P<ts>\d+))?\.(?P<ext>jpg|jpeg|thumb)$", re.I)


def index_photos(names_to_paths):
    """{filename: Path} -> {phone digits: Path of the best photo}. Person photos are '<digits>-<ts>.jpg|.thumb';
    group photos have two numeric parts before the timestamp ('<creator>-<created>-<ts>') and are ignored."""
    best = {}
    for name, path in names_to_paths.items():
        m = PHOTO_RE.match(name)
        if not m:
            continue
        try:
            with open(path, "rb") as f:
                if f.read(3) != b"\xff\xd8\xff":
                    continue
        except OSError:
            continue
        ts = int(m.group("ts") or 0)
        rank = (m.group("ext").lower() != "thumb", ts)  # any full-size jpg beats any .thumb; then newest wins
        cur = best.get(m.group("id"))
        if cur is None or rank > cur[0]:
            best[m.group("id")] = (rank, Path(path))
    return {k: v[1] for k, v in best.items()}


def save_jpeg(src, out):
    """Copy a profile photo as a JPEG of at most 512 px (macOS `sips`, only shrinks, never enlarges small thumbnails);
    plain copy when sips is missing, refuses, or the picture is already small. Big photos make Contacts/iCloud sync
    crawl (reference/gotchas.md)."""
    sips = shutil.which("sips")
    if sips:
        try:
            q = subprocess.run([sips, "-g", "pixelWidth", "-g", "pixelHeight", str(src)], capture_output=True, text=True, timeout=30)
            dims = [int(x) for x in re.findall(r"pixel(?:Width|Height):\s*(\d+)", q.stdout)]
            if q.returncode == 0 and len(dims) == 2 and max(dims) > 512:
                r = subprocess.run([sips, "-Z", "512", "-s", "format", "jpeg", str(src), "--out", str(out)], capture_output=True, timeout=30)
                if r.returncode == 0 and Path(out).exists() and Path(out).stat().st_size > 0:
                    return
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
    shutil.copy2(src, out)


def export_photos(W, people):
    dest = Path(W) / "media" / "whatsapp"
    n = 0
    for p in people:
        src = p["extra"].pop("_photo_src", None)
        if not src:
            continue
        dest.mkdir(parents=True, exist_ok=True)
        out = dest / (re.sub(r"\D", "", p["key"]) + ".jpg")
        save_jpeg(src, out)
        p["extra"]["photo"] = str(out)
        n += 1
    return n


# ------------------------------------------------------------------ main


def main():
    ap = argparse.ArgumentParser(description="WhatsApp -> sources/whatsapp/people.json (beta). Reads a COPY; never message text.")
    ap.add_argument("--workspace", "-w", default="~/ContactsCleanup")
    ap.add_argument("--db", help="ChatStorage.sqlite, or the folder containing it (e.g. a Finder copy of the WhatsApp container)")
    ap.add_argument("--from-iphone-backup", action="store_true", help="read from an unencrypted Finder/iTunes iPhone backup")
    ap.add_argument("--backup-dir", default=BACKUP_ROOT, help="folder holding the <udid> backup folders (default: MobileSync/Backup)")
    ap.add_argument("--udid", help="backup folder name to use (default: newest backup that contains WhatsApp)")
    ap.add_argument("--keep-copy", action="store_true", help="keep the working copy of the database in sources/whatsapp/_work")
    ap.add_argument("--no-photos", action="store_true", help="skip profile pictures")
    a = ap.parse_args()

    W = C.workspace(a.workspace)
    sdir = C.source_dir(W, "whatsapp")
    work = sdir / "_work"
    if work.exists():
        shutil.rmtree(work)
    warnings = []
    try:
        if a.db:
            src = source_from_path(a.db)
        elif a.from_iphone_backup:
            src = source_from_backup(a.backup_dir, a.udid, work)
        else:
            src = source_from_mac()
        C.eprint("source: %s" % src["label"])
        if src.get("prepared"):
            dbcopy = src["db"]
        else:
            try:
                dbcopy = C.copy_sqlite_with_sidecars(src["db"], work, "ChatStorage.sqlite")
            except PermissionError:
                raise Fail(C.explain_permission_error(src["db"]), 4)
        contacts_copy = None
        if src.get("contacts"):
            contacts_copy = src["contacts"] if src.get("prepared") else C.copy_sqlite_with_sidecars(src["contacts"], work, "ContactsV2.sqlite")
        photos = {}
        if not a.no_photos:
            if src.get("profile_files"):
                photos = index_photos(src["profile_files"])
            elif src.get("profile_dir"):
                try:
                    photos = index_photos({f.name: f for f in Path(src["profile_dir"]).iterdir() if f.is_file()})
                except OSError as e:
                    warnings.append("profile pictures not readable: %s" % e)
        con = C.open_copy_readonly(dbcopy)
        try:
            people, counts = read_people(con, contacts_copy, photos, warnings)
        finally:
            con.close()
    except Fail as e:
        C.eprint("ERROR: %s" % e)
        return e.code
    except PermissionError as e:
        C.eprint("ERROR: " + C.explain_permission_error(getattr(e, "filename", "") or "the WhatsApp data"))
        return 4
    except sqlite3.DatabaseError as e:
        C.eprint("ERROR: could not read the database (%s). If it came from an encrypted source it cannot be used." % e)
        return 5

    n_photos = 0 if a.no_photos else export_photos(W, people)
    for p in people:
        p["extra"].pop("_photo_src", None)
    people.sort(key=lambda p: (p["last_contact"] or "", p["count"] or 0), reverse=True)
    meta = {"origin": src["origin"], "db": src["label"], "status": "beta-unverified", "counts": counts,
            "people_written": len(people), "photos": n_photos, "warnings": warnings, "groups_skipped": counts["group"]}
    out = C.write_people(W, "whatsapp", people, meta)
    if not a.keep_copy and work.exists():
        shutil.rmtree(work, ignore_errors=True)
    unsaved = sum(1 for p in people if not p["extra"]["saved_in_phone"])
    print("WhatsApp: %d 1:1 chats (%d not saved in your phone) -> %s" % (len(people), unsaved, out))
    print("  skipped: %d groups, %d broadcasts/status, %d channels; %d photos; data covers %s .. %s" % (
        counts["group"], counts["broadcast"] + counts["status"], counts["channel"], n_photos, counts["coverage_first_message"], counts["coverage_last_message"]))
    for w in warnings:
        print("  warning:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
