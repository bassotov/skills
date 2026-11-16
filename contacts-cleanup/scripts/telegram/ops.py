#!/usr/bin/env python3
"""Turn the user's Telegram decisions into an ops file (contract: reference/contracts.md "Ops").

    ops.py --workspace W --from telegram-people [--names-review] [--snapshot contacts.json]
    ops.py --workspace W --from telegram-new-people        # after the optional names review
    ops.py --workspace W --from telegram-links
    ops.py --workspace W --from telegram-photos

Writes W/ops/<from>.json (telegram-new-people writes ops/telegram-people.json) and prints counts by op. Apply with contacts/apply.py (dry run first).

telegram-people   decisions/telegram-people.json ("tg:<key>": keep|delete|unsure). For every "keep":
                    - if the person already IS a card (link / number / loose name match, unique) -> `add` op
                      (missing number + Telegram link) instead of a duplicate;
                    - otherwise `create` with an English name (Cyrillic transliterated; a one-word Cyrillic
                      name is kept as nickname; the Telegram name is kept in the note when it was changed),
                      number in +international format and the Telegram link.
                  --names-review writes reviews/telegram-new-people.json (editable names) instead of ops;
                  after the user submits it run --from telegram-new-people.
telegram-links    toggles in reviews/telegram-links.json (defaults apply to untouched items): add links, remove
                  reassigned numbers, split cards in two.
telegram-photos   gallery minus the photos the user marked "remove" -> `photo` ops (JPEG <=512 px, only_if_empty).
"""
import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402
import _names as N  # noqa: E402
from _attach import CardIndex  # noqa: E402



class Ctx:
    def __init__(self, W, snapshot=None):
        self.W = W
        self.people = C.load_people(W)["people"]
        self.matches = C.read_json(C.src_dir(W) / "matches.json") or {}
        snap = Path(snapshot).expanduser() if snapshot else (C.latest_snapshot(W) or
                                                             Path(self.matches.get("meta", {}).get("snapshot", "")))
        if not snap or not snap.exists():
            C.die("No contacts snapshot found (run contacts/export.py, or pass --snapshot).")
        self.snapshot = snap
        self.cards = C.load_snapshot(snap)
        self.cmap = {c["id"]: c for c in self.cards}
        prev = defaultdict(list)
        for pp in self.matches.get("meta", {}).get("previous", []):
            if Path(pp).exists():
                for c in C.load_snapshot(pp):
                    prev[c["id"]].append(c)
        self.index = CardIndex(self.cards, prev)


def propose_names(p, last_chat=True):
    """-> dict(first,last,org,nick,note) for a NEW card made from a Telegram person."""
    raw = C.best_name(p)
    first, last, org = N.english_parts(raw)
    if not (first or last):
        first = p["usernames"][0] if p["usernames"] else C.fmt_phone(C.person_phones(p)[0]) if C.person_phones(p) else "Telegram contact"
    nick = raw if (N.has_cyrillic(raw) and len(raw.split()) == 1) else ""   # one-word Russian name = how you call them
    note = "From Telegram"
    orig = (p["names"] or [""])[0].strip()
    if orig and orig != " ".join(x for x in (first, last) if x) and orig != nick:
        note += f' (Telegram name: "{orig}")'
    if last_chat and p["last_chat"]:
        note += f", last chat {p['last_chat']}"
    return {"first": first, "last": last, "org": org, "nick": nick, "note": note}


def tg_link(p):
    u = C.tg_url(p)
    return [{"label": "Telegram", "value": u}] if u else []


def add_op(card, p):
    """`add` op for an existing card, or None when it already has everything."""
    have_ph = {C.pkey(x) for x in card["phones"]}
    have_tg = {C.parse_tg_url(u) for u in card["urls"]}
    phones = [{"label": "mobile", "value": C.fmt_phone(x)} for x in C.person_phones(p)
              if C.pkey(x) and C.pkey(x) not in have_ph]
    urls = [u for u in tg_link(p) if C.parse_tg_url(u["value"]) not in have_tg]
    if urls and any(t and t[0] == "user" for t in have_tg) and urls[0]["value"].startswith("tg://"):
        urls = []  # card already has a username link; don't add the weaker id link
    if not phones and not urls:
        return None
    return {"op": "add", "id": card["id"], "phones": phones, "emails": [], "urls": urls}


def create_op(ctx, p, names):
    phones, skipped = [], 0
    for x in C.person_phones(p):
        if not ctx.index.phone_owner(x):
            phones.append({"label": "mobile", "value": C.fmt_phone(x)})
        else:   # a number already on another card is not copied (probably reassigned)
            skipped += 1
    if skipped:
        names = dict(names, note=names["note"] + " (number already on another card, not copied)")
    return {"op": "create", "ref": "tg" + p["key"], "set": names, "phones": phones, "urls": tg_link(p)}


# ------------------------------------------------------------------ telegram-people
def kept_people(W, ctx):
    dec = C.decisions(W, "telegram-people").get("decisions", {})
    if not dec:
        C.die("No decisions/telegram-people.json yet - the user hasn't swiped.")
    keys = [k.split(":", 1)[1] for k, v in dec.items() if v == "keep" and k.startswith("tg:")]
    missing = [k for k in keys if k not in ctx.people]
    return [ctx.people[k] for k in keys if k in ctx.people], len(missing), Counter(dec.values())


def people_plan(W, ctx):
    kept, missing, tally = kept_people(W, ctx)
    attach, create = [], []
    for p in kept:
        hit = ctx.index.find(p)
        (attach if hit else create).append((p, hit))
    return attach, create, missing, tally


def ops_people(W, ctx, overrides=None):
    attach, create, missing, tally = people_plan(W, ctx)
    ops, skipped_attach, skipped_off = [], 0, 0
    for p, (card, _how) in attach:
        o = add_op(card, p)
        if o:
            ops.append(o)
        else:
            skipped_attach += 1
    for p, _ in create:
        names = propose_names(p)
        if overrides is not None:
            ov = overrides.get("tg:" + p["key"])
            if ov is not None and not ov["on"]:
                skipped_off += 1
                continue
            if ov and ov["values"]:
                names.update({k: (ov["values"].get(k) or "").strip() for k in ("first", "last", "org", "nick")
                              if k in ov["values"]})
        ops.append(create_op(ctx, p, names))
    photos = W / "media" / "photos"
    n_photo = 0
    for o_ in list(ops):
        pid = None
        if o_["op"] == "create":
            pid, target = ctx.people[o_["ref"][2:]].get("id"), o_["ref"]
        elif o_["op"] == "add":
            pid, target = next((p.get("id") for p, (c, _h) in attach if c["id"] == o_["id"]), None), o_["id"]
        if pid and (photos / f"{pid}.jpg").exists() and not (ctx.cmap.get(target) or {}).get("has_photo"):
            ops.append({"op": "photo", "id": target, "file": str(photos / f"{pid}.jpg"), "only_if_empty": True})
            n_photo += 1
    stats = {"kept": len(attach) + len(create), "photos": n_photo, "attached_to_existing": len(attach) - skipped_attach,
             "already_complete": skipped_attach, "created": len(create) - skipped_off,
             "unticked_in_names_review": skipped_off, "kept_but_missing_from_people_json": missing}
    return ops, stats


def names_review(W, ctx):
    attach, create, missing, tally = people_plan(W, ctx)
    items = []
    for p, _ in create:
        n = propose_names(p)
        sub = " · ".join(x for x in ((("@" + p["usernames"][0]) if p["usernames"] else ""),
                                      " / ".join(C.fmt_phone(x) for x in C.person_phones(p)[:2])) if x)
        items.append({"id": "tg:" + p["key"], "default": True, "label": (p["names"] or ["?"])[0], "sub": sub,
                      "why": "", "values": {k: n[k] for k in ("first", "last", "org", "nick")}})
    if not items:
        return None, len(attach)
    rv = {"name": "telegram-new-people", "title": "Names for the new contacts",
          "subtitle": "These people will be created as new contacts. Fix any name, or untick to skip someone.",
          "submit_label": f"Add {len(items)} contacts",
          "sections": [{"key": "names", "type": "edit", "title": "New contacts",
                        "hint": "English letters; a Russian one-word name is kept as the nickname.",
                        "columns": [{"key": "first", "label": "First"}, {"key": "last", "label": "Last"},
                                    {"key": "org", "label": "Company / note"}, {"key": "nick", "label": "Nickname"}],
                        "items": items}]}
    C.write_json(W / "reviews" / "telegram-new-people.json", rv)
    return rv, len(attach)


# ------------------------------------------------------------------ telegram-links
def sm(u):
    """urls_matching is a case-insensitive SUBSTRING in apply.js (regex only with a 're:' prefix)."""
    return u if u and not u.startswith("re:") else None


def ops_links(W, ctx):
    rv = C.read_json(W / "reviews" / "telegram-links.json")
    if not rv:
        C.die("No reviews/telegram-links.json - run build.py first.")
    st = C.review_state(rv, C.decisions(W, "telegram-links"))
    adds, removes, creates = defaultdict(list), [], []
    removed_phones = defaultdict(list)
    seen = set()
    for sec in rv["sections"]:
        for it in sec["items"]:
            if not st[sec["key"]][it["id"]]["on"]:
                continue
            d = it["data"]
            if sec["key"] in ("links", "name_links", "ambiguous"):
                for m in d.get("remove_urls_matching", []):
                    if sm(m):
                        removes.append({"op": "remove", "id": d["card"], "urls_matching": m})
                for u in d["add"]:
                    if (d["card"], u["value"]) not in seen:
                        seen.add((d["card"], u["value"]))
                        adds[d["card"]].append(u)
            elif sec["key"] == "reassigned":
                removed_phones[d["card"]] += d["phones"]
            elif sec["key"] == "split":
                card = ctx.cmap.get(d["card"])
                for mv in d["moves"]:
                    p = ctx.people[mv["person"]]
                    names = propose_names(p, last_chat=False)
                    names["note"] += f', split from "{card["name"] if card else "another card"}"'
                    creates.append({"op": "create", "ref": f"split{mv['person']}", "set": names,
                                    "phones": [{"label": "mobile", "value": x} for x in mv["phones"]],
                                    "urls": tg_link(p)})
                    removed_phones[d["card"]] += mv["phones"]
                    for u in mv["urls"]:
                        if sm(u):
                            removes.append({"op": "remove", "id": d["card"], "urls_matching": u})
    ops = []
    for cid, ph in removed_phones.items():
        if ph:
            ops.append({"op": "remove", "id": cid, "phones": sorted(set(ph))})
    ops += removes
    for cid, urls in adds.items():
        ops.append({"op": "add", "id": cid, "phones": [], "emails": [], "urls": urls})
    ops += creates
    return ops, {"cards_with_links": len(adds), "phones_removed_from_cards": sum(1 for v in removed_phones.values() if v),
                 "split_new_cards": len(creates), "url_removals": len(removes)}


# ------------------------------------------------------------------ telegram-photos
def ops_photos(W):
    g = C.read_json(W / "galleries" / "telegram-photos.json")
    if not g:
        C.die("No galleries/telegram-photos.json - run photos.py first.")
    dec = C.decisions(W, "telegram-photos").get("decisions", {})
    ops, removed, missing = [], 0, 0
    from photos import MAX_BYTES, normalize_jpeg
    for it in g["items"]:
        if dec.get(it["id"]) == "remove":
            removed += 1
            continue
        f = C.abs_media(W, it["src"])
        if not f.exists():
            missing += 1
            continue
        if f.stat().st_size > MAX_BYTES * 1.25:   # guard: never hand apply.js a heavy file
            tmp = f.with_suffix(".tmp.jpg")
            if normalize_jpeg(f, tmp):
                tmp.replace(f)
        ops.append({"op": "photo", "id": it["id"], "file": str(f), "only_if_empty": True})
    return ops, {"photos": len(ops), "removed_by_user": removed, "missing_files": missing}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws(ap)
    ap.add_argument("--from", dest="src", required=True,
                    choices=["telegram-people", "telegram-new-people", "telegram-links", "telegram-photos"])
    ap.add_argument("--names-review", action="store_true", help="(telegram-people) ask the user to check names first")
    ap.add_argument("--snapshot")
    ap.add_argument("--out", help="ops file name (default: same as --from)")
    a = ap.parse_args()
    W = C.workspace(a.workspace)
    name = a.out or ("telegram-people" if a.src == "telegram-new-people" else a.src)
    if a.src == "telegram-photos":
        ops, stats = ops_photos(W)
    else:
        ctx = Ctx(W, a.snapshot)
        if a.src == "telegram-people" and a.names_review:
            rv, n_attach = names_review(W, ctx)
            if rv:
                print(f"reviews/telegram-new-people.json written: {len(rv['sections'][0]['items'])} new contacts to name "
                      f"({n_attach} will attach to existing cards). Ask the user, then run --from telegram-new-people.")
                return
            print("No new contacts need names; building ops directly.")
            ops, stats = ops_people(W, ctx)
        elif a.src == "telegram-people":
            ops, stats = ops_people(W, ctx)
        elif a.src == "telegram-new-people":
            rv = C.read_json(W / "reviews" / "telegram-new-people.json")
            if not rv:
                C.die("No reviews/telegram-new-people.json - run --from telegram-people --names-review first.")
            st = C.review_state(rv, C.decisions(W, "telegram-new-people"))["names"]
            ops, stats = ops_people(W, ctx, overrides=st)
        else:
            ops, stats = ops_links(W, ctx)
    C.write_json(W / "ops" / f"{name}.json", {"name": name, "ops": ops})
    cnt = Counter(o["op"] for o in ops)
    print(f"ops/{name}.json: {len(ops)} ops  " + "  ".join(f"{k}={v}" for k, v in sorted(cnt.items())))
    print("  " + "  ".join(f"{k}={v}" for k, v in stats.items()))


if __name__ == "__main__":
    main()
