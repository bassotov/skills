#!/usr/bin/env python3
"""Turn the user's answers into an ops file (reference/contracts.md) and print a dry summary.

    build_ops.py --workspace W --from <deck-or-review-name> [--out ops/<name>.json]

  --from icloud-triage   decks/icloud-triage.json + decisions/icloud-triage.json  -> a delete op per card marked "delete"
  --from polish          reviews/polish.json   + decisions/polish.json            -> merge / update / phones / add / remove / delete ops
Items the user never touched fall back to the review file's `default`, so a user who just presses Apply gets the defaults.
Nothing is applied here: run `contacts/apply.py --ops <file> --dry-run` to preview, then without --dry-run.

Optional fields this script emits beyond the contract (all understood by contacts/apply.js):
  update.clean_note   true   strip "read-only" boilerplate / a note that just repeats the name (runs AFTER merges, so merged notes survive)
  update.note_append  str    add a line to the note instead of replacing it
  delete.reason / delete.name   informational labels
"""
import argparse, collections, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "contacts"))
import common as C
import phones as P


def sec_state(dec, section, item):
    d = ((dec.get("sections") or {}).get(section) or {}).get(item["id"]) or {}
    return d


def from_deck(deck, dec, summary):
    d = (dec.get("decisions") or {})
    byid = {c["id"]: c for c in deck["cards"]}
    ops, cnt, per_bucket = [], collections.Counter(), collections.Counter()
    for cid, act in d.items():
        if cid in byid:
            cnt[act] += 1
            if act == "delete":
                ops.append({"op": "delete", "id": cid, "name": byid[cid]["title"], "reason": "triage: " + byid[cid]["bucket"]})
                per_bucket[byid[cid]["bucket"]] += 1
    undecided = len(byid) - sum(cnt.values())
    summary += ["Deck %s: %d cards" % (deck["name"], len(byid)),
                "  keep %d, delete %d, not sure %d, undecided %d (undecided and 'not sure' cards are left untouched)" % (cnt["keep"], cnt["delete"], cnt["unsure"], undecided)]
    if per_bucket:
        summary.append("  deletes by pile: " + ", ".join("%s %d" % (k, v) for k, v in per_bucket.most_common()))
    return ops


def from_review(rev, dec, summary):
    S = {s["key"]: s for s in rev["sections"]}
    region = rev.get("region") or "US"
    ops = []
    merge_into = {}       # survivor -> [donors]
    donor_of = {}         # donor -> survivor
    titles = {}
    # ---- merges
    n_merge_on = n_merge_off = 0
    for it in (S.get("merges") or {}).get("items", []):
        st = sec_state(dec, "merges", it)
        on = st.get("on", it.get("default", False))
        ids = [c["id"] for c in it["cards"]]
        for c in it["cards"]:
            titles[c["id"]] = c["title"]
        if not on or len(ids) < 2:
            n_merge_off += 1; continue
        surv = st.get("survivor") or it["survivor"]
        if surv not in ids:
            surv = it["survivor"]
        donors = [i for i in ids if i != surv]
        merge_into[surv] = donors
        for d in donors:
            donor_of[d] = surv
        n_merge_on += 1
    tgt = lambda cid: donor_of.get(cid, cid)

    upd = collections.OrderedDict()   # id -> {"set": {...}, "clean_note": bool, "note_append": [..]}
    def U(cid):
        return upd.setdefault(cid, {"set": {}, "clean_note": False, "note_append": []})
    # ---- renames
    n_ren = 0
    for it in (S.get("renames") or {}).get("items", []):
        st = sec_state(dec, "renames", it)
        if not st.get("on", it.get("default", True)) or it["id"] in donor_of:
            continue
        v = dict(it["values"]); v.update(st.get("values") or {})
        U(it["id"])["set"].update({k: v.get(k, "") for k in ("first", "last", "org")}); n_ren += 1
    # ---- junk notes / outlook links
    n_notes = 0
    rm_urls = collections.defaultdict(list)
    for it in (S.get("junk-notes") or {}).get("items", []):
        st = sec_state(dec, "junk-notes", it)
        if not st.get("on", it.get("default", True)):
            continue
        cid = it["id"].split("|")[0]
        if it.get("kind") == "url":
            rm_urls[tgt(cid)].append(it["before"]); n_notes += 1
        elif cid not in donor_of:
            U(cid)["clean_note"] = True; n_notes += 1
    # ---- telegram @id links
    n_tg = 0
    for it in (S.get("tg-links") or {}).get("items", []):
        st = sec_state(dec, "tg-links", it)
        if st.get("on", it.get("default", True)):
            rm_urls[tgt(it["id"].split("|")[0])].append(it["before"]); n_tg += 1
    # ---- phones
    pmap = collections.defaultdict(dict)
    dedupe_on = collections.defaultdict(bool)
    n_fmt = n_dup = 0
    for it in (S.get("phones") or {}).get("items", []):
        st = sec_state(dec, "phones", it)
        if not st.get("on", it.get("default", True)):
            continue
        cid = tgt(it["id"].split("|")[0])
        if it.get("dup"):
            dedupe_on[cid] = True; n_dup += 1
        else:
            pmap[cid][it["before"]] = it["after"]; n_fmt += 1
    # ---- corporate numbers
    rm_phones = collections.defaultdict(list)
    n_corp = 0
    for it in (S.get("corp-numbers") or {}).get("items", []):
        st = sec_state(dec, "corp-numbers", it)
        if st.get("on", it.get("default", False)):
            rm_phones[tgt(it["id"].split("|")[0])].append(it["before"]); n_corp += 1
    # ---- details
    adds = collections.defaultdict(list)
    dels = []
    n_det = n_det_del = 0
    for it in (S.get("details") or {}).get("items", []):
        st = sec_state(dec, "details", it)
        cid = it["id"]
        if cid in donor_of:
            continue
        titles[cid] = it["label"]
        if st.get("delete"):
            if cid in merge_into:
                summary.append("  warning: '%s' is the survivor of a merge, so its Delete tick was ignored" % it["label"])
            else:
                dels.append((cid, "details: asked to delete")); n_det_del += 1
            continue
        v = {k: (x or "").strip() for k, x in (st.get("values") or {}).items()}
        if not any(v.values()):
            continue
        n_det += 1
        if v.get("first"):
            U(cid)["set"]["first"] = v["first"]
        if v.get("last"):
            U(cid)["set"]["last"] = v["last"]
        if v.get("note"):
            U(cid)["note_append"].append(v["note"])
        if v.get("phone"):
            p = P.parse_number(v["phone"], region)
            adds[cid].append({"label": "mobile", "value": p.new if p.valid else v["phone"]})

    # ---- assemble in contract order: merge -> update -> phones -> add/remove -> delete
    for surv, donors in merge_into.items():
        ops.append({"op": "merge", "into": surv, "from": donors})
    for cid, u in upd.items():
        if cid in donor_of or not (u["set"] or u["clean_note"] or u["note_append"]):
            continue
        op = {"op": "update", "id": cid}
        if u["set"]:
            op["set"] = u["set"]
        if u["clean_note"]:
            op["clean_note"] = True
        if u["note_append"]:
            op["note_append"] = "\n".join(u["note_append"])
        ops.append(op)
    for cid in list(pmap) + [c for c in dedupe_on if c not in pmap]:
        ops.append({"op": "phones", "id": cid, "map": pmap.get(cid, {}), "dedupe": bool(dedupe_on.get(cid))})
    for cid, ph in adds.items():
        ops.append({"op": "add", "id": cid, "phones": ph})
    for cid in dict.fromkeys(list(rm_urls) + list(rm_phones)):
        op = {"op": "remove", "id": cid}
        if rm_phones.get(cid):
            op["phones"] = rm_phones[cid]
        if rm_urls.get(cid):
            op["urls"] = list(dict.fromkeys(rm_urls[cid]))
        ops.append(op)
    for d, surv in donor_of.items():
        ops.append({"op": "delete", "id": d, "name": titles.get(d, ""), "reason": "merged into " + titles.get(surv, surv)})
    for cid, why in dels:
        ops.append({"op": "delete", "id": cid, "name": titles.get(cid, ""), "reason": why})

    summary += ["Review %s" % rev["name"],
                "  merges      %d groups applied (%d cards folded into another card), %d left alone" % (n_merge_on, len(donor_of), n_merge_off),
                "  renames     %d cards" % n_ren,
                "  phones      %d numbers reformatted, %d duplicate numbers removed" % (n_fmt, n_dup),
                "  junk        %d notes/links cleaned, %d redundant Telegram links removed" % (n_notes, n_tg),
                "  company numbers removed: %d" % n_corp,
                "  details     %d cards filled in, %d deleted" % (n_det, n_det_del)]
    return ops


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws_arg(ap)
    ap.add_argument("--from", dest="src", required=True, help="deck or review name (e.g. icloud-triage, polish)")
    ap.add_argument("--out", help="ops file to write (default ops/<name>.json)")
    a = ap.parse_args()
    W = C.ws_path(a.workspace)
    name = a.src
    deck = C.read_json(W / "decks" / (name + ".json"))
    rev = C.read_json(W / "reviews" / (name + ".json"))
    if not deck and not rev:
        C.die("No deck or review named '%s' in %s" % (name, W))
    dec = C.read_json(W / "decisions" / (name + ".json"), {}) or {}
    summary = []
    ops = from_deck(deck, dec, summary) if deck else from_review(rev, dec, summary)
    src = deck or rev
    out = Path(a.out) if a.out else W / "ops" / (name + ".json")
    if not out.is_absolute():
        out = W / out
    payload = {"name": name, "ops": ops}
    if src.get("snapshot"):
        payload["snapshot"] = src["snapshot"]
    C.write_json(out, payload)
    # stale-id check against the snapshot the question file was built from
    snap = src.get("snapshot")
    if snap:
        sp = Path(snap) if Path(snap).is_absolute() else W / snap
        if sp.exists():
            ids = {c["id"] for c in C.load_snapshot(sp)}
            stale = [o for o in ops for k in ("id", "into") if o.get(k) and o[k] not in ids]
            if stale:
                summary.append("  warning: %d op(s) refer to cards that are not in the snapshot (stale answers?)" % len(stale))
    print("\n".join(summary))
    cnt = collections.Counter(o["op"] for o in ops)
    print("\nOps file: %s  (%d ops: %s)" % (out, len(ops), ", ".join("%d %s" % (v, k) for k, v in sorted(cnt.items())) or "nothing to do"))
    print("Preview:  apply.py --workspace %s --ops %s --dry-run" % (W, out))


if __name__ == "__main__":
    main()
