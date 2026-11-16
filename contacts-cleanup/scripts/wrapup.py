#!/usr/bin/env python3
"""Phase 8 ("Wrap up"): the clean-up + security close-out, as one cockpit review the user ticks through.

    wrapup.py --workspace W                 # inventory -> reviews/wrapup.json (prints what it found)
    wrapup.py --workspace W --apply         # after Submit: do what was ticked, verify, print what's left (exit 2 if anything failed)
    wrapup.py --workspace W --status        # the manual "close the doors" items that are still unticked

Section "Delete from this Mac" (we do it on Submit):
  telegram  ON   logins: ends the "Contacts cleanup (Mac)" session on Telegram's side (telegram/logout.py), then deletes
                 sessions, api keys and "Telegram login.command". The one item that is a real security risk if left.
  sources   ON   who-you-talk-to data read from chat apps (dates and counts; never message text)
  photos    ON   downloaded profile photos (media/)
  venv      ON   helper programs (.venv), nothing personal
  working   OFF  snapshots, decisions, ops, journal: names and numbers; deleting them ends Undo
  The backup (backup/) is never offered: it is the user's safety net. Its path goes in the hint.
Section "Close the doors" (the user does it, ticks when done; only the ones that apply):
  Full Disk Access granted for iMessage/calls/WhatsApp, an unencrypted iPhone backup made for WhatsApp, Telegram Desktop
  installed just for the export.
"""
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "wrapup"


def jl(p, d=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return d


def size(paths):
    t = 0
    for p in paths:
        if p.is_file():
            t += p.stat().st_size
        elif p.is_dir():
            t += sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    return t


def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u in ("B", "KB") else f"{n:.1f} {u}"
        n /= 1024


def groups(W):
    tg = [p for p in (W / "telegram", W / "Telegram login.command") if p.exists()]
    accts = sorted(p.stem for p in (W / "telegram").glob("*.config")) if (W / "telegram").is_dir() else []
    working = [W / d for d in ("snapshot", "decks", "reviews", "galleries", "decisions", "events", "ops", "journal") if (W / d).exists()]
    g = []
    if tg:
        who = ", ".join(accts) if accts else "saved files"
        g.append(("telegram", True, "Telegram logins",
                  f"{len(accts)} account(s): {who}",
                  "Log out on Telegram's side, then delete",
                  "Anyone with these files can read and send messages as you. Logging out also removes "
                  "\"Contacts cleanup (Mac)\" from Telegram → Settings → Devices.", tg))
    if (W / "sources").exists():
        g.append(("sources", True, "Chat activity", f"who you talk to and when ({human(size([W / 'sources']))}; no message text)",
                  "Delete", "Only needed to sort your contacts.", [W / "sources"]))
    if (W / "media").exists():
        g.append(("photos", True, "Downloaded photos", human(size([W / "media"])), "Delete",
                  "Photos are already on your contact cards.", [W / "media"]))
    if (W / ".venv").exists():
        g.append(("venv", True, "Helper programs", human(size([W / ".venv"])) + ", nothing personal", "Delete",
                  "Re-created automatically if you run a cleanup again.", [W / ".venv"]))
    if working:
        g.append(("working", False, "Working files", f"snapshots, your answers, change logs ({human(size(working))})",
                  "Delete (Undo stops working)", "They hold names and numbers. Keep them for a few weeks if you might want to undo something.",
                  working))
    return g


def manual(W):
    st = jl(W / "state.json", {}) or {}
    prefs = st.get("prefs", {})
    src = W / "sources"
    out = []
    fda = prefs.get("full_disk_access") or any((src / k).exists() for k in ("imessage", "calls")) or (src / "whatsapp").exists()
    if fda:
        app = prefs.get("full_disk_access") if prefs.get("full_disk_access") not in (None, "yes", "1") else "the app Claude runs in"
        out.append(("fda", "Full Disk Access", "System Settings → Privacy & Security → Full Disk Access",
                    f"switch off {app}", "It was only needed to read Messages, calls or WhatsApp. Switching it off is safe."))
    if prefs.get("iphone_backup") or (src / "whatsapp").exists():
        out.append(("iphone_backup", "iPhone backup made for WhatsApp", "Finder → your iPhone → Manage Backups",
                    "delete the backup from today, or turn \"Encrypt local backup\" back on",
                    "An unencrypted backup holds your messages in readable form."))
    if prefs.get("telegram_desktop_installed") or (src / "telegram" / "export").exists():
        out.append(("tdesktop", "Telegram Desktop", "If you installed it just for this: Applications → Telegram Desktop",
                    "move to Bin (and end its session in Telegram → Settings → Devices)",
                    "It stays logged in to your account until you remove it."))
    return out


def build(W):
    g, m = groups(W), manual(W)
    if not g and not m:
        return None
    backups = sorted((W / "backup").glob("*.vcf")) if (W / "backup").exists() else []
    keep = f"Your backup stays: {backups[-1]}" if backups else "Your backup stays in backup/."
    secs = []
    if g:
        secs.append({"key": "delete", "type": "toggle", "title": "Delete from this Mac",
                     "hint": "Ticked = deleted when you press the button. " + keep,
                     "items": [{"id": k, "default": d, "label": lab, "before": b, "after": a, "why": why}
                               for k, d, lab, b, a, why, _ in g]})
    if m:
        secs.append({"key": "doors", "type": "toggle", "title": "Close the doors",
                     "hint": "Things only you can switch off. Do each one, tick it, or leave it for later.",
                     "items": [{"id": k, "default": False, "label": lab, "before": b, "after": a, "why": why}
                               for k, lab, b, a, why in m]})
    n = sum(1 for x in g if x[1])
    return {"name": NAME, "title": "Tidy up and lock the doors",
            "subtitle": "Your contacts are done. This removes the temporary files and logins the cleanup needed. "
                        "Nothing here touches your contacts.",
            "submit_label": "Clean up", "sections": secs, "_default_on": n}


def ticked(W):
    rv = jl(W / "reviews" / f"{NAME}.json")
    if not rv:
        sys.exit("No reviews/wrapup.json: run wrapup.py first.")
    dec = (jl(W / "decisions" / f"{NAME}.json", {}) or {}).get("sections", {})
    out = {}
    for s in rv["sections"]:
        for it in s["items"]:
            out[(s["key"], it["id"])] = ((dec.get(s["key"], {}).get(it["id"]) or {}).get("on", it.get("default", False)), it["label"])
    return out


def apply(W):
    t = ticked(W)
    by = {k: paths for k, _d, _l, _b, _a, _w, paths in groups(W)}
    fails = 0
    order = ["telegram", "sources", "photos", "working", "venv"]  # venv last: logout.py needs telethon from it
    for key in order:
        on = t.get(("delete", key), (False,))[0]
        if not on or key not in by:
            continue
        if key == "venv" and fails:
            print("venv      kept (needed to retry the Telegram log-out)")
            continue
        if key == "telegram":
            py = W / ".venv" / "bin" / "python"
            r = subprocess.run([str(py if py.exists() else sys.executable), str(HERE / "telegram" / "logout.py"),
                                "--workspace", str(W), "--all"], capture_output=True, text=True)
            print(r.stdout.rstrip() or r.stderr.rstrip())
            if r.returncode != 0:
                fails += 1
                print("  Telegram couldn't be reached for some account: files kept. Retry later, or end \"Contacts cleanup (Mac)\" "
                      "in Telegram → Settings → Devices and run --apply again.")
                continue
        for p in by[key]:
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            elif p.exists():
                p.unlink()
        left = [p for p in by[key] if p.exists()]
        print(f"{key:<9} {'FAILED: ' + ', '.join(map(str, left)) if left else 'deleted'}")
        fails += bool(left)
    # verify: nothing Telegram-ish left anywhere in the workspace
    stray = [p for p in W.rglob("*") if p.suffix in (".session", ".config") or p.name.endswith(".session-journal")]
    if t.get(("delete", "telegram"), (False,))[0] and stray:
        fails += 1
        print("still present: " + ", ".join(map(str, stray)))
    kept = [k for k in order if k in by and not t.get(("delete", k), (False,))[0]]
    if kept:
        print("kept: " + ", ".join(kept))
    todo = [lab for (s, _i), (on, lab) in t.items() if s == "doors" and not on]
    if todo:
        print("not done yet (ask once): " + "; ".join(todo))
    return 2 if fails else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workspace", default="~/ContactsCleanup")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    W = Path(os.path.expanduser(a.workspace)).resolve()
    if a.apply:
        sys.exit(apply(W))
    if a.status:
        todo = [lab for (s, _i), (on, lab) in ticked(W).items() if s == "doors" and not on]
        print("not done: " + ("; ".join(todo) or "none"))
        sys.exit(2 if todo else 0)
    rv = build(W)
    path = W / "reviews" / f"{NAME}.json"
    if rv is None:
        if path.exists():
            path.unlink()
        print("Nothing to clean up: mark the phase done.")
        return
    rv.pop("_default_on")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rv, ensure_ascii=False, indent=1), encoding="utf-8")
    for s in rv["sections"]:
        print(f"{s['title']}:")
        for it in s["items"]:
            print(f"  [{'x' if it['default'] else ' '}] {it['label']}: {it['before']}")
    print(f"-> {path}")


if __name__ == "__main__":
    main()
