#!/usr/bin/env python3
"""Merge every W/sources/*/people.json into per-card signals: "last talked", per-source evidence, enrichment.

    combine.py --workspace W --snapshot <contacts snapshot json> [--today YYYY-MM-DD] [--recent-days 180]
                           [--sources whatsapp,imessage,...]        # default: every W/sources/*/people.json

Writes W/sources/signals.json. Output shape (documented in reference/sources.md):

{
  "generated": "...", "today": "2026-11-15", "snapshot": "contacts-<ts>.json", "name_matcher": "builtin-fallback",
  "recent_days": 180,
  "coverage": {"whatsapp": {"people": 312, "first": "2023-01-02", "last": "2026-11-14", "role": "activity"}, ...},
  "sources":  {"whatsapp": {"people": 312, "matched_cards": 140, "by_phone": 130, "by_email": 0, "by_name": 10, "ambiguous": 2,
                            "unmatched_with_activity": 90}},
  "summary":  {"cards": 422, "recent": 120, "stale": 80, "weak": 20, "none": 202, "suggest_delete": 202},
  "cards": {
    "<card id>": {
      "name": "Anna Petrova",
      "signal": "recent" | "stale" | "weak" | "none",        # activity within --recent-days / older / only weak (LinkedIn, one-way) / nothing
      "last_contact_any": "2026-10-02" | null,                 # latest activity in ANY source (one-way inbound included)
      "last_contact_two_way": "2026-09-20" | null,             # latest where you also replied / answered
      "last_source": "whatsapp" | null, "days_since": 44 | null, "human": "6 weeks ago on WhatsApp" | null,
        # last_source / days_since / human describe last_contact_two_way when it exists, otherwise last_contact_any (then human ends
        # with ", one-way (you never replied)" and deck_field starts with "Last contact:" instead of "Last talked:")
      "deck_field": {"icon": "clock", "text": "Last talked: 6 weeks ago on WhatsApp"} | null,     # drop straight into a deck card's fields[]
      "evidence": [{"source": "whatsapp", "last_contact": "2026-10-02", "count": 212, "how": "phone"|"email"|"name",
                    "two_way": true, "keys": ["+44..."], "first_contact": "2023-01-02"|null}],
      "enrich": {"company": "...", "position": "...", "url": "...", "from": "linkedin", "how": "email|name",
                 "fill": {"org": "...", "job": "..."}} | null,   # fill = only the fields the card has empty
      "suggest": "delete" | null, "reason": "No chat, text or call found in WhatsApp, iMessage"
    }
  },
  "unmatched": {"whatsapp": [{"key": "+44...", "names": [...], "last_contact": "...", "count": 12}, ...]}   # activity but no card
}

`suggest: delete` is only emitted when at least one ACTIVITY source was loaded AND the card has no evidence of any kind
(name-only matches count as evidence: when unsure the card is kept). It is a soft hint - the UI never auto-applies it, and
business/service numbers (dentist, landlord) legitimately have no chat history.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

LABEL = {"whatsapp": "WhatsApp", "imessage": "iMessage/SMS", "telegram": "Telegram", "calls": "call history", "signal": "Signal", "linkedin": "LinkedIn"}
VIA = {"whatsapp": "on WhatsApp", "imessage": "by text", "telegram": "on Telegram", "calls": "by phone", "signal": "on Signal", "linkedin": "on LinkedIn"}


HOW_RANK = {"phone": 0, "email": 1, "name": 2}


def label(src):
    return LABEL.get(src, src.capitalize())


def person_phone_keys(p):
    ks = {C.last10(x) for x in p.get("phones") or []}
    key = p.get("key") or ""
    if key.startswith("tel:"):
        ks.add(C.last10(key[4:]))
    elif key.startswith("+"):
        ks.add(C.last10(key))
    ks.discard(None)
    return ks


def main():
    ap = argparse.ArgumentParser(description="Merge people sources into per-card signals (sources/signals.json)")
    ap.add_argument("--workspace", "-w", default="~/ContactsCleanup")
    ap.add_argument("--snapshot", help="contacts snapshot JSON (default newest W/snapshot/contacts-*.json)")
    ap.add_argument("--today", help="override today (YYYY-MM-DD), for tests")
    ap.add_argument("--recent-days", type=int, default=180)
    ap.add_argument("--sources", help="comma list of source folders to use (default: all with a people.json)")
    a = ap.parse_args()

    W = C.workspace(a.workspace)
    today = C.parse_day(a.today) or date.today()
    snap = Path(a.snapshot).expanduser() if a.snapshot else C.latest_snapshot(W)
    if not snap or not snap.exists():
        C.die("No contacts snapshot (pass --snapshot).")
    cards = C.load_snapshot(snap)
    by_id = {c["id"]: c for c in cards}

    wanted = set(a.sources.split(",")) if a.sources else None
    srcs = {}
    for f in sorted((W / "sources").glob("*/people.json")):
        name = f.parent.name
        if wanted and name not in wanted:
            continue
        people, meta = C.load_people_file(f)
        if people is None:
            continue
        srcs[name] = (people, meta)
    if not srcs:
        C.die("No W/sources/*/people.json found. Run the source readers first (whatsapp/read.py, sources/imessage.py, ...).")

    byphone, byemail = {}, {}
    for c in cards:
        for p in C.card_phones(c):
            k = C.last10(p)
            if k:
                byphone.setdefault(k, set()).add(c["id"])
        for e in C.card_emails(c):
            byemail.setdefault(e, set()).add(c["id"])
    nm = C.name_matcher()
    idx, keys = nm.index((c["id"], [n for n in {C.card_name(c), c.get("nick") or "", " ".join(x for x in (c.get("first"), c.get("last")) if x)} if n]) for c in cards)

    ev = {}  # (card id, source) -> aggregated evidence
    stats, coverage, unmatched = {}, {}, {}
    for sname, (people, meta) in srcs.items():
        st = {"people": len(people), "matched_cards": 0, "by_phone": 0, "by_email": 0, "by_name": 0, "ambiguous": 0, "unmatched_with_activity": 0}
        stats[sname] = st
        matched_cards = set()
        lasts = [p["last_contact"] for p in people if p.get("last_contact")]
        role = "activity" if lasts else "enrichment"
        cov = (meta.get("counts") or meta)
        coverage[sname] = {"people": len(people), "role": role,
                           "first": cov.get("coverage_first_message") or (min(lasts) if lasts else None),
                           "last": cov.get("coverage_last_message") or (max(lasts) if lasts else None)}
        for p in people:
            hits, how = set(), None
            for k in person_phone_keys(p):
                hits |= byphone.get(k, set())
            if hits:
                how = "phone"
            if not hits:
                for e in p.get("emails") or []:
                    hits |= byemail.get(C.clean_email(e) or "", set())
                if hits:
                    how = "email"
            if not hits:
                nh = nm.find(p.get("names") or [], idx, keys)
                if len(nh) == 1:
                    hits, how = nh, "name"
                elif len(nh) > 1:
                    st["ambiguous"] += 1
            if not hits:
                if p.get("last_contact"):
                    st["unmatched_with_activity"] += 1
                    unmatched.setdefault(sname, []).append({"key": p["key"], "names": p.get("names", [])[:3], "last_contact": p["last_contact"], "count": p.get("count")})
                continue
            st["by_" + how] += 1
            ex = p.get("extra") or {}
            for cid in hits:
                e = ev.setdefault((cid, sname), {"source": sname, "last_contact": None, "count": 0, "how": how, "two_way": False, "keys": [], "first_contact": None, "_extra": []})
                e["last_contact"] = C.max_day(e["last_contact"], p.get("last_contact"))
                e["first_contact"] = C.min_day(e["first_contact"], ex.get("first_contact"))
                e["count"] += p.get("count") or 0
                e["two_way"] = e["two_way"] or (p.get("last_contact") is not None and not ex.get("one_way"))
                e["keys"].append(p["key"])
                if e["how"] == "name" and how != "name":
                    e["how"] = how  # a confident match upgrades the evidence
                if ex.get("company") or ex.get("position"):
                    e["_extra"].append((ex, how, p))
                matched_cards.add(cid)
        st["matched_cards"] = len(matched_cards)

    activity_sources = [s for s, c in coverage.items() if c["role"] == "activity"]
    out_cards, summary = {}, {"cards": len(cards), "recent": 0, "stale": 0, "weak": 0, "none": 0, "suggest_delete": 0}
    for c in cards:
        cid = c["id"]
        evid = [e for (i, _s), e in sorted(ev.items(), key=lambda kv: kv[0][1]) if i == cid]
        act = [e for e in evid if e["last_contact"]]
        any_last = max((e["last_contact"] for e in act), default=None)
        tw_last = max((e["last_contact"] for e in act if e["two_way"]), default=None)
        # what the card shows: the latest TWO-WAY contact when there is one, else the latest one-way contact
        shown = tw_last or any_last
        best = None
        if act:
            top = [e for e in act if e["last_contact"] == shown and (e["two_way"] or not tw_last)]
            top.sort(key=lambda e: (e["how"] == "name", -e["count"]))
            best = top[0]
        days = (today - C.parse_day(shown)).days if shown else None
        if any_last and tw_last and (today - C.parse_day(tw_last)).days <= a.recent_days:
            signal = "recent"
        elif any_last and tw_last:
            signal = "stale"
        elif evid:
            signal = "weak"  # one-way inbound only, or enrichment-only evidence (e.g. a LinkedIn connection)
        else:
            signal = "none"
        human = ("%s %s" % (C.ago(days), VIA.get(best["source"], "on " + label(best["source"])))) if best else None
        if human and best["how"] == "name":
            human += " (matched by name)"
        one_way_only = bool(best) and not tw_last
        if human and one_way_only:
            human += ", one-way (you never replied)"
        enrich = None
        for e in evid:
            for ex, how, p in e.pop("_extra", []) or []:
                if enrich is None or HOW_RANK[how] < HOW_RANK[enrich["how"]]:
                    fill = {}
                    if ex.get("company") and not (c.get("org") or "").strip():
                        fill["org"] = ex["company"]
                    if ex.get("position") and not (c.get("job") or "").strip():
                        fill["job"] = ex["position"]
                    enrich = {"company": ex.get("company"), "position": ex.get("position"), "url": ex.get("url"), "from": e["source"], "how": how, "fill": fill}
        for e in evid:
            e.pop("_extra", None)
            e["keys"] = sorted(set(e["keys"]))[:5]
        suggest = reason = None
        if signal == "none" and activity_sources:
            suggest, reason = "delete", "No chat, text or call found in " + ", ".join(label(s) for s in activity_sources)
            summary["suggest_delete"] += 1
        summary[signal] += 1
        out_cards[cid] = {
            "name": C.card_name(c), "signal": signal, "last_contact_any": any_last, "last_contact_two_way": tw_last,
            "last_source": best["source"] if best else None, "days_since": days, "human": human,
            "deck_field": ({"icon": "clock", "text": ("Last contact: " if one_way_only else "Last talked: ") + human} if human else None),
            "evidence": evid, "enrich": enrich, "suggest": suggest, "reason": reason,
        }

    out = {"generated": C.now_iso(), "today": today.isoformat(), "snapshot": snap.name, "name_matcher": nm.origin,
           "recent_days": a.recent_days, "coverage": coverage, "sources": stats, "summary": summary, "cards": out_cards, "unmatched": unmatched}
    path = W / "sources" / "signals.json"
    C.atomic_write_json(path, out)
    print("signals: %d cards, sources %s (activity: %s) -> %s" % (len(cards), ", ".join(srcs), ", ".join(activity_sources) or "none", path))
    for s, st in stats.items():
        print("  %-10s people %-5d matched cards %-4d (phone %d, email %d, name %d) ambiguous %d, activity with no card %d" % (
            s, st["people"], st["matched_cards"], st["by_phone"], st["by_email"], st["by_name"], st["ambiguous"], st["unmatched_with_activity"]))
    print("  summary:", ", ".join("%s %d" % (k, v) for k, v in summary.items() if k != "cards"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
