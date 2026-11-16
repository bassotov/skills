#!/usr/bin/env python3
"""Turn the user's answers on the WhatsApp deck/gallery into ops (contract: reference/contracts.md "Ops").

    ops.py --workspace W [--name whatsapp-people]        # -> W/ops/whatsapp-people.json  (then: apply.js --dry-run first)

  deck decision "keep" (button "Add to contacts"; "delete" = Skip, same keys as the Telegram deck)
      bucket "name" (card.meta.maybe_card set)  -> {"op":"add","id":<existing card>,"phones":[...]}   (new number on the existing card)
      any other bucket                          -> {"op":"create","ref":"wa-<last 10 digits>","set":{first,last,note},"phones":[{"label":"mobile","value":E.164}]}
      cards that have no name (only a number) are NOT created - they are listed so the agent can ask who they are.
  gallery decisions (galleries/whatsapp-photos.json) -> {"op":"photo","id":<card>,"file":<abs jpg>,"only_if_empty":true}
      for every photo the user did not mark "remove" (only when that gallery has saved decisions).
Names are used exactly as WhatsApp shows them; the polish step (Latin names, first/last split) runs afterwards.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sources"))
import _common as C  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", "-w", default="~/ContactsCleanup")
    ap.add_argument("--name", default="whatsapp-people")
    a = ap.parse_args()
    W = C.workspace(a.workspace)
    deck = C.read_json(W / "decks" / (a.name + ".json"))
    dec = C.read_json(W / "decisions" / (a.name + ".json"), {})
    if not deck:
        C.die("No deck %s" % (W / "decks" / (a.name + ".json")))
    answers = (dec or {}).get("decisions", {})
    ops, unnamed, n_create, n_add, refs = [], [], 0, 0, set()
    for c in deck["cards"]:
        if answers.get(c["id"]) != "keep":
            continue
        m = c["meta"]
        phones = [{"label": "mobile", "value": p} for p in m["phones"]]
        if m.get("maybe_card"):
            ops.append({"op": "add", "id": m["maybe_card"], "phones": phones})
            n_add += 1
            continue
        title = (m["names"][0] if m["names"] else "").strip()
        if not title or not re.search(r"[^\W\d_]", title):
            unnamed.append(c["id"])
            continue
        first, _, last = title.partition(" ")
        n_create += 1
        # stable ref (derived from the number, not from the deck order) so apply.py --resume recognises an already-created card
        k10 = C.last10(phones[0]["value"]) if phones else None
        ref = "wa-" + k10 if k10 else "wa-%d" % n_create
        if ref in refs:
            ref += "-%d" % n_create
        refs.add(ref)
        ops.append({"op": "create", "ref": ref,
                    "set": {"first": first, "last": last, "org": "", "note": "From WhatsApp, last chat %s" % (m["last_contact"] or "unknown")},
                    "phones": phones})
    n_photo = 0
    gal = C.read_json(W / "galleries" / "whatsapp-photos.json")
    gdec = C.read_json(W / "decisions" / "whatsapp-photos.json")
    if gal and gdec:
        removed = {k for k, v in gdec.get("decisions", {}).items() if v == "remove"}
        for it in gal["items"]:
            if it["id"] not in removed:
                ops.append({"op": "photo", "id": it["id"], "file": it["meta"]["file"], "only_if_empty": True})
                n_photo += 1
    out = W / "ops" / (a.name + ".json")
    C.atomic_write_json(out, {"name": a.name, "ops": ops})
    print("%s: %d new contacts, %d numbers added to existing cards, %d photos -> %s" % (a.name, n_create, n_add, n_photo, out))
    if unnamed:
        print("  %d chosen people have no name (number only) and were not created: %s" % (len(unnamed), ", ".join(unnamed)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
