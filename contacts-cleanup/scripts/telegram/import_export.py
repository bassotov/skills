#!/usr/bin/env python3
"""No-API path: import a Telegram Desktop export (result.json) into people.json.

    import_export.py --workspace W --file ~/Downloads/Telegram\\ Desktop/DataExport_*/result.json [--label export]

Accepts result.json or the export folder. Uses
  contacts.list[{first_name,last_name,phone_number,date}]        -> saved contacts (keyed by phone)
  frequent_contacts.list[{id,name,category,rating}]               -> "people you chat with often" signal
  chats.list[type=personal_chat]                                   -> last-chat dates (only if you exported chats)
The export has no @usernames. Writes W/sources/telegram/export-<label>.json and rebuilds
W/sources/telegram/people.json (merging with any API accounts already fetched).
"""
import argparse
import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402
import _names as N  # noqa: E402
import _people  # noqa: E402


def norm(name):
    return re.sub(r"\s+", " ", N.clean(name)).casefold()


def find_result(path):
    p = Path(path).expanduser()
    if p.is_dir():
        hits = sorted(p.glob("result.json")) or sorted(p.glob("*/result.json"))
        if not hits:
            C.die(f"No result.json in {p}. Export from Telegram Desktop as JSON (not HTML).")
        return hits[-1]
    if not p.exists():
        C.die(f"File not found: {p}")
    return p


def date_only(s):
    try:
        return datetime.datetime.fromisoformat(s).date().isoformat() if s else None
    except ValueError:
        return (s or "")[:10] or None


def parse(d):
    """-> (people:list, stats:dict, chat_data:bool)"""
    contacts = d.get("contacts")
    contacts = contacts.get("list", []) if isinstance(contacts, dict) else (contacts or [])
    freq = d.get("frequent_contacts")
    freq = freq.get("list", []) if isinstance(freq, dict) else (freq or [])
    chats = d.get("chats")
    chats = chats.get("list", []) if isinstance(chats, dict) else (chats or [])

    people, byname = [], {}
    for c in contacts:
        name = " ".join(x for x in (c.get("first_name"), c.get("last_name")) if x).strip()
        phone = C.digits(c.get("phone_number"))
        if not name and not phone:
            continue
        person = {"id": None, "names": [name] if name else [], "phone": phone or None,
                  "saved_on": date_only(c.get("date")), "is_contact": True, "frequent": False, "rating": None,
                  "last_chat": None}
        people.append(person)
        if name:
            byname.setdefault(norm(name), []).append(person)

    def attach(name, uid, **extra):
        """Link a frequent/chat entry to a saved contact by exact (normalised) full name, unique only."""
        cands = byname.get(norm(name), [])
        if len(cands) == 1:
            p = cands[0]
            if uid and not p["id"]:
                p["id"] = uid
            for k, v in extra.items():
                if k == "last_chat":
                    if v and (not p["last_chat"] or v > p["last_chat"]):
                        p["last_chat"] = v
                else:
                    p[k] = v
            return True
        return False

    n_freq = n_freq_new = 0
    for f in freq:
        if f.get("category") not in (None, "people") or f.get("type", "user") != "user":
            continue
        n_freq += 1
        uid = f.get("id") if isinstance(f.get("id"), int) else None
        if not attach(f.get("name") or "", uid, frequent=True, rating=f.get("rating")):
            n_freq_new += 1
            people.append({"id": uid, "names": [f.get("name")] if f.get("name") else [], "phone": None,
                           "saved_on": None, "is_contact": False, "frequent": True, "rating": f.get("rating"),
                           "last_chat": None})
    n_chats = 0
    for ch in chats:
        if ch.get("type") != "personal_chat":
            continue
        dates = [date_only(m.get("date")) for m in ch.get("messages", []) if m.get("date")
                 and m.get("type", "message") == "message"]
        last = max(dates) if dates else None
        uid = ch.get("id") if isinstance(ch.get("id"), int) else None
        n_chats += 1
        if not attach(ch.get("name") or "", uid, last_chat=last):
            people.append({"id": uid, "names": [ch.get("name")] if ch.get("name") else [], "phone": None,
                           "saved_on": None, "is_contact": False, "frequent": False, "rating": None,
                           "last_chat": last})
    stats = {"contacts": len(contacts), "frequent": n_freq, "frequent_not_in_contacts": n_freq_new,
             "personal_chats": n_chats}
    return people, stats, bool(n_chats)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws(ap)
    ap.add_argument("--file", required=True, help="result.json or the export folder")
    ap.add_argument("--label", default="export", help="name for this export (several exports can be imported)")
    a = ap.parse_args()
    W = C.workspace(a.workspace)
    path = find_result(a.file)
    d = C.read_json(path)
    if not isinstance(d, dict) or not ("contacts" in d or "frequent_contacts" in d or "chats" in d):
        C.die(f"{path} does not look like a Telegram Desktop JSON export (no contacts / frequent_contacts / chats).")
    people, stats, chat_data = parse(d)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", a.label):
        C.die("--label may only contain letters, digits, - and _")
    C.write_json(C.src_dir(W) / f"export-{a.label}.json",
                 {"export": True, "label": a.label, "imported": C.now_iso(), "source_file": str(path),
                  "chat_data": chat_data, "stats": stats, "people": people}, private=True)
    out = _people.merge_people(W)
    c = out["meta"]["counts"]
    print(f"Imported {stats['contacts']} saved contacts, {stats['frequent']} frequent contacts "
          f"({stats['frequent_not_in_contacts']} not in the contact list), {stats['personal_chats']} personal chats.")
    if not chat_data:
        print("Note: this export has no chat history, so the cards can't be sorted by last chat. "
              "Only the 'chat often' signal is available.")
    print("Note: the export has no @usernames or profile photos. Use the API path (login.py + fetch.py) for those.")
    print(f"people.json: {c['people']} people -> {C.src_dir(W) / 'people.json'}")


if __name__ == "__main__":
    main()
