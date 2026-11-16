#!/usr/bin/env python3
"""Build the cockpit questions from people.json + matches.json.

    build.py --workspace W [--snapshot contacts.json] [--years 4 | --all]

Writes
  decks/telegram-people.json     people NOT in the address book, bucketed by last chat. By default only people you chatted with in the
                                 last --years calendar years (default 4) are included; the older and never-chatted ones are counted in the
                                 deck subtitle and in the summary ("+487 older or never-chatted people hidden"), and --all brings them back.
                                 (Export-only data has no chat dates for most people; those are never hidden.)
  reviews/telegram-links.json    links / name_links / reassigned / split / ambiguous sections (empty ones omitted)
  galleries/telegram-photos.json (re)built from sources/telegram/photos.json if photos.py has run
A file is deleted when it would be empty (nothing to ask). Prints a one-line JSON summary last.

Deck ids are "tg:<person key>". Review item ids: links/name_links = card id; reassigned = "<card>|<person>";
split = card id; ambiguous = "<person>|<card>". Review items carry an extra "data" object that ops.py reads
(additive field, ignored by the UI).
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402
import _names as N  # noqa: E402
from _attach import CardIndex  # noqa: E402

DEFAULT_YEARS = 4
BUCKETS = {
    "often": ("You chat with them often", "Telegram lists them among the people you message most.", ["keep"]),
    "recent": ("Chatted this year or last", "Recent conversations with people who aren't in your address book. "
               "Probably worth adding.", ["keep"]),
    "mid": ("2-4 years ago", "Older conversations. Add the ones you would still message.", []),
    "old": ("5+ years ago", "Long-dead chats. Usually safe to skip them all at once.", ["delete"]),
    "never": ("Saved, never chatted", "In your Telegram contact list, but you never exchanged a message.", ["delete"]),
    "saved": ("Saved in Telegram", "The export has no chat history, so these can't be sorted by last chat.", []),
}
ORDER = ["often", "recent", "mid", "old", "never", "saved"]


def rejected(W):
    """Phones (match keys) and name keys of cards the user deleted in the triage deck."""
    dec = C.decisions(W, "icloud-triage").get("decisions", {})
    ids = {i for i, v in dec.items() if v == "delete"}
    phones, names, found = set(), [], set()
    for s in C.snapshots(W):
        for c in C.load_snapshot(s):
            if c["id"] in ids:
                found.add(c["id"])
                phones |= {k for k in (C.pkey(p) for p in c["phones"]) if k}
                k = N.key(c["name"])
                if k:
                    names.append((k, c["name"]))
    return phones, names, len(ids), len(found)


def rel(date_str):
    a = C.age_years(date_str)
    if a is None:
        return ""
    return "this year" if a == 0 else "last year" if a == 1 else f"{a} years ago"


def bucket_of(p):
    a = C.age_years(p["last_chat"])
    if a is not None:
        return "recent" if a <= 1 else "mid" if a <= 4 else "old"
    if p["chat_known"]:
        return "never"
    return "often" if p["frequent"] else "saved"


def bucket_label(k, years):
    """Bucket titles follow --years: '2-4 years ago' is '2-3 years ago' under --years 3, '5-6 years ago' under --years 6."""
    if years is not None and k == "mid" and years < 4:
        return "2 years ago" if years == 2 else f"2-{years} years ago"
    if years is not None and k == "old" and years > 4:
        return "5 years ago" if years == 5 else f"5-{years} years ago"
    return BUCKETS[k][0]


def hidden_reason(p, years):
    """None = show. 'old' = last chat more than `years` calendar years ago, 'never' = we saw the full chat list and there was no chat.
    People we have no chat dates for (export path) are always shown."""
    a = C.age_years(p["last_chat"])
    if a is not None:
        return "old" if a > years else None
    return "never" if p["chat_known"] else None


def build_deck(W, people, matches, cards, prev_cards, multi_accounts, years=DEFAULT_YEARS):
    phones_rej, names_rej, _, _ = rejected(W)
    idx = CardIndex(cards, prev_cards)
    photos = W / "media" / "photos"
    out, counts, excluded, hidden = [], Counter(), Counter(), Counter()
    for key, p in people.items():
        st = matches["people"].get(key, {"status": "unmatched"})["status"]
        if st != "unmatched":
            excluded[st] += 1
            continue
        if any(k in phones_rej for k in C.person_pkeys(p)):
            excluded["deleted-in-triage"] += 1
            continue
        title = C.best_name(p) or (("@" + p["usernames"][0]) if p["usernames"] else (C.fmt_phone(C.person_phones(p)[0]) if C.person_phones(p) else ""))
        if not title:
            excluded["no-identity"] += 1
            continue
        if years is not None:
            hr = hidden_reason(p, years)
            if hr:
                hidden[hr] += 1
                continue
        b = bucket_of(p)
        fields, flags = [], []
        if p["usernames"]:
            u = p["usernames"][0]
            fields.append({"icon": "telegram", "text": "@" + u, "href": "https://t.me/" + u})
        if p["phone"]:
            for ph in C.person_phones(p)[:3]:
                fields.append({"icon": "phone", "text": C.fmt_phone(ph), "sub": C.flag_emoji(ph)})
        elif p["usernames"] or p.get("id"):
            fields.append({"icon": "phone", "text": "No number \u2014 will be saved with their Telegram link"})
        else:
            fields.append({"icon": "phone", "text": "No number \u2014 will be saved by name only"})
        if p["last_chat"]:
            fields.append({"icon": "clock", "text": f"Last chat {p['last_chat']}", "sub": rel(p["last_chat"])})
        elif p["joined_on"]:
            fields.append({"icon": "clock", "text": f"Joined Telegram {p['joined_on']}, no messages"})
        elif p["frequent"]:
            fields.append({"icon": "clock", "text": "One of the people you message most"})
        if p["saved_on"] and not p["last_chat"]:
            fields.append({"icon": "clock", "text": f"Saved in Telegram {p['saved_on']}"})
        seen_names = {N.clean(title).casefold()}
        aka = []
        for n in p["names"]:
            c = N.clean(n)
            if c and c.casefold() not in seen_names:
                seen_names.add(c.casefold())
                aka.append(c)
        if aka:
            fields.append({"icon": "note", "text": "Also saved as: " + ", ".join(aka[:4])})
        if p["accounts"] and multi_accounts:
            fields.append({"icon": "note", "text": "Telegram account: " + ", ".join(p["accounts"])})

        suggest, reason = None, ""
        spammy = (not p["is_contact"]) and p["unread"] and not p["last_out"]
        if b in ("recent", "often"):
            if spammy:
                flags.append({"tone": "warn", "text": "Not a contact, unread message, you never replied"})
            else:
                suggest, reason = "keep", f"Chatted {rel(p['last_chat'])}" if p["last_chat"] else "You chat often"
        elif b == "old":
            suggest, reason = "delete", f"Last chat {rel(p['last_chat'])}"
        elif b == "never":
            suggest, reason = "delete", "Saved in Telegram but you never chatted"
        hit = idx.find(p)
        if hit:
            flags.append({"tone": "info", "text": f"Looks like your card \"{hit[0]['name']}\" - Add will attach to it"})
        k = N.key(title)
        for rk, rname in names_rej:
            if k and (N.same(k, rk) or N.loose_same(k, rk)):
                flags.append({"tone": "warn", "text": f"You deleted a card named \"{rname}\" earlier"})
                suggest, reason = "delete", "Matches a card you deleted"
                break
        card = {"id": "tg:" + key, "bucket": b, "title": title,
                "subtitle": ("@" + p["usernames"][0]) if p["usernames"] else "", "initials": C.initials(title),
                "fields": fields, "flags": flags}
        if p.get("id") and (photos / f"{p['id']}.jpg").exists():
            card["avatar"] = f"/media/photos/{p['id']}.jpg"
        if suggest:
            card["suggest"], card["reason"] = suggest, reason
        out.append((b, p["last_chat"] or "", title.lower(), card))
        counts[b] += 1
    out.sort(key=lambda t: t[2])                    # title A-Z
    out.sort(key=lambda t: t[1], reverse=True)      # most recent chat first (stable)
    out.sort(key=lambda t: ORDER.index(t[0]))       # bucket order (stable)
    return [t[3] for t in out], counts, excluded, hidden


def tg_links_on(card):
    return [u for u in card["urls"] if C.parse_tg_url(u)]


def build_review(W, people, matches, cards):
    cmap = {c["id"]: c for c in cards}
    links, name_links, reassigned, split, ambiguous = [], [], [], [], []
    for cid, info in matches["cards"].items():
        card = cmap.get(cid)
        if not card:
            continue
        prim = next((l for l in info["links"] if l.get("primary")), None)
        if not prim:
            continue
        p = people[prim["person"]]
        target = C.tg_url(p)
        if not target:
            continue
        tp = C.parse_tg_url(target)
        have = tg_links_on(card)
        if any(C.parse_tg_url(u) == tp for u in have):
            continue
        if any(C.parse_tg_url(u) in [("user", x.lower()) for x in p["usernames"]] for u in have):
            continue
        remove = []
        for u in have:
            t = C.parse_tg_url(u)
            if tp[0] == "user" and t == ("id", p.get("id")) and "t.me/@id" in u.lower():
                remove.append(u[u.lower().index("t.me/@id"):])  # literal, regex-safe substring
        if tp[0] == "id" and have:
            continue  # only fall back to tg://user?id= when the card has no Telegram link at all
        item = {"id": cid, "default": prim["method"] != "name", "label": card["name"],
                "before": (", ".join(have)[:60] if have else "no Telegram link"), "after": ("Telegram link added" if target.startswith("tg://") else target.replace("https://", "")),
                "why": {"phone": "Same phone number on the card and on this Telegram account.",
                        "url": "The card already links to this Telegram account.",
                        "name": "Only the name matches - check it is the same person."}[prim["method"]],
                "data": {"card": cid, "person": p["key"], "method": prim["method"],
                         "add": [{"label": "Telegram", "value": target}], "remove_urls_matching": remove}}
        if prim["method"] == "name":
            item["label"] = f"{card['name']}  ~  {C.best_name(p) or '?'}"
            name_links.append(item)
        else:
            links.append(item)
    for r in matches["reassigned"]:
        card, p = cmap.get(r["card"]), people.get(r["person"])
        if not card or not p or not r["phone"]:
            continue
        reassigned.append({
            "id": f"{r['card']}|{r['person']}", "default": False, "label": card["name"], "before": r["phone"],
            "after": f"now \"{C.best_name(p) or '?'}\" on Telegram",
            "why": f"This number is registered on Telegram under a different name ({', '.join(p['names'][:2])}). "
                   "It was probably reassigned to someone else.",
            "data": {"card": r["card"], "person": r["person"], "phones": [r["phone"]]}})
    for s in matches["split"]:
        card = cmap.get(s["card"])
        if not card:
            continue
        pr = people[s["primary"]]
        moves, labels = [], []
        for ok in s["others"]:
            o = people[ok]
            link = next((l for l in matches["cards"][s["card"]]["links"] if l["person"] == ok), {})
            ph = link.get("phone_on_card") or [x for x in card["phones"] if C.pkey(x) in C.person_pkeys(o)]
            urls = [u for u in tg_links_on(card) if C.parse_tg_url(u) in
                    [("user", x.lower()) for x in o["usernames"]] + [("id", o.get("id"))]]
            moves.append({"person": ok, "phones": ph, "urls": urls})
            labels.append(C.best_name(o) or "?")
        split.append({
            "id": s["card"], "default": False, "label": card["name"],
            "before": f"1 card = {1 + len(s['others'])} Telegram accounts",
            "after": "split off: " + ", ".join(labels),
            "why": "Two different Telegram accounts sit on this one card. They may be two different people "
                   "merged by mistake. Turning this on moves the second person's number(s) and link to a new card.",
            "data": {"card": s["card"], "primary": s["primary"], "moves": moves}})
    for a in matches["ambiguous"]:
        p = people.get(a["person"])
        target = C.tg_url(p) if p else None
        if not target:
            continue
        for cid in a["cards"]:
            card = cmap.get(cid)
            if not card or any(C.parse_tg_url(u) == C.parse_tg_url(target) for u in card["urls"]):
                continue
            ambiguous.append({
                "id": f"{a['person']}|{cid}", "default": False, "label": card["name"],
                "before": f"Telegram: {C.best_name(p) or '?'}", "after": "add " + target.replace("https://", ""),
                "why": a["reason"] + ". Turn on the card where this link belongs.",
                "data": {"card": cid, "person": a["person"], "add": [{"label": "Telegram", "value": target}]}})
    secs = []
    if links:
        secs.append({"key": "links", "type": "toggle", "title": f"Add Telegram links to {len(links)} cards",
                     "hint": "Same phone number or existing link, so these are safe. Untick any you don't want.",
                     "collapsed": True, "bulk_toggle": True, "items": links})
    if name_links:
        secs.append({"key": "name_links", "type": "toggle", "title": f"Matched by name only ({len(name_links)})",
                     "hint": "No shared number, only the names look alike. Turn on the ones that are really the same person.",
                     "bulk_toggle": True, "items": name_links})
    if reassigned:
        secs.append({"key": "reassigned", "type": "toggle", "title": f"Numbers that now belong to someone else ({len(reassigned)})",
                     "hint": "The number on the card is registered on Telegram under a totally different name, "
                             "so it was probably reassigned (an old work SIM, for example). Turn on to remove it from the card.",
                     "items": reassigned})
    if split:
        secs.append({"key": "split", "type": "toggle", "title": f"Cards that may be two people ({len(split)})",
                     "hint": "These cards have numbers or links of two different Telegram accounts. Turn on to split "
                             "the second one off into its own card.", "items": split})
    if ambiguous:
        secs.append({"key": "ambiguous", "type": "toggle", "title": f"Could be more than one card ({len(ambiguous)})",
                     "hint": "A Telegram account matches several cards (or a card that already has another account). "
                             "Turn on the one card where the link belongs, if any.", "items": ambiguous})
    return secs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws(ap)
    ap.add_argument("--snapshot")
    ap.add_argument("--years", type=int, default=DEFAULT_YEARS,
                    help="only offer people you chatted with this recently, in calendar years back (default %d); older and never-chatted people are hidden" % DEFAULT_YEARS)
    ap.add_argument("--all", action="store_true", help="include everyone, however old or never-chatted (the deck can hold hundreds)")
    a = ap.parse_args()
    if a.years < 1:
        C.die("--years must be 1 or more")
    W = C.workspace(a.workspace)
    pdoc = C.load_people(W)
    matches = C.read_json(C.src_dir(W) / "matches.json")
    if not matches:
        C.die("No matches.json - run match.py first.")
    snap = Path(a.snapshot).expanduser() if a.snapshot else Path(matches["meta"]["snapshot"])
    cards = C.load_snapshot(snap)
    prev = {}
    for pp in matches["meta"].get("previous", []):
        if Path(pp).exists():
            for c in C.load_snapshot(pp):
                prev.setdefault(c["id"], []).append(c)
    people = pdoc["people"]
    multi = len(pdoc["meta"].get("accounts", [])) > 1

    years = None if a.all else a.years
    deck_cards, counts, excluded, hidden = build_deck(W, people, matches, cards, prev, multi, years)
    n_hidden = sum(hidden.values())
    hidden_txt = ""
    if n_hidden:
        hidden_txt = "+%d older or never-chatted people hidden" % n_hidden
        parts = ["%d chatted more than %d years ago" % (hidden["old"], years) if hidden["old"] else "",
                 "%d never chatted" % hidden["never"] if hidden["never"] else ""]
        hidden_detail = ", ".join(x for x in parts if x)
    dpath = W / "decks" / "telegram-people.json"
    if deck_cards:
        used = [k for k in ORDER if counts[k]]
        C.write_json(dpath, {
            "name": "telegram-people", "title": "People from Telegram",
            "subtitle": "They are in your Telegram but not in your address book. Add the ones you want as contacts. "
                        "Undecided cards are left alone."
                        + ((" Showing people you chatted with in the last %d years; %d older or never-chatted people are hidden." % (years, n_hidden)) if n_hidden else ""),
            "submit_note": "Claude then adds the people you picked to your contacts (or attaches them to a card you already have). "
                           "Skipped people are left alone, and nothing changes in Telegram itself.",
            "sent_note": "Claude is adding the people you picked to your contacts.",
            "actions": [
                {"key": "keep", "label": "Add to contacts", "hotkey": "a", "tone": "positive", "swipe": "right"},
                {"key": "delete", "label": "Skip", "hotkey": "s", "tone": "negative", "swipe": "left"},
                {"key": "unsure", "label": "Not sure", "hotkey": "u", "tone": "neutral", "swipe": "up"}],
            "buckets": [{"key": k, "label": bucket_label(k, years), "hint": BUCKETS[k][1], "bulk": BUCKETS[k][2]} for k in used],
            "cards": deck_cards,
            "hidden": {"count": n_hidden, "old": hidden["old"], "never": hidden["never"], "years": years}})  # additive: the UI ignores it
    else:
        dpath.unlink(missing_ok=True)

    secs = build_review(W, people, matches, cards)
    rpath = W / "reviews" / "telegram-links.json"
    if secs:
        C.write_json(rpath, {
            "name": "telegram-links", "title": "Telegram links and fixes",
            "subtitle": "Untick anything you disagree with. Nothing changes until you press Apply.",
            "submit_label": "Apply Telegram changes", "sections": secs})
    else:
        rpath.unlink(missing_ok=True)

    from photos import build_gallery
    gal = build_gallery(W)

    print(f"decks/telegram-people.json : {len(deck_cards)} people  " +
          "  ".join(f"{bucket_label(k, years)}={counts[k]}" for k in ORDER if counts[k]))
    print("  left out: " + (", ".join(f"{v} {k}" for k, v in excluded.items()) or "none"))
    if n_hidden:
        print(f"  {hidden_txt} ({hidden_detail}) \u2014 run with --all to see them")
    print("reviews/telegram-links.json: " + (", ".join(f"{s['key']}={len(s['items'])}" for s in secs) or "nothing to review"))
    print(f"galleries/telegram-photos.json: {gal} photos" if gal else "galleries/telegram-photos.json: not built (run photos.py)")
    print("SUMMARY " + json.dumps({"deck": len(deck_cards), "buckets": dict(counts),
                                   "review": {s["key"]: len(s["items"]) for s in secs}, "gallery": gal,
                                   "excluded": dict(excluded), "hidden": n_hidden, "hidden_by": dict(hidden)}))


if __name__ == "__main__":
    main()
