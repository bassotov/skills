#!/usr/bin/env python3
"""Pull only some cards out of a big backup .vcf (matched by Contacts id, i.e. the X-ABUID line) into a small .vcf you can double-click.

    vcf_extract.py --vcf backup/contacts-<ts>.vcf --out restore-deleted.vcf --ids ID1,ID2,...
    vcf_extract.py --vcf backup.vcf --out restore-deleted.vcf --journal journal/<file>.jsonl      # every card the journal deleted
"""
import argparse, json, re, sys
from pathlib import Path


def journal_deleted(path):
    ids = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except Exception:
            continue
        if e.get("ok") and e.get("op") == "delete" and e.get("id"):
            ids.append(e["id"])
    return ids


def extract(vcf, ids, out):
    want = set(ids); got = set(); n = 0
    with open(vcf, "rb") as f, open(out, "wb") as o:
        card = []
        for line in f:
            if line.startswith(b"BEGIN:VCARD"):
                card = [line]; continue
            card.append(line)
            if line.startswith(b"END:VCARD"):
                m = re.search(rb"^X-ABUID:(.+?)\r?$", b"".join(card), re.M)
                cid = m.group(1).decode() if m else None
                if cid in want:
                    o.write(b"".join(card)); got.add(cid); n += 1
                card = []
    return n, want - got


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vcf", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ids"); ap.add_argument("--journal")
    a = ap.parse_args()
    ids = [x for x in (a.ids or "").split(",") if x]
    if a.journal:
        ids += journal_deleted(a.journal)
    if not ids:
        sys.exit("no ids given")
    n, missing = extract(a.vcf, ids, a.out)
    print("extracted %d card(s) -> %s%s" % (n, a.out, ("   (%d id(s) not found in the backup)" % len(missing)) if missing else ""))


if __name__ == "__main__":
    main()
