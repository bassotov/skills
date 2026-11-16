"""Merge per-account API dumps and Telegram Desktop exports into one people.json.

people.json
{
  "meta": {"source": "api|export|api+export", "generated": iso, "accounts": [...], "exports": [...],
           "counts": {...}},
  "people": {
    "<key>": {            # key = Telegram user id (string) when known, else "ph<digits>" / "nm<slug>" (export only)
      "key", "id": int|null, "names": [all names seen, contact-saved first], "phone": "digits"|null,
      "phones": ["digits", ...],     # every number known (export entries with the same full name are collapsed)
      "usernames": [...], "last_chat": "YYYY-MM-DD"|null, "accounts": [API account names],
      "is_contact": bool, "contact_in": [accounts], "chat_in": [accounts],
      "chat_known": bool,            # True when we saw the full dialog list (API) -> no last_chat means "never chatted"
      "frequent": bool, "frequent_rating": float|null,      # export: Telegram's "people you chat with often"
      "saved_on": "YYYY-MM-DD"|null,                          # export: when the contact was saved
      "joined_on": "YYYY-MM-DD"|null,                         # the only message is "X joined Telegram"
      "unread": bool, "last_out": bool,                       # weak spam signal (non-contact, unread, you never wrote)
      "source": "api|export|both"
    }}
}
"""
import re
from pathlib import Path

import _common as C
import _names as N


def _add(lst, v):
    v = (v or "").strip()
    if v and v.lower() not in [x.lower() for x in lst]:
        lst.append(v)


def _blank(key, uid=None):
    return {"key": key, "id": uid, "names": [], "phone": None, "usernames": [], "last_chat": None, "accounts": [],
            "is_contact": False, "contact_in": [], "chat_in": [], "chat_known": False, "frequent": False,
            "frequent_rating": None, "saved_on": None, "joined_on": None, "unread": False, "last_out": False,
            "source": "api"}


def account_files(W):
    out = []
    for p in sorted(C.src_dir(W).glob("*.json")):
        if p.name in ("people.json", "matches.json", "photos.json"):
            continue
        d = C.read_json(p)
        if isinstance(d, dict) and d.get("account") and "contacts" in d:
            out.append(d)
    return out


def export_files(W):
    out = []
    for p in sorted(C.src_dir(W).glob("export-*.json")):
        d = C.read_json(p)
        if isinstance(d, dict) and d.get("export"):
            out.append(d)
    return out


def merge_people(W):
    P = {}
    my_ids = set()
    accts = account_files(W)
    for d in accts:
        if d.get("me", {}).get("id"):
            my_ids.add(d["me"]["id"])
    skip = my_ids | C.SERVICE_IDS

    for d in accts:
        acct = d["account"]
        for u in d.get("contacts", []):
            if u.get("deleted") or u.get("bot") or u["id"] in skip:
                continue
            p = P.setdefault(str(u["id"]), _blank(str(u["id"]), u["id"]))
            _add(p["names"], " ".join(x for x in (u.get("first"), u.get("last")) if x))
            if u.get("phone"):
                p["phone"] = C.digits(u["phone"])
            for x in [u.get("username")] + (u.get("usernames") or []):
                _add(p["usernames"], x)
            _add(p["accounts"], acct)
            _add(p["contact_in"], acct)
            p["is_contact"] = True
            p["chat_known"] = True
        for x in d.get("dialogs", []):
            if x["id"] in skip:
                continue
            p = P.setdefault(str(x["id"]), _blank(str(x["id"]), x["id"]))
            _add(p["names"], x.get("name"))
            if x.get("phone") and not p["phone"]:
                p["phone"] = C.digits(x["phone"])
            _add(p["usernames"], x.get("username"))
            _add(p["accounts"], acct)
            _add(p["chat_in"], acct)
            p["chat_known"] = True
            if x.get("contact"):
                p["is_contact"] = True
            date = x.get("date")
            if date:
                if x.get("kind") == "signup":
                    p["joined_on"] = max(p["joined_on"] or "", date)
                elif not p["last_chat"] or date > p["last_chat"]:
                    p["last_chat"] = date
            if x.get("unread"):
                p["unread"] = True
            if x.get("out"):
                p["last_out"] = True
    for p in P.values():
        p["accounts"].sort()

    exports = []
    byphone = {}
    for p in P.values():
        k = C.pkey(p["phone"])
        if k:
            byphone.setdefault(k, p)
    for d in export_files(W):
        exports.append(d.get("label", "export"))
        for e in d.get("people", []):
            p = None
            if e.get("id") and str(e["id"]) in P:
                p = P[str(e["id"])]
            elif C.pkey(e.get("phone")) and C.pkey(e["phone"]) in byphone:
                p = byphone[C.pkey(e["phone"])]
            if p is None:
                if e.get("id"):
                    key = str(e["id"])
                elif e.get("phone"):
                    key = "ph" + C.digits(e["phone"])
                else:
                    key = "nm" + re.sub(r"\W+", "", (e.get("names") or ["x"])[0].lower())[:40]
                p = P.setdefault(key, _blank(key, e.get("id")))
                p["source"] = "export"
                if C.pkey(p["phone"] or e.get("phone")):
                    byphone.setdefault(C.pkey(p["phone"] or e.get("phone")), p)
            else:
                p["source"] = "both"
            for n in e.get("names", []):
                _add(p["names"], n)
            if e.get("phone") and not p["phone"]:
                p["phone"] = C.digits(e["phone"])
            if e.get("id") and not p["id"]:
                p["id"] = e["id"]
            if e.get("saved_on"):
                p["saved_on"] = e["saved_on"]
            if e.get("is_contact", True) and e.get("phone"):
                p["is_contact"] = True
            if e.get("frequent"):
                p["frequent"] = True
                p["frequent_rating"] = max(p["frequent_rating"] or 0, e.get("rating") or 0) or None
            if e.get("last_chat") and (not p["last_chat"] or e["last_chat"] > p["last_chat"]):
                p["last_chat"] = e["last_chat"]
            if d.get("chat_data"):
                p["chat_known"] = True

    # export-only entries (no Telegram id): one human saved under 2+ numbers appears as 2+ entries -> collapse
    # by identical full name (2+ words only, so "Alex" and "Alex" are never merged)
    groups = {}
    for key, pp in list(P.items()):
        if pp["source"] == "export" and not pp["id"] and pp["names"]:
            nm = re.sub(r"\s+", " ", N.clean(pp["names"][0])).casefold()
            if len(nm.split()) >= 2:
                groups.setdefault(nm, []).append(key)
    for keys in groups.values():
        first = P[keys[0]]
        for k in keys[1:]:
            o = P.pop(k)
            for n in o["names"]:
                _add(first["names"], n)
            first.setdefault("phones", [first["phone"]] if first["phone"] else [])
            if o["phone"] and o["phone"] not in first["phones"]:
                first["phones"].append(o["phone"])
            first["frequent"] = first["frequent"] or o["frequent"]
            first["saved_on"] = min(x for x in (first["saved_on"], o["saved_on"]) if x) if (first["saved_on"] or o["saved_on"]) else None
    for pp in P.values():
        pp["phones"] = C.person_phones(pp)

    src = "+".join(x for x, on in (("api", bool(accts)), ("export", bool(exports))) if on) or "none"
    out = {
        "meta": {"source": src, "generated": C.now_iso(), "accounts": [d["account"] for d in accts],
                 "exports": exports,
                 "counts": {"people": len(P), "contacts": sum(1 for p in P.values() if p["is_contact"]),
                            "with_chat": sum(1 for p in P.values() if p["last_chat"]),
                            "with_username": sum(1 for p in P.values() if p["usernames"]),
                            "with_phone": sum(1 for p in P.values() if p["phone"])}},
        "people": P,
    }
    C.write_json(C.src_dir(W) / "people.json", out)
    return out
