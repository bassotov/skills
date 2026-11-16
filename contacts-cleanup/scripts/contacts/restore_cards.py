#!/usr/bin/env python3
"""Re-create deleted cards from a backup WITHOUT the macOS import dialog (which needs a click): writes an ops file of
`create` (+ `photo`) ops from the backup's JSON snapshot (exact labels) and the .vcf (photos).

    restore_cards.py --workspace W (--journal journal/<file>.jsonl | --ids ID1,ID2,...) [--backup contacts-<ts>] [--apply]

Re-created cards get NEW ids (Contacts assigns them). Restored: names, nickname, company, title, department, note, birthday,
phones/emails/links with their labels, photo. NOT restored: postal addresses, social profiles, related names - for a perfect
copy use the vcf instead (vcf_extract.py + double-click).
"""
import argparse, base64, json, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
from vcf_extract import journal_deleted, extract


def photos_from_vcf(vcf_path, ids, outdir):
    raw = Path(vcf_path).read_bytes().decode("utf-8", "replace").replace("\r\n", "\n")
    out = {}
    want = set(ids)
    for card in raw.split("BEGIN:VCARD")[1:]:
        m = re.search(r"^X-ABUID:(.+)$", card, re.M)
        if not m or m.group(1).strip() not in want:
            continue
        pm = re.search(r"^PHOTO[^:]*:(.+)$", re.sub(r"\n[ \t]", "", card), re.M)
        if pm:
            f = Path(outdir) / ("%s.jpg" % re.sub(r"\W", "_", m.group(1).strip()))
            f.write_bytes(base64.b64decode(pm.group(1).strip()))
            out[m.group(1).strip()] = str(f)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws_arg(ap)
    ap.add_argument("--journal"); ap.add_argument("--ids")
    ap.add_argument("--backup", help="backup stem, e.g. contacts-20261115-233231 (default: the newest in <W>/backup)")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    W = C.ws_path(a.workspace)
    ids = [x for x in (a.ids or "").split(",") if x]
    if a.journal:
        jp = Path(a.journal) if Path(a.journal).exists() else W / "journal" / a.journal
        ids += journal_deleted(jp)
    if not ids:
        C.die("nothing to restore: pass --journal or --ids")
    jsons = sorted((W / "backup").glob("contacts-*.json"))
    if a.backup:
        jsons = [p for p in jsons if p.stem == a.backup] or C.die("backup not found: %s" % a.backup)
    if not jsons:
        C.die("no backup JSON in %s - run backup.py" % (W / "backup"))
    jp_, vcf = jsons[-1], jsons[-1].with_suffix(".vcf")
    base = {c["id"]: c for c in C.load_snapshot(jp_)}
    pdir = W / "media" / "restore"; pdir.mkdir(parents=True, exist_ok=True)
    photos = photos_from_vcf(vcf, ids, pdir) if vcf.exists() else {}
    ops, missing = [], []
    for n, i in enumerate(dict.fromkeys(ids)):
        c = base.get(i)
        if not c:
            missing.append(i); continue
        s = {k: c[k] for k in ("first", "last", "middle", "nick", "org", "job", "dept", "note") if c.get(k)}
        if c.get("birthday"):
            s["birthday"] = c["birthday"]
        ref = "restored%d" % n
        ops.append({"op": "create", "ref": ref, "set": s,
                    "phones": [{"label": p["label"] or "mobile", "value": p["value"]} for p in c["phones"]],
                    "emails": [{"label": p["label"] or "other", "value": p["value"]} for p in c["emails"]],
                    "urls": [{"label": p["label"] or "_$!<HomePage>!$_", "value": p["value"]} for p in c["urls"]]})
        if i in photos:
            ops.append({"op": "photo", "id": ref, "file": photos[i], "only_if_empty": True})
    name = "restore-" + C.ts()
    out = W / "ops" / (name + ".json")
    C.write_json(out, {"name": name, "ops": ops})
    n_create = sum(1 for o in ops if o["op"] == "create")
    print("%d card(s) to re-create (%d with photo) from %s -> %s" % (n_create, len(photos), jp_.name, out))
    if missing:
        print("  %d id(s) are not in that backup (created after it?)" % len(missing))
    if a.apply:
        sys.exit(subprocess.run([sys.executable, str(C.HERE / "apply.py"), "--workspace", str(W), "--ops", str(out)]).returncode)
    print("Preview: apply.py --workspace %s --ops %s --dry-run   |   re-run with --apply to do it" % (W, out))


if __name__ == "__main__":
    main()
