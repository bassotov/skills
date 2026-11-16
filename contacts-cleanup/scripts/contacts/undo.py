#!/usr/bin/env python3
"""Reverse the edits recorded in a journal (update / phones / add / remove / merge survivors / created cards).

    undo.py --workspace W --journal journal/<file>.jsonl [--apply] [--include update,phones,add,remove,merge,create,restore]

Without --apply it only writes ops/undo-<journal>.json and prints a preview (run it through apply.py --dry-run to see the effect).
With --apply it runs that ops file through apply.py (needs a backup, like any apply).

What it can undo: field edits, phone/email/url changes, merge survivors (back to their pre-merge fields/phones/emails/urls) and created cards.
What it cannot: deleted cards (including merge donors) and photos. Those come from the .vcf backup:
a small restore file with just the deleted cards is written next to the ops file (<journal>-deleted.vcf) when a backup is found,
and restore_cards.py can re-create them straight from the backup with no import dialog.
Addresses/birthdays that a merge copied onto the survivor are not removed.
"""
import argparse, json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
from vcf_extract import extract

STATE_KEYS = ("first", "last", "middle", "nick", "org", "job", "dept", "note", "phones", "emails", "urls")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws_arg(ap)
    ap.add_argument("--journal", required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--include", default="update,phones,add,remove,merge,create,restore")
    a = ap.parse_args()
    W = C.ws_path(a.workspace)
    jp = Path(a.journal)
    if not jp.exists():
        jp = W / "journal" / a.journal
    if not jp.exists():
        C.die("journal not found: %s" % a.journal)
    include = set(a.include.split(","))
    entries = []
    for line in jp.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except Exception:
            continue
        if e.get("ok"):
            entries.append(e)
    restore = {}      # id -> state (earliest 'before' wins)
    created, deleted, photos, skipped = [], [], 0, 0
    for e in reversed(entries):
        op, cid = e.get("op"), e.get("id")
        if op == "delete":
            deleted.append(cid)
        elif op == "photo":
            photos += 1
        elif op == "create":
            if "create" in include and e.get("after", {}).get("id"):
                created.append(e["after"]["id"])
        elif op in include and e.get("before"):
            restore[cid] = {k: e["before"][k] for k in STATE_KEYS if k in e["before"]}
        else:
            skipped += 1
    ops = [{"op": "restore", "id": i, "state": st} for i, st in restore.items()]
    ops += [{"op": "delete", "id": i, "name": "created by the journal being undone"} for i in created]
    name = "undo-" + jp.stem
    out = W / "ops" / (name + ".json")
    C.write_json(out, {"name": name, "ops": ops})
    print("Journal %s: %d entries" % (jp.name, len(entries)))
    print("  will restore %d card(s) to their earlier state, remove %d created card(s)" % (len(restore), len(created)))
    print("  cannot undo: %d deleted card(s), %d photo(s)" % (len(deleted), photos))
    print("  ops file: %s" % out)
    vcfs = sorted((W / "backup").glob("*.vcf"))
    if deleted and vcfs:
        dv = W / "journal" / (jp.stem + "-deleted.vcf")
        n, missing = extract(vcfs[-1], deleted, dv)
        if n:
            print("  restore file for deleted cards (%d found in %s): %s  <- double-click to re-add them (or: restore_cards.py --journal %s --apply)" % (n, vcfs[-1].name, dv, jp.name))
        else:
            dv.unlink(missing_ok=True)
        if missing:
            print("  %d deleted card(s) are not in the latest backup (created after it?) - nothing to restore for them" % len(missing))
    if a.apply:
        r = subprocess.run([sys.executable, str(C.HERE / "apply.py"), "--workspace", str(W), "--ops", str(out)])
        sys.exit(r.returncode)
    print("\nPreview with:  apply.py --workspace %s --ops %s --dry-run   |   run it with --apply here" % (W, out))


if __name__ == "__main__":
    main()
