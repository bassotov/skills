#!/usr/bin/env python3
"""Apply an ops file (reference/contracts.md) to macOS Contacts via apply.js, streaming progress into the cockpit state.

    apply.py [--workspace W] --ops ops/<name>.json [--dry-run] [--quiet] [--resume | --allow-reapply] [--no-backup-check]

--dry-run prints what WOULD happen and changes nothing. A real run needs a backup in <W>/backup/ (run backup.py first) and writes
a journal to <W>/journal/<ts>-<name>.jsonl (before/after for every op; undo.py can reverse edits from it).
--quiet  print only SKIP/FAIL lines and the summary (per-op lines carry contact names: keep them out of the chat).
A real run takes ~0.4 s per delete: run it in the background, not in a tool call with a 2-minute limit.

Resume (the default): when journals for the same ops name already exist, every op they record as OK is skipped and only the rest is
applied ("resuming: N already applied, M to go"), so an interrupted run can simply be started again. `create` ops are matched by their
stable `ref` (one is derived from the op's content when the file has none), every other op by its exact spec (delete: by card id), and
later ops that point at a created card by its ref are re-pointed at the card's real id from the journal. --allow-reapply ignores the
journals and runs the whole file again (re-applying `create` ops duplicates the new cards: read the journal first).
"""
import argparse, hashlib, json, os, re, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C

SYNC_NOTE = ("Note: if your contacts live in iCloud, syncing to your phone and other devices can take a few minutes. "
             "icloud.com/contacts shows what the server actually has.")


# ---------------------------------------------------------------- resume
def safe_name(name):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name)


def spec_hash(op):
    return hashlib.sha1(json.dumps(op, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def op_key(op):
    """Stable identity of an op across runs. create -> its ref, delete -> the card id, everything else -> its exact spec."""
    kind = op.get("op")
    if kind == "create":
        return ("create", op.get("ref") or "auto-" + spec_hash(op))
    if kind == "delete":
        return ("delete", op.get("id"))
    return (kind, spec_hash(op))


def journals_for(W, name):
    pat = re.compile(r"^\d{8}-\d{6}-%s\.jsonl$" % re.escape(safe_name(name)))
    jd = W / "journal"
    return sorted(p for p in jd.iterdir() if pat.match(p.name)) if jd.is_dir() else []


def read_applied(paths):
    """-> (set of op keys recorded OK, {ref: real card id} for created cards)."""
    done, refs = set(), {}
    for jp in paths:
        try:
            lines = jp.read_text(encoding="utf-8").splitlines()
        except Exception:
            continue
        for ln in lines:
            try:
                e = json.loads(ln)
            except Exception:
                continue
            if not isinstance(e, dict) or e.get("ok") is not True:
                continue
            kind = e.get("op")
            if kind == "create":
                ref = e.get("ref") or (e.get("op_spec") or {}).get("ref") or "auto-" + spec_hash(e.get("op_spec") or {})
                done.add(("create", ref))
                if e.get("ref") and e.get("id"):
                    refs[e["ref"]] = e["id"]
            elif kind == "delete":
                done.add(("delete", e.get("id")))
            elif e.get("op_spec"):
                done.add((kind, spec_hash(e["op_spec"])))
    return done, refs


def point_at_created(op, refs):
    """Replace a ref that an already-applied create op produced by that card's real id (copy; the input is not touched)."""
    if not refs:
        return op
    o = dict(op)
    for f in ("id", "into"):
        if isinstance(o.get(f), str) and o[f] in refs:
            o[f] = refs[o[f]]
    if isinstance(o.get("from"), list):
        o["from"] = [refs.get(x, x) if isinstance(x, str) else x for x in o["from"]]
    return o


def plan_resume(ops_doc, journals):
    """-> (effective ops doc, n_already_applied, changed?). `create` ops without a ref get a derived one so the journal records it."""
    done, refs = read_applied(journals)
    todo, skipped, changed = [], 0, False
    for op in ops_doc.get("ops", []):
        if op.get("op") == "create" and not op.get("ref"):
            op = dict(op, ref="auto-" + spec_hash(op)); changed = True
        if op_key(op) in done:
            skipped += 1; changed = True
            continue
        new = point_at_created(op, refs)
        changed = changed or new is not op
        todo.append(new)
    return dict(ops_doc, ops=todo), skipped, changed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws_arg(ap)
    ap.add_argument("--ops", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--quiet", "-q", action="store_true", help="only print SKIP/FAIL lines and the summary")
    ap.add_argument("--resume", action="store_true", help="skip ops an earlier journal for this ops name already records as OK (this is the default; the flag only documents intent)")
    ap.add_argument("--allow-reapply", action="store_true", help="ignore earlier journals and apply the whole ops file again (duplicates `create` ops that already ran)")
    ap.add_argument("--no-backup-check", action="store_true", help="skip the 'a backup exists' safety check (tests only)")
    ap.add_argument("--journal", help="journal path (default <W>/journal/<ts>-<name>.jsonl)")
    a = ap.parse_args()
    C.check_macos()
    W = C.ws_path(a.workspace)
    ops_path = Path(a.ops)
    if not ops_path.exists():
        for cand in (W / a.ops, W / "ops" / (a.ops if a.ops.endswith(".json") else a.ops + ".json")):
            if cand.exists():
                ops_path = cand; break
    if not ops_path.exists():
        C.die("ops file not found: %s" % a.ops)
    ops = C.read_json(ops_path, {})
    name = ops.get("name") or ops_path.stem
    n_ops = len(ops.get("ops", []))
    if not a.dry_run and not a.no_backup_check and not list((W / "backup").glob("*.vcf")):
        C.die("No backup found in %s. Run backup.py first (or pass --no-backup-check if you really know what you are doing)." % (W / "backup"))
    if a.resume and a.allow_reapply:
        C.die("--resume and --allow-reapply contradict each other: pick one.")
    eff_path, tmp_eff = ops_path, None
    if not a.allow_reapply:
        eff, skipped, changed = plan_resume(ops, journals_for(W, name))
        if skipped:
            print("resuming: %d already applied, %d to go" % (skipped, len(eff["ops"])), flush=True)
        if skipped and not eff["ops"]:
            print("Nothing left to apply: every op in '%s' is already recorded as applied in the journal. "
                  "(--allow-reapply runs the whole file again.)" % name)
            sys.exit(0)
        if changed:
            fd, tmp_eff = tempfile.mkstemp(dir=str(W), prefix=".apply-", suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(eff, f, ensure_ascii=False)
            eff_path, ops, n_ops = Path(tmp_eff), eff, len(eff["ops"])
    journal = "-"
    if not a.dry_run:
        journal = a.journal or str(W / "journal" / ("%s-%s.jsonl" % (C.ts(), safe_name(name))))
        Path(journal).parent.mkdir(parents=True, exist_ok=True)
    args = [str(eff_path), journal, "--photo-script", str(C.HERE / "set_photos.applescript"), "--tmpdir", "/private/tmp"]
    if a.dry_run:
        args.append("--dry-run")
    text = ("Previewing %s" if a.dry_run else "Applying %s") % name
    if not a.dry_run:
        C.state(W, "busy", "%s (%d changes)" % (text, n_ops), 0, n_ops)
    summary = {}
    last = [0]

    def on_line(line):
        m = re.match(r"PROGRESS (\d+)/(\d+)", line)
        if m:
            i = int(m.group(1))
            if not a.dry_run and (i - last[0] >= 5 or i == int(m.group(2))):
                last[0] = i; C.state(W, "busy", text, i, m.group(2))
            return
        if line.startswith("SUMMARY "):
            try:
                summary.update(json.loads(line[8:]))
            except Exception:
                pass
            return
        if line.strip() and not (a.quiet and line.startswith(("DRY ", "OK ", "INFO "))):
            print(line, flush=True)

    try:
        rc, out, err = C.run_jxa(C.HERE / "apply.js", args, timeout=7200, stream=on_line)
    finally:
        if tmp_eff:
            try:
                os.unlink(tmp_eff)
            except OSError:
                pass
    if not a.dry_run:
        C.state(W, "busy", "off")
    if not summary:
        if C.permission_problem(err):
            C.die(C.permission_message())
        C.die("apply.js did not finish:\n" + err.strip())
    s = summary
    line = "%s: %d ok, %d skipped, %d failed (of %d)" % ("DRY RUN" if s["dry"] else "Done", s["ok"], s["skipped"], s["failed"], s["total"])
    print("\n" + line)
    bits = ["%d %s" % (v, k) for k, v in sorted(s["by_op"].items())]
    if bits:
        print("  " + ", ".join(bits))
    if not s["dry"]:
        C.metric_add(W, "deleted", "Deleted", s.get("deleted", 0))
        C.metric_add(W, "merged", "Merged", s.get("merged_groups", 0))
        C.metric_add(W, "photos", "Photos added", s.get("photos", 0))
        if s.get("people") is not None:
            C.state(W, "count", "now", s["people"])
        C.state(W, "log", "Applied %s: %s%s" % (name, ", ".join(bits) or "no changes", (" - %d failed" % s["failed"]) if s["failed"] else ""))
        print("  journal: %s" % journal)
        print("  contacts now: %s" % s.get("people"))
        print("\n" + SYNC_NOTE)
    sys.exit(1 if s["failed"] else 0)


if __name__ == "__main__":
    main()
