#!/usr/bin/env python3
"""Put the combined change counts on the review's Submit button (Phase 4: "the click is the confirmation").

    label_submit.py --workspace W [--review polish] [--triage icloud-triage|none] [--print]

Builds the ops IN MEMORY from the current decisions (triage deletes + the review's merges/renames/numbers/...; items the user has
not touched use their defaults, exactly as build_ops.py does), counts them, and writes e.g.

    "Apply: delete 255 · merge 18 · rename 85 · fix 214 numbers"

into reviews/<review>.json -> submit_label, and, when deletes ride along, adds "Also applies the N deletes you marked while sorting. A backup
exists and every change can be undone." to the subtitle (atomic write; nothing else in the file changes; safe to run repeatedly). Nothing is applied and no ops file is written.
Run it AFTER every `analyze.py --only review` (that rewrites the file and resets the label), and again if you rebuild the review.
Use the venv python (needs `phonenumbers`).  --print shows the label without writing it.
"""
import argparse, json, os, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "contacts"))
sys.path.insert(0, str(HERE))
import common as C
import build_ops as B


def count_ops(triage_ops, review_ops):
    """-> ordered list of (key, n) from the two op lists. Merge donors are counted as merges, not deletes."""
    dels = sum(1 for o in triage_ops if o["op"] == "delete")
    dels += sum(1 for o in review_ops if o["op"] == "delete" and not str(o.get("reason", "")).startswith("merged into"))
    merges = sum(1 for o in review_ops if o["op"] == "merge")
    renames = sum(1 for o in review_ops if o["op"] == "update" and o.get("set"))
    numbers = sum(len(o.get("map") or {}) + (1 if o.get("dedupe") else 0) for o in review_ops if o["op"] == "phones")
    other = sum(1 for o in review_ops if o["op"] == "update" and not o.get("set"))
    other += sum(len(o.get("phones") or []) + len(o.get("urls") or []) for o in review_ops if o["op"] == "remove")
    other += sum(1 for o in review_ops if o["op"] == "add")
    return [("delete", dels), ("merge", merges), ("rename", renames), ("numbers", numbers), ("other", other)]


def make_label(counts):
    fmt = {"delete": "delete %d", "merge": "merge %d", "rename": "rename %d", "numbers": "fix %d numbers", "other": "%d other fixes"}
    parts = [(fmt[k] % n) if not (k == "other" and n == 1) else "1 other fix" for k, n in counts if n]
    return ("Apply: " + " · ".join(parts)) if parts else "Looks good, continue"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws_arg(ap)
    ap.add_argument("--review", default="polish", help="review to label (default polish)")
    ap.add_argument("--triage", default="icloud-triage", help="triage deck whose deletes are counted (default icloud-triage; 'none' for a second review pass, whose deletes were already applied)")
    ap.add_argument("--print", dest="only_print", action="store_true", help="print the label, do not write it")
    a = ap.parse_args()
    W = C.ws_path(a.workspace)
    rpath = W / "reviews" / (a.review + ".json")
    rev = C.read_json(rpath)
    if not rev:
        C.die("No review %s in %s (run analyze.py --only review first)" % (a.review, W))
    deck = None if a.triage in ("", "none") else C.read_json(W / "decks" / (a.triage + ".json"))
    t_ops = B.from_deck(deck, C.read_json(W / "decisions" / (a.triage + ".json"), {}) or {}, []) if deck else []
    r_ops = B.from_review(rev, C.read_json(W / "decisions" / (a.review + ".json"), {}) or {}, [])
    counts = count_ops(t_ops, r_ops)
    label = make_label(counts)
    print(label)
    if a.only_print:
        return
    rev["submit_label"] = label
    dels = dict(counts).get("delete", 0)
    base = (rev.get("subtitle") or "").split(" Also applies the ")[0].rstrip()
    if dels:
        rev["subtitle"] = (base + " " if base else "") + "Also applies the %d deletes you marked while sorting. A backup exists and every change can be undone." % dels
    elif base != (rev.get("subtitle") or ""):
        rev["subtitle"] = base
    fd, tmp = tempfile.mkstemp(dir=rpath.parent, prefix=".tmp-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(rev, f, ensure_ascii=False, indent=1)
    os.replace(tmp, rpath)
    print("-> %s submit_label" % rpath)


if __name__ == "__main__":
    main()
