#!/usr/bin/env python3
"""Download Telegram profile photos for cards that have none, and build the review gallery.

    photos.py --workspace W [--scope cards|deck|all] [--limit N] [--account NAME]
              [--include-name-matches] [--force] [--dry-run] [--snapshot contacts.json]

  cards (default)  cards linked to a Telegram account (by link or number) that have no photo yet
  deck             people shown in decks/telegram-people.json (so the swipe cards get avatars; needs build.py first)

Photos use cached input entities from the saved session (no username lookups, no ResolvePhone) and
download_profile_photo(download_big=True). Each file is normalised to JPEG, <=512 px, <200 KB
(macOS `sips`) -> W/media/photos/<userid>.jpg. A FloodWait stops cleanly and is reported.
Writes W/sources/telegram/photos.json and W/galleries/telegram-photos.json.
"""
import argparse
import asyncio
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

MAX_BYTES = 200 * 1024


def normalize_jpeg(src, dst):
    """Resize to <=512px JPEG under ~200 KB. Returns True on success. Uses sips (macOS) or Pillow."""
    src, dst = Path(src), Path(dst)
    if shutil.which("sips"):
        for q in (80, 70, 60, 50, 40):
            r = subprocess.run(["sips", "-Z", "512", "-s", "format", "jpeg", "-s", "formatOptions", str(q),
                                str(src), "--out", str(dst)], capture_output=True)
            if r.returncode == 0 and dst.exists() and dst.stat().st_size <= MAX_BYTES:
                return True
        return dst.exists() and dst.stat().st_size > 0
    try:
        from PIL import Image
        im = Image.open(src).convert("RGB")
        im.thumbnail((512, 512))
        for q in (80, 70, 60, 50, 40):
            im.save(dst, "JPEG", quality=q)
            if dst.stat().st_size <= MAX_BYTES:
                return True
        return True
    except ImportError:
        shutil.copy(src, dst)
        print("warning: neither sips nor Pillow available - photo not resized", file=sys.stderr)
        return True


def wanted_cards(W, snapshot, matches, people, include_name):
    cards = {c["id"]: c for c in C.load_snapshot(snapshot)}
    want, nophotoinfo = {}, 0
    for cid, info in matches["cards"].items():
        c = cards.get(cid)
        if not c or c["has_photo"]:
            continue
        if c["has_photo"] is None:
            nophotoinfo += 1
        prim = next((l for l in info["links"] if l.get("primary")), None)
        if not prim or prim["person"] not in people:
            continue
        if prim["method"] == "name" and not include_name:
            continue
        p = people[prim["person"]]
        if p.get("id"):
            want[cid] = {"person": prim["person"], "method": prim["method"]}
    return want, nophotoinfo


def wanted_deck(W, people):
    deck = C.read_json(Path(W) / "decks" / "telegram-people.json")
    if not deck:
        C.die("No decks/telegram-people.json yet - run build.py first.")
    out = {}
    for card in deck["cards"]:
        k = card["id"].split(":", 1)[1]
        if k in people and people[k].get("id"):
            out["deck:" + k] = {"person": k, "method": "deck"}
    return out


async def download(W, want, people, only_account, limit, force, media):
    from telethon import errors, functions
    by_acct, jobs = {}, 0
    for ref, w in want.items():
        p = people[w["person"]]
        if p["id"] is None:
            continue
        dst = media / f"{p['id']}.jpg"
        if dst.exists() and not force:
            continue
        accts = [a for a in p["accounts"] if not only_account or a == only_account]
        if accts:
            by_acct.setdefault(accts[0], {})[p["id"]] = dst
    got, none, stopped = {}, set(), None
    for acct, todo in by_acct.items():
        if limit is not None and jobs >= limit:
            break
        client = C.make_client(W, acct)
        try:
            await asyncio.wait_for(client.connect(), 30)
            if not await client.is_user_authorized():
                print(f"[{acct}] not authorized - skipped")
                continue
            refreshed = False
            for uid, dst in todo.items():
                if limit is not None and jobs >= limit:
                    break
                jobs += 1
                try:
                    try:
                        ent = await client.get_input_entity(uid)
                    except ValueError:
                        if refreshed:
                            raise
                        await client(functions.contacts.GetContactsRequest(hash=0))  # cheap: refills the entity cache
                        async for _ in client.iter_dialogs(limit=None):
                            pass
                        refreshed = True
                        ent = await client.get_input_entity(uid)
                    raw = media / f"{uid}.src.jpg"
                    f = await client.download_profile_photo(ent, file=str(raw), download_big=True)
                    if not f:
                        none.add(uid)
                    else:
                        if normalize_jpeg(f, dst):
                            got[uid] = dst
                        Path(f).unlink(missing_ok=True)
                except errors.FloodWaitError as e:
                    stopped = f"[{acct}] FloodWait: Telegram asks to wait {C.fmt_wait(e.seconds)}. Stopped; re-run later."
                    break
                except Exception as e:  # noqa: BLE001
                    print(f"[{acct}] skip {uid}: {type(e).__name__}")
                await asyncio.sleep(0.3)
        finally:
            await client.disconnect()
        if stopped:
            break
    return got, none, stopped


def build_gallery(W):
    """Rebuild galleries/telegram-photos.json from sources/telegram/photos.json. Returns item count."""
    W = Path(W)
    ph = C.read_json(C.src_dir(W) / "photos.json", {})
    matches = C.read_json(C.src_dir(W) / "matches.json")
    people = (C.read_json(C.src_dir(W) / "people.json") or {}).get("people", {})
    snap = Path(matches["meta"]["snapshot"]) if matches else C.latest_snapshot(W)
    cards = {c["id"]: c for c in C.load_snapshot(snap)} if snap and snap.exists() else {}
    items = []
    for cid, info in (ph.get("cards") or {}).items():
        p = people.get(info["person"])
        f = W / "media" / "photos" / f"{p['id']}.jpg" if p and p.get("id") else None
        if not f or not f.exists() or cid not in cards:
            continue
        sub = ("@" + p["usernames"][0]) if p["usernames"] else ""
        if info["method"] == "name":
            sub = (sub + " - " if sub else "") + "matched by name only"
        items.append({"id": cid, "title": cards[cid]["name"], "src": f"/media/photos/{p['id']}.jpg", "sub": sub})
    items.sort(key=lambda x: x["title"].lower())
    gpath = W / "galleries" / "telegram-photos.json"
    if not items:
        gpath.unlink(missing_ok=True)
        return 0
    C.write_json(gpath, {
        "name": "telegram-photos", "title": f"{len(items)} photos from Telegram",
        "subtitle": "These cards have no photo yet. Tap any that look wrong to remove them. Existing photos are never replaced.",
        "toggle_action": {"key": "remove", "label": "Remove"}, "items": items})
    return len(items)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws(ap)
    ap.add_argument("--scope", choices=["cards", "deck", "all"], default="cards")
    ap.add_argument("--limit", type=int, help="max downloads this run (testing)")
    ap.add_argument("--account")
    ap.add_argument("--snapshot")
    ap.add_argument("--include-name-matches", action="store_true", help="also fetch photos for name-only matches")
    ap.add_argument("--force", action="store_true", help="re-download existing files")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    W = C.workspace(a.workspace)
    people = C.load_people(W)["people"]
    matches = C.read_json(C.src_dir(W) / "matches.json")
    want, nophotoinfo = {}, 0
    if a.scope in ("cards", "all"):
        if not matches:
            C.die("No matches.json - run match.py first.")
        snap = Path(a.snapshot).expanduser() if a.snapshot else Path(matches["meta"]["snapshot"])
        want, nophotoinfo = wanted_cards(W, snap, matches, people, a.include_name_matches)
        print(f"{len(want)} cards without a photo are linked to a Telegram account")
        if nophotoinfo:
            print(f"note: the snapshot has no photo info for {nophotoinfo} of them; applying uses only_if_empty, "
                  "so existing photos are still safe")
    if a.scope in ("deck", "all"):
        dk = wanted_deck(W, people)
        print(f"{len(dk)} people in the telegram-people deck")
        want.update(dk)
    if a.dry_run:
        return
    media = W / "media" / "photos"
    media.mkdir(parents=True, exist_ok=True)
    C.need_telethon(W)
    got, none, stopped = asyncio.run(download(W, want, people, a.account, a.limit, a.force, media))
    prev = C.read_json(C.src_dir(W) / "photos.json", {"cards": {}, "none": []})
    ph = {"cards": prev.get("cards", {}), "none": sorted(set(prev.get("none", [])) | none)}
    for ref, w in want.items():
        p = people[w["person"]]
        if not ref.startswith("deck:") and p.get("id") and (media / f"{p['id']}.jpg").exists():
            ph["cards"][ref] = w
    C.write_json(C.src_dir(W) / "photos.json", ph)
    n = build_gallery(W)
    print(f"downloaded {len(got)} photos, {len(none)} accounts have no photo; gallery has {n} items")
    if stopped:
        print(stopped)
        sys.exit(1)


if __name__ == "__main__":
    main()
