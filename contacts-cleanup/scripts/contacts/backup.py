#!/usr/bin/env python3
"""Full backup of macOS Contacts: a vCard of everything (with photos) + a JSON snapshot, verified.

    backup.py [--workspace W] [--with-photos]

Writes <W>/backup/contacts-<ts>.vcf and .json (and the same JSON into <W>/snapshot/). Verifies the number of BEGIN:VCARD blocks
equals the number of people. Prints how to restore. Read-only: nothing in Contacts changes.
"""
import argparse, json, re, shutil, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
from export import export_contacts

RESTORE = """To restore: double-click the .vcf file (or Contacts > File > Import) and Contacts re-adds every card in it.
 - It brings back cards you deleted. It does NOT undo edits to cards that still exist (use undo.py with the journal for those).
 - If Contacts asks about duplicates, keep your existing cards and only add the missing ones ('Review Duplicates').
 - To restore just some cards, extract them first: vcf_extract.py --vcf <file> --out small.vcf --ids ID1,ID2 (see contacts/restore.md)."""


def count_cards(path):
    n = 0
    with open(path, "rb") as f:
        for line in f:
            if line.startswith(b"BEGIN:VCARD"):
                n += 1
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws_arg(ap)
    ap.add_argument("--with-photos", action="store_true", help="record hasImage in the JSON snapshot (slower)")
    a = ap.parse_args()
    C.check_macos()
    W = C.ws_path(a.workspace)
    bdir = W / "backup"; bdir.mkdir(parents=True, exist_ok=True)
    stamp = C.ts()
    snap_path, data = export_contacts(W, a.with_photos, quiet=True)
    shutil.copy2(snap_path, bdir / ("contacts-%s.json" % stamp))
    vcf = bdir / ("contacts-%s.vcf" % stamp)
    C.state(W, "busy", "Backing up your contacts", 0, len(data))
    summary = {}

    def on_line(line):
        m = re.match(r"PROGRESS (\d+)/(\d+)", line)
        if m:
            C.state(W, "busy", "Backing up your contacts", m.group(1), m.group(2))
        elif line.startswith("{"):
            try:
                summary.update(json.loads(line))
            except Exception:
                pass

    rc, out, err = C.run_jxa(C.HERE / "vcf.js", [str(vcf)], timeout=3600, stream=on_line)
    C.state(W, "busy", "off")
    if rc != 0 or not summary:
        if C.permission_problem(err):
            C.die(C.permission_message())
        C.die("vCard export failed:\n" + err.strip())
    people = summary.get("people", len(data))
    found = count_cards(vcf)
    ok = found == people and not summary.get("failed")
    size = vcf.stat().st_size / 1e6
    print("Backup written: %s (%.1f MB, %s mode)" % (vcf, size, summary.get("mode")))
    print("JSON snapshot : %s" % (bdir / ("contacts-%s.json" % stamp)))
    print("Verified      : %d vCards in file vs %d people in Contacts -> %s" % (found, people, "OK" if ok else "MISMATCH"))
    if summary.get("failed"):
        print("  could not read %d card(s): %s" % (len(summary["failed"]), ", ".join(summary["failed"][:5])))
    if not ok:
        C.state(W, "log", "Backup verification FAILED (%d vs %d)" % (found, people))
        print("\nBackup is NOT complete - do not apply changes until this is resolved.", file=sys.stderr)
        sys.exit(2)
    C.state(W, "log", "Backup saved: %d contacts (%.0f MB)" % (people, size))
    print("\n" + RESTORE)


if __name__ == "__main__":
    main()
