#!/usr/bin/env python3
"""Link Telegram people to address-book cards.

    match.py --workspace W [--snapshot contacts.json] [--previous older.json ...] [--people people.json]

Evidence, strongest first (a person is linked by the FIRST kind that finds a card):
  url    the card already has t.me/<username>, t.me/@id123 or tg://user?id=123 for this person
  phone  same number (last 10 digits). If the Telegram name has nothing in common with the card -> "reassigned"
  name   canonical name match (Cyrillic transliteration + diminutives), using the card's current name, its
         ORIGINAL pre-rename name from older snapshots, and its nickname. Needs 2+ name parts, or a
         single word equal to the card's nickname.
Only unique matches are linked. A person matching several cards is "ambiguous"; a card matched by several
different Telegram accounts is "split" (probably two people merged into one card by mistake).

Default snapshot = newest W/snapshot/contacts-*.json; default previous = all older ones.
Writes W/sources/telegram/matches.json (shape documented at the bottom of this file) and prints a summary.
"""
import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402
import _names as N  # noqa: E402


def card_keys(card, prev_names):
    """-> (name_keys:[(key, kind)], org_keys:[key]) for a card. prev_names: [(string, kind)] from older snapshots."""
    seen, keys = set(), []

    def add(s, kind):
        k = N.key(s)
        if k and tuple(k) not in seen:
            seen.add(tuple(k))
            keys.append((k, kind))
    add(card["name"], "name")
    add((card["first"] + " " + card["last"]).strip(), "name")
    add(card["nick"], "nick")
    for s, kind in prev_names:
        add(s, kind)
    org = [k for k in (N.key(card["org"]),) if k]
    return keys, org


def compute(people, cards, prev_cards=None, log=None):
    """people: {key: person}; cards: normalized cards; prev_cards: {id: [card,...]} older versions."""
    prev_cards = prev_cards or {}
    cid_card = {c["id"]: c for c in cards}
    ckeys, corg = {}, {}
    for c in cards:
        pn = []
        for old in prev_cards.get(c["id"], []):
            pn += [(old["name"], "prev"), (old["nick"], "nick")]
        ckeys[c["id"]], corg[c["id"]] = card_keys(c, pn)

    # indexes
    by_phone, by_user, by_uid = defaultdict(set), defaultdict(set), defaultdict(set)
    for c in cards:
        for ph in c["phones"]:
            k = C.pkey(ph)
            if k:
                by_phone[k].add(c["id"])
        for u in c["urls"]:
            t = C.parse_tg_url(u)
            if t and t[0] == "user":
                by_user[t[1]].add(c["id"])
            elif t:
                by_uid[t[1]].add(c["id"])

    flat = [(cid, ck) for cid, ks in ckeys.items() for ck, _kind in ks]

    def name_cands(pkeys):
        out = set()
        for cid, ck in flat:
            for pk in pkeys:
                if (len(ck) >= 2 and len(pk) >= 2 and N.same(pk, ck)) or \
                        (len(ck) == 1 and len(pk) == 1 and ck == pk and len(ck[0]) >= 4):
                    out.add(cid)
                    break
        return out

    status, cands = {}, {}   # person key -> status dict ; person key -> [(card_id, method, extra)]
    reassigned = []
    for key, p in people.items():
        pkeys = C.person_key_names(p)
        url_c = set()
        for u in p["usernames"]:
            url_c |= by_user.get(u.lower(), set())
        if p.get("id"):
            url_c |= by_uid.get(int(p["id"]), set())
        pks = C.person_pkeys(p)
        phone_c = set()
        for pk_ in pks:
            phone_c |= by_phone.get(pk_, set())

        if url_c:
            cands[key] = ("url", url_c)
        elif phone_c:
            if len(phone_c) == 1:
                cid = next(iter(phone_c))
                ks = [k for k, _ in ckeys[cid]] or corg[cid]
                dissimilar = bool(pkeys) and bool(ks) and not any(
                    N.similar_any(a, b) or N.loose_same(a, b) for a in pkeys for b in ks)
                if dissimilar:
                    ph = next((x for x in cid_card[cid]["phones"] if C.pkey(x) in pks), "")
                    reassigned.append({"card": cid, "person": key, "phone": ph,
                                       "card_names": [cid_card[cid]["name"]], "tg_names": list(p["names"][:3])})
                    status[key] = {"status": "reassigned", "card": cid, "phone": ph}
                    nc = name_cands(pkeys)
                    nc.discard(cid)
                    if len(nc) == 1:   # the real person may exist elsewhere in the book
                        cands[key] = ("name", nc)
                        status.pop(key)
                else:
                    cands[key] = ("phone", phone_c)
            else:
                cands[key] = ("phone", phone_c)
        else:
            nc = name_cands(pkeys)
            if nc:
                cands[key] = ("name", nc)

    # ---- per-card aggregation
    card_links = defaultdict(list)      # cid -> [(person, method)]
    amb = []
    for key, (method, cs) in cands.items():
        if len(cs) > 1:
            amb.append({"person": key, "cards": sorted(cs), "method": method,
                        "reason": "several cards match this " + {"url": "link", "phone": "number", "name": "name"}[method]})
            status[key] = {"status": "ambiguous", "cards": sorted(cs)}
        else:
            card_links[next(iter(cs))].append((key, method))

    def rank(key, cid):
        p = people[key]
        pk = C.person_key_names(p)
        ks = [k for k, _ in ckeys[cid]]
        name_hit = any(N.same(a, b) for a in pk for b in ks)
        return (bool(p.get("id")), name_hit, bool(p["is_contact"]), p["last_chat"] or "", bool(p["usernames"]))

    cards_out, split = {}, []
    for cid, lst in card_links.items():
        strong = [(k, m) for k, m in lst if m in ("url", "phone")]
        weak = [(k, m) for k, m in lst if m == "name"]
        pool = strong or weak
        pool.sort(key=lambda km: rank(km[0], cid), reverse=True)
        primary = pool[0]
        links = [{"person": primary[0], "method": primary[1], "primary": True}]
        for k, m in pool[1:]:
            if strong and not people[k].get("id"):
                # export-only entry (a second saved NUMBER, no Telegram account identity): same card, not a split
                links.append({"person": k, "method": m, "primary": False, "role": "same-card"})
            elif strong:  # second real Telegram account on the same card -> split candidate
                links.append({"person": k, "method": m, "primary": False, "role": "split"})
            else:       # several name-only accounts -> treat extra ones as ambiguous "also"
                amb.append({"person": k, "cards": [cid], "method": "name",
                            "reason": "this card is already linked to another Telegram account"})
                status[k] = {"status": "ambiguous", "cards": [cid]}
        for k, m in weak:
            if strong:
                amb.append({"person": k, "cards": [cid], "method": "name",
                            "reason": "this card is already linked to another Telegram account"})
                status[k] = {"status": "ambiguous", "cards": [cid]}
        for l in links:
            if l["method"] == "phone":
                pks = C.person_pkeys(people[l["person"]])
                l["phone_on_card"] = [x for x in cid_card[cid]["phones"] if C.pkey(x) in pks]
            status[l["person"]] = {"status": "linked", "card": cid, "method": l["method"],
                                   "role": l.get("role", "primary")}
        cards_out[cid] = {"name": cid_card[cid]["name"], "links": links}
        extra = [l["person"] for l in links if l.get("role") == "split"]
        if extra:
            cards_out[cid]["flags"] = ["split"]
            split.append({"card": cid, "primary": links[0]["person"], "others": extra})

    for key in people:
        status.setdefault(key, {"status": "unmatched"})
    return {"cards": cards_out, "people": status, "reassigned": reassigned, "split": split, "ambiguous": amb}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws(ap)
    ap.add_argument("--snapshot", help="current contacts snapshot (default: newest in W/snapshot)")
    ap.add_argument("--previous", action="append", default=[], help="older snapshot(s) for original names")
    ap.add_argument("--people", help="people.json (default W/sources/telegram/people.json)")
    a = ap.parse_args()
    W = C.workspace(a.workspace)
    snap = Path(a.snapshot).expanduser() if a.snapshot else C.latest_snapshot(W)
    if not snap:
        C.die(f"No contacts snapshot in {W / 'snapshot'} - run contacts/export.py first, or pass --snapshot.")
    prevs = [Path(x).expanduser() for x in a.previous]
    if not prevs:
        prevs = [s for s in C.snapshots(W) if s.resolve() != snap.resolve()]
    people_doc = C.read_json(a.people) if a.people else C.load_people(W)
    cards = C.load_snapshot(snap)
    prev_cards = defaultdict(list)
    for pp in prevs:
        for c in C.load_snapshot(pp):
            prev_cards[c["id"]].append(c)
    people = people_doc["people"]
    m = compute(people, cards, prev_cards)
    st = Counter(v["status"] for v in m["people"].values())
    meth = Counter(v.get("method") for v in m["people"].values() if v["status"] == "linked")
    out = {"meta": {"generated": C.now_iso(), "snapshot": str(snap), "previous": [str(x) for x in prevs],
                    "people_source": people_doc.get("meta", {}).get("source"),
                    "counts": {"people": len(people), "cards": len(cards), "cards_linked": len(m["cards"]),
                               "linked": st["linked"], "by_url": meth["url"], "by_phone": meth["phone"],
                               "by_name": meth["name"], "ambiguous": len(m["ambiguous"]),
                               "reassigned": len(m["reassigned"]), "split_cards": len(m["split"]),
                               "unmatched": st["unmatched"]}}, **m}
    C.write_json(C.src_dir(W) / "matches.json", out)
    c = out["meta"]["counts"]
    print(f"Snapshot {snap.name}: {c['cards']} cards; {len(prevs)} older snapshot(s) used for original names; "
          f"names via {'shared names.py (' + str(N.USING_SHARED) + ')' if N.USING_SHARED else 'built-in fallback'}")
    print(f"Telegram people: {c['people']}")
    print(f"  linked to a card : {c['linked']}  (by link {c['by_url']}, by phone {c['by_phone']}, by name {c['by_name']})"
          f"  -> {c['cards_linked']} cards")
    print(f"  ambiguous        : {c['ambiguous']}")
    print(f"  number reassigned: {c['reassigned']}")
    print(f"  cards w/ 2+ accounts (split?): {c['split_cards']}")
    print(f"  NOT in address book: {c['unmatched']}")
    print(f"-> {C.src_dir(W) / 'matches.json'}")


if __name__ == "__main__":
    main()

# matches.json
# {
#   "meta": {generated, snapshot, previous[], people_source, counts{...}},
#   "cards":   {card_id: {"name", "links": [{"person": key, "method": "url|phone|name", "primary": bool,
#                                             "role": "split" (2nd real account) | "same-card" (export-only 2nd number),
#                                             "phone_on_card": [str]}],
#                         "flags": ["split"]?}},
#   "people":  {key: {"status": "linked|ambiguous|reassigned|unmatched", "card"?, "cards"?, "method"?, "role"?, "phone"?}},
#   "reassigned": [{card, person, phone, card_names[], tg_names[]}],
#   "split":      [{card, primary, others[]}],
#   "ambiguous":  [{person, cards[], method, reason}]
# }
