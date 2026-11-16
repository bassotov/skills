#!/usr/bin/env python3
"""WhatsApp people -> swipe deck of people you chat with who are NOT in your address book (+ optional photo gallery).

    build.py --workspace W [--snapshot W/snapshot/contacts-<ts>.json] [--today YYYY-MM-DD]
                           [--people W/sources/whatsapp/people.json] [--name whatsapp-people] [--no-gallery]

Writes   W/decks/whatsapp-people.json          (contract: reference/contracts.md "Deck")
         W/galleries/whatsapp-photos.json      (only when WhatsApp photos exist for cards that have none)

Matching (same idea as the original Telegram one-off):
  1. phone: last 10 digits of the WhatsApp number vs every phone on every card      -> "already in your contacts" (not in the deck)
  2. name : unique match on first+last name (scripts/contacts/names.py if present, else a built-in fallback)
            -> deck bucket "Maybe already saved" with a flag naming the card; never auto-merged
Everyone else goes into recency buckets: last 3 months / 3-12 months / 1-3 years / longer ago.
People whose WhatsApp id is a hidden @lid (no phone number) can't become contacts and are only counted.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sources"))
import _common as C  # noqa: E402

ACTIONS = [
    {"key": "keep", "label": "Add to contacts", "hotkey": "a", "tone": "positive", "swipe": "right"},
    {"key": "delete", "label": "Skip", "hotkey": "s", "tone": "negative", "swipe": "left"},
    {"key": "unsure", "label": "Not sure", "hotkey": "u", "tone": "neutral", "swipe": "up"},
]
BUCKETS = [
    ("recent", "Chatted in the last 3 months", "Active conversations. Most of these deserve a contact card.", ["keep", "delete"]),
    ("year", "3 to 12 months ago", "Still in your recent chats. Worth a quick look.", ["keep", "delete"]),
    ("older", "1 to 3 years ago", "Quiet for a while. Keep only people you might message again.", ["delete"]),
    ("stale", "Longer ago, or no messages", "Old chats. Usually safe to skip all at once.", ["delete"]),
    ("name", "Maybe already saved", "Same name as a contact you have, but a different number. Add the number to that card, or skip if it is another person.", []),
]
PHOTO_FLAGS = ("has_image", "hasImage", "has_photo", "hasPhoto", "image", "photo")


def initials(name):
    parts = [p for p in (name or "").replace("+", " ").split() if p[:1].isalpha()]
    return ("".join(p[0] for p in parts[:2]) or "#").upper()


def card_has_photo(card):
    for k in PHOTO_FLAGS:
        if k in card:
            return bool(card[k]), True
    return False, False


def pick_bucket(days, count):
    if days is None or not count:
        return "stale"
    if days <= 90:
        return "recent"
    if days <= 365:
        return "year"
    if days <= 3 * 365:
        return "older"
    return "stale"


def span(days):
    """'2 years', 'a year', '14 months' - a duration, for reasons like 'No chat for 4 years'."""
    return C.ago(days).replace(" ago", "")


def suggestion(days, count, sent, received):
    """(suggest, reason). Never auto-applied: the UI shows it subtly."""
    if not count:
        return "delete", "No messages in this chat"
    if sent == 0 and received:
        return "delete", "They messaged you; you never replied (often a business or spam)"
    if days is None:
        return None, None
    if days <= 365 and count >= 5:
        return "keep", "Active chat: %d messages, last %s" % (count, C.ago(days))
    if days > 3 * 365:
        return "delete", "No chat for %s" % span(days)
    if days > 365 and count < 20:
        return "delete", "Quiet for %s, only %d messages" % (span(days), count)
    return None, None


def rejected(W, triage_name):
    """Cards the user deleted in the triage deck: (ids, last-10-digit phones, names). Looked up in EVERY snapshot in W/snapshot,
    because after apply the deleted cards are gone from the newest one. Same idea as the Telegram deck."""
    dec = (C.read_json(W / "decisions" / (triage_name + ".json"), {}) or {}).get("decisions", {})
    ids = {i for i, v in dec.items() if v == "delete"}
    phones, names = set(), []
    if ids:
        for sp in sorted((W / "snapshot").glob("contacts-*.json")):
            for c in C.load_snapshot(sp):
                if c["id"] in ids:
                    phones |= {k for k in (C.last10(p) for p in C.card_phones(c)) if k}
                    names.append(C.card_name(c))
    return ids, phones, names


def main():
    ap = argparse.ArgumentParser(description="WhatsApp people -> deck of people missing from your address book")
    ap.add_argument("--workspace", "-w", default="~/ContactsCleanup")
    ap.add_argument("--snapshot", help="contacts snapshot JSON (default: newest W/snapshot/contacts-*.json)")
    ap.add_argument("--people", help="people.json (default W/sources/whatsapp/people.json)")
    ap.add_argument("--today", help="override today's date (YYYY-MM-DD), for tests")
    ap.add_argument("--name", default="whatsapp-people", help="deck name (default whatsapp-people)")
    ap.add_argument("--triage-deck", default="icloud-triage", help="deck whose 'delete' answers must not come back (default icloud-triage)")
    ap.add_argument("--no-gallery", action="store_true")
    a = ap.parse_args()

    W = C.workspace(a.workspace)
    today = C.parse_day(a.today) or date.today()
    snap_path = Path(a.snapshot).expanduser() if a.snapshot else C.latest_snapshot(W)
    if not snap_path or not snap_path.exists():
        C.die("No contacts snapshot. Run the Contacts export first (or pass --snapshot).")
    people_path = Path(a.people).expanduser() if a.people else W / "sources" / "whatsapp" / "people.json"
    people, pmeta = C.load_people_file(people_path)
    if people is None:
        C.die("No %s - run scripts/whatsapp/read.py first." % people_path)
    cards = C.load_snapshot(snap_path)
    by_id = {c["id"]: c for c in cards}

    # --- indexes
    byphone = {}
    for c in cards:
        for p in C.card_phones(c):
            k = C.last10(p)
            if k:
                byphone.setdefault(k, []).append(c["id"])
    nm = C.name_matcher()
    idx, keys = nm.index((c["id"], [n for n in {C.card_name(c), c.get("nick") or "", " ".join(x for x in (c.get("first"), c.get("last")) if x)} if n]) for c in cards)

    del_ids, del_phones, del_names = rejected(W, a.triage_deck)
    del_idx, del_keys = nm.index((("del%d" % i), [n]) for i, n in enumerate(del_names))
    deck_cards, known_by_phone, lid_only, deleted_before = [], {}, 0, 0
    counts = {b[0]: 0 for b in BUCKETS}
    for p in people:
        if not p["phones"]:
            lid_only += 1
            continue
        k = C.last10(p["phones"][0])
        hit = byphone.get(k) if k else None
        if hit:
            known_by_phone[p["key"]] = (p, hit)
            continue
        if k and k in del_phones:
            deleted_before += 1  # the user deleted this person's card in the triage: do not offer to add it back
            continue
        name_hits = nm.find(p["names"], idx, keys)
        last = C.parse_day(p["last_contact"])
        days = (today - last).days if last else None
        count = p["count"]
        sent, received = p["extra"].get("sent"), p["extra"].get("received")
        bucket = pick_bucket(days, count)
        flags = []
        suggest, reason = suggestion(days, count, sent, received)
        if len(name_hits) == 1:
            other = by_id[next(iter(name_hits))]
            bucket = "name"
            flags.append({"tone": "warn", "text": "Looks like %s, who has a different number" % C.card_name(other)})
            suggest, reason = None, None
        elif len(name_hits) > 1:
            flags.append({"tone": "warn", "text": "Name could match: " + ", ".join(C.card_name(by_id[i]) for i in sorted(name_hits)[:3])})
        gone = nm.find(p["names"], del_idx, del_keys)
        if gone:
            flags.append({"tone": "warn", "text": "You deleted a card with this name earlier"})
            if suggest == "keep":
                suggest, reason = None, None
        e164 = p["phones"][0]
        title = p["names"][0] if p["names"] else C.pretty_phone(e164)
        photo = p["extra"].get("photo")
        avatar = None
        if photo:
            try:
                avatar = "/media/" + str(Path(photo).resolve().relative_to((W / "media").resolve()))
            except ValueError:
                avatar = None
        fields = [{"icon": "phone", "text": C.pretty_phone(e164), "sub": "WhatsApp"}]
        if count:
            fields.append({"icon": "whatsapp", "text": "%d messages" % count + (" · you sent %d" % sent if sent is not None else ""), "href": "https://wa.me/" + C.digits(e164)})
        if last:
            fields.append({"icon": "clock", "text": "Last chat %s (%s)" % (p["last_contact"], C.ago(days))})
        other_names = [n for n in p["names"][1:3]]
        card = {
            "id": "wa:" + p["key"], "bucket": bucket, "title": title,
            "subtitle": ("also “%s”" % "”, “".join(other_names)) if other_names else ("not saved in your phone" if not p["extra"].get("saved_in_phone") else "saved in your phone, not in this address book"),
            "avatar": avatar, "initials": initials(title), "fields": fields, "flags": flags,
            "meta": {"source": "whatsapp", "key": p["key"], "phones": p["phones"], "names": p["names"], "last_contact": p["last_contact"],
                     "count": count, "photo": photo,
                     "maybe_card": next(iter(name_hits)) if len(name_hits) == 1 else None},
        }
        if suggest:
            card["suggest"], card["reason"] = suggest, reason
        deck_cards.append(card)
        counts[bucket] += 1

    order = {b[0]: i for i, b in enumerate(BUCKETS)}
    deck_cards.sort(key=lambda c: (order[c["bucket"]], -(c["meta"]["count"] or 0)))
    buckets = [{"key": k, "label": l, "hint": h, "bulk": bulk} for k, l, h, bulk in BUCKETS if counts[k]]
    deck = {"name": a.name, "title": "People you chat with on WhatsApp",
            "subtitle": "They are not in your address book. Add the ones you want; undecided cards stay as they are.",
            "actions": ACTIONS, "buckets": buckets, "cards": deck_cards}
    out = W / "decks" / (a.name + ".json")
    C.atomic_write_json(out, deck)

    # --- gallery: WhatsApp profile photos for cards that already exist (phone match only: safe) and have no photo
    g_items, unknown_flag, n_have = [], False, 0
    if not a.no_gallery:
        for key, (p, hit) in known_by_phone.items():
            photo = p["extra"].get("photo")
            if not photo or not Path(photo).exists():
                continue
            try:
                src = "/media/" + str(Path(photo).resolve().relative_to((W / "media").resolve()))
            except ValueError:
                continue
            for cid in hit[:1]:
                if cid in del_ids:
                    continue  # card is about to be deleted
                has, known = card_has_photo(by_id[cid])
                unknown_flag = unknown_flag or not known
                if has:
                    n_have += 1
                    continue
                g_items.append({"id": cid, "title": C.card_name(by_id[cid]), "src": src, "sub": C.pretty_phone(p["phones"][0]), "meta": {"file": photo}})
    gal_out = None
    if g_items:
        gal = {"name": "whatsapp-photos", "title": "%d profile photos from WhatsApp" % len(g_items),
               "subtitle": "Tap any that look wrong (a logo, a meme, the wrong person) to remove them. The rest are added to contacts that have no photo.",
               "toggle_action": {"key": "remove", "label": "Remove"}, "items": g_items}
        gal_out = W / "galleries" / "whatsapp-photos.json"
        C.atomic_write_json(gal_out, gal)

    print("Contacts snapshot: %s (%d cards) | WhatsApp people: %d | name matcher: %s" % (snap_path.name, len(cards), len(people), nm.origin))
    print("  already in contacts (phone match): %d" % len(known_by_phone))
    if deleted_before:
        print("  left out: %d people whose card you deleted in the triage" % deleted_before)
    print("  deck %s: %d cards -> %s" % (a.name, len(deck_cards), out))
    for k, l, _h, _b in BUCKETS:
        if counts[k]:
            print("    %-6s %4d  %s" % (k, counts[k], l))
    if lid_only:
        print("  skipped %d chats whose WhatsApp id is hidden (@lid, no phone number to save)" % lid_only)
    if gal_out:
        print("  gallery: %d photos -> %s%s" % (len(g_items), gal_out, " (snapshot has no photo flag: relies on only_if_empty at apply time)" if unknown_flag else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
