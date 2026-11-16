#!/usr/bin/env python3
"""Validate deck / review / gallery / ops JSON against reference/contracts.md.

    _validate.py --workspace W                 # every decks/ reviews/ galleries/ ops/ file whose name starts with "telegram"
    _validate.py --file path.json [--kind deck|review|gallery|ops]
    _validate.py --workspace W --all           # every file, not just telegram-*
Exit 0 when clean, 1 on any error. Importable: validate_deck(obj) -> [errors], etc.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ICONS = {"phone", "email", "telegram", "whatsapp", "note", "clock", "org", "link", "birthday", "location"}
REVIEW_TYPES = {"merge", "edit", "toggle", "form"}
MAX_PHOTO = 260 * 1024


def _s(x):
    return isinstance(x, str)


def validate_deck(d):
    e = []
    for k in ("name", "title"):
        if not _s(d.get(k)):
            e.append(f"deck.{k} must be a string")
    acts = d.get("actions")
    if not isinstance(acts, list) or not acts:
        e.append("deck.actions must be a non-empty list")
        acts = []
    akeys = set()
    for a in acts:
        if not (_s(a.get("key")) and _s(a.get("label"))):
            e.append(f"action needs key+label: {a}")
        akeys.add(a.get("key"))
    bkeys = set()
    for b in d.get("buckets", []):
        if not (_s(b.get("key")) and _s(b.get("label"))):
            e.append(f"bucket needs key+label: {b}")
        bkeys.add(b.get("key"))
        for x in b.get("bulk", []):
            if x not in akeys:
                e.append(f"bucket {b.get('key')}: bulk action '{x}' is not in actions")
    ids = set()
    cards = d.get("cards")
    if not isinstance(cards, list):
        return e + ["deck.cards must be a list"]
    for c in cards:
        cid = c.get("id")
        if not _s(cid) or not cid:
            e.append(f"card without id: {c.get('title')}")
        if cid in ids:
            e.append(f"duplicate card id {cid}")
        ids.add(cid)
        if bkeys and c.get("bucket") not in bkeys:
            e.append(f"card {cid}: bucket '{c.get('bucket')}' not in buckets")
        if not _s(c.get("title")):
            e.append(f"card {cid}: title must be a string")
        for f in c.get("fields", []):
            if f.get("icon") not in ICONS:
                e.append(f"card {cid}: unknown icon '{f.get('icon')}'")
            if not _s(f.get("text")):
                e.append(f"card {cid}: field.text must be a string")
        for f in c.get("flags", []):
            if not (_s(f.get("text")) and _s(f.get("tone"))):
                e.append(f"card {cid}: flag needs tone+text")
        if c.get("suggest") and c["suggest"] not in akeys:
            e.append(f"card {cid}: suggest '{c['suggest']}' not in actions")
    return e


def validate_review(d):
    e = []
    if not _s(d.get("name")):
        e.append("review.name must be a string")
    secs = d.get("sections")
    if not isinstance(secs, list) or not secs:
        return e + ["review.sections must be a non-empty list"]
    skeys = set()
    for s in secs:
        k = s.get("key")
        if k in skeys:
            e.append(f"duplicate section key {k}")
        skeys.add(k)
        t = s.get("type")
        if t not in REVIEW_TYPES:
            e.append(f"section {k}: type '{t}' invalid")
            continue
        if t in ("edit", "form") and not s.get("columns"):
            e.append(f"section {k}: {t} needs columns")
        cols = {c.get("key") for c in s.get("columns", [])}
        ids = set()
        for it in s.get("items", []):
            iid = it.get("id")
            if not _s(iid) or iid in ids:
                e.append(f"section {k}: bad/duplicate item id {iid!r}")
            ids.add(iid)
            if "default" in it and not isinstance(it["default"], bool):
                e.append(f"section {k}/{iid}: default must be bool")
            if t == "toggle":
                for f in ("label", "before", "after"):
                    if not _s(it.get(f)):
                        e.append(f"section {k}/{iid}: toggle item needs string '{f}'")
            elif t == "edit":
                if not _s(it.get("label")):
                    e.append(f"section {k}/{iid}: edit item needs label")
                if not set(it.get("values", {})) <= cols:
                    e.append(f"section {k}/{iid}: values keys not in columns")
            elif t == "merge":
                if it.get("survivor") not in [c.get("id") for c in it.get("cards", [])]:
                    e.append(f"section {k}/{iid}: survivor not among cards")
            elif t == "form":
                if not _s(it.get("label")):
                    e.append(f"section {k}/{iid}: form item needs label")
    return e


def validate_gallery(d):
    e = []
    if not _s(d.get("name")) or not _s(d.get("title")):
        e.append("gallery needs name + title")
    ta = d.get("toggle_action")
    if ta is not None and not (_s(ta.get("key")) and _s(ta.get("label"))):
        e.append("toggle_action needs key+label")
    ids = set()
    for it in d.get("items", []):
        if not (_s(it.get("id")) and _s(it.get("title")) and _s(it.get("src"))):
            e.append(f"gallery item needs id/title/src: {it.get('id')}")
        if it.get("id") in ids:
            e.append(f"duplicate gallery id {it.get('id')}")
        ids.add(it.get("id"))
        if _s(it.get("src")) and not it["src"].startswith("/media/"):
            e.append(f"gallery item {it.get('id')}: src should start with /media/")
    return e


def _kv(lst, where, e):
    if not isinstance(lst, list):
        e.append(f"{where}: must be a list")
        return
    for x in lst:
        if not (isinstance(x, dict) and _s(x.get("value")) and x["value"]):
            e.append(f"{where}: items need non-empty 'value': {x}")


def validate_ops(d, check_files=True):
    e = []
    if not _s(d.get("name")) or not isinstance(d.get("ops"), list):
        return ["ops file needs name + ops list"]
    refs = set()
    for i, o in enumerate(d["ops"]):
        op, w = o.get("op"), f"op#{i} {o.get('op')}"
        if op == "delete":
            need = ["id"]
        elif op == "update":
            need = ["id"]
            if not (o.get("set") or o.get("clean_note") or o.get("note_append")):
                e.append(f"{w}: changes nothing (needs set, clean_note or note_append)")
        elif op == "merge":
            need = ["into", "from"]
        elif op == "phones":
            need = ["id", "map"]
        elif op == "add":
            need = ["id"]
            for f in ("phones", "emails", "urls"):
                if f in o:
                    _kv(o[f], f"{w}.{f}", e)
            if not any(o.get(f) for f in ("phones", "emails", "urls")):
                e.append(f"{w}: adds nothing")
        elif op == "remove":
            need = ["id"]
            if not any(o.get(f) for f in ("phones", "emails", "urls", "urls_matching")):
                e.append(f"{w}: needs phones, emails, urls or urls_matching")
            if "urls_matching" in o and not _s(o["urls_matching"]):
                e.append(f"{w}: urls_matching must be a string")
        elif op == "create":
            need = ["ref", "set"]
            if o.get("ref") in refs:
                e.append(f"{w}: duplicate ref {o.get('ref')}")
            refs.add(o.get("ref"))
            s = o.get("set", {})
            if not (s.get("first") or s.get("last") or s.get("org")):
                e.append(f"{w}: create needs a name")
            for f in ("phones", "urls", "emails"):
                if f in o:
                    _kv(o[f], f"{w}.{f}", e)
        elif op == "photo":
            need = ["id", "file"]
            f = o.get("file", "")
            if not os.path.isabs(f):
                e.append(f"{w}: file must be absolute")
            elif not f.lower().endswith((".jpg", ".jpeg")):
                e.append(f"{w}: photo must be JPEG")
            elif check_files:
                if not os.path.exists(f):
                    e.append(f"{w}: file missing")
                elif os.path.getsize(f) > MAX_PHOTO:
                    e.append(f"{w}: photo larger than ~200 KB ({os.path.getsize(f)} bytes)")
            if o.get("only_if_empty") is not True:
                e.append(f"{w}: photo ops from this module must set only_if_empty: true")
        else:
            e.append(f"{w}: unknown op")
            continue
        for k in need:
            if k not in o or o[k] in (None, ""):
                e.append(f"{w}: missing '{k}'")
    return e


KINDS = {"deck": validate_deck, "review": validate_review, "gallery": validate_gallery, "ops": validate_ops}
DIRS = {"decks": "deck", "reviews": "review", "galleries": "gallery", "ops": "ops"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workspace")
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--kind", choices=list(KINDS))
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    targets = [(Path(f), a.kind or DIRS.get(Path(f).parent.name)) for f in a.file]
    if a.workspace:
        W = Path(os.path.expanduser(a.workspace))
        for dname, kind in DIRS.items():
            for p in sorted((W / dname).glob("*.json")) if (W / dname).exists() else []:
                if a.all or p.name.startswith("telegram"):
                    targets.append((p, kind))
    if not targets:
        print("nothing to validate")
        return
    bad = 0
    for p, kind in targets:
        if not kind:
            print(f"? {p}: pass --kind")
            bad += 1
            continue
        try:
            errs = KINDS[kind](json.loads(p.read_text(encoding="utf-8")))
        except Exception as ex:  # noqa: BLE001
            errs = [f"cannot parse: {ex}"]
        print(("OK   " if not errs else "FAIL ") + f"{kind:8} {p.name}" + (f"  ({len(errs)} problems)" if errs else ""))
        for x in errs[:15]:
            print("       - " + x)
        bad += bool(errs)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
