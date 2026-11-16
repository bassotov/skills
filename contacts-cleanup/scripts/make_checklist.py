#!/usr/bin/env python3
"""Phase 7 ("Sync the chat apps"): build a tick-off checklist the user confirms in the cockpit instead of typing "done" in chat.

    make_checklist.py --workspace W [--name sync-checklist] [--noop-lines]      # writes reviews/sync-checklist.json
    make_checklist.py --workspace W --status                                   # after Submit: which items were ticked

One toggle item per instruction, ALL default off, submit button "I've done these":
  - one "Telegram (@account)" item per account found in W/telegram/*.config (label = the account's @username, else its name, else its
    short label): Settings -> Privacy and Security -> Data Settings -> Delete Synced Contacts, then turn Sync Contacts back on;
  - without any config but with Telegram chosen at kickoff (prefs.apps) or an export imported: one generic Telegram item;
  - --noop-lines adds "nothing to do" lines (WhatsApp reads the phone's contacts itself) for the user who wants to see them; otherwise
    the WhatsApp note is only in the review's hint, so nobody has to tick a no-op.
Nothing to do (no Telegram at all) -> writes nothing, removes a stale file and says so: mark the phase done and move on.

Hook it up like any review:
    $PY $S/scripts/make_checklist.py --workspace $W
    $PY $S/scripts/telegram/_validate.py --workspace $W --all
    python3 $S/scripts/state.py task sync review sync-checklist 2 --workspace $W
    python3 $S/scripts/state.py now "Refresh Telegram on your phone" "Tick each box as you finish it, then press the button." --open '#/review/sync-checklist' --eta 2 --workspace $W
then wait_for.py --name sync-checklist (background). Afterwards `--status` lists any unticked item (ask about it once; the Submit button
does not force every box).
"""
import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "telegram"))
import _validate as V  # noqa: E402

DEFAULT_WS = "~/ContactsCleanup"
STEP = "Settings → Privacy and Security → Data Settings → Delete Synced Contacts"
THEN = "then turn Sync Contacts back on"
TG_WHY = ("This only clears Telegram's old copy of your address book. No chats and no contacts on your phone are touched; "
          "Telegram re-reads the clean list within a minute.")


def _json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def ws(arg):
    return Path(os.path.expanduser(arg or DEFAULT_WS)).resolve()


def telegram_accounts(W):
    """[(account label, display)] for every W/telegram/<name>.config; display = @username, else name, else the label."""
    d = W / "telegram"
    out = []
    for cfg in sorted(d.glob("*.config")) if d.is_dir() else []:
        acct = cfg.stem
        meta = _json(d / f"{acct}.json", {}) or {}
        who = ("@" + meta["username"]) if meta.get("username") else (meta.get("name") or "")
        out.append((acct, who or ('account "%s"' % acct)))
    return out


def wants_telegram(W):
    apps = str((_json(W / "state.json", {}) or {}).get("prefs", {}).get("apps") or "").lower()
    return "telegram" in apps or (W / "sources" / "telegram").is_dir()


def wants_whatsapp(W):
    return "whatsapp" in str((_json(W / "state.json", {}) or {}).get("prefs", {}).get("apps") or "").lower()


def build(W, noop_lines=False):
    items = []
    accts = telegram_accounts(W)
    for acct, who in accts:
        items.append({"id": "telegram:" + acct, "default": False, "label": "Telegram (%s)" % who, "before": STEP, "after": THEN, "why": TG_WHY})
    if not accts and wants_telegram(W):
        items.append({"id": "telegram", "default": False, "label": "Telegram (your account)", "before": STEP, "after": THEN, "why": TG_WHY})
    if noop_lines and wants_whatsapp(W):
        items.append({"id": "whatsapp", "default": False, "label": "WhatsApp", "before": "Nothing to do",
                      "after": "it reads your phone's contacts by itself", "why": "WhatsApp has no copy of its own to clear."})
    if not items:
        return None
    hint = "On your phone, once per Telegram account, then tick it here. " + TG_WHY
    if wants_whatsapp(W) and not noop_lines:
        hint += " WhatsApp needs nothing: it reads the phone's contacts itself."
    return {"name": "sync-checklist", "title": "Refresh Telegram on your phone",
            "subtitle": "Telegram still holds the old address book. Do each line on your phone, tick it here, then press the button. "
                        "Nothing on this Mac changes.",
            "submit_label": "I've done these",
            "sections": [{"key": "sync", "type": "toggle", "title": "On your phone", "hint": hint, "items": items}]}


def status(W, name):
    rv = _json(W / "reviews" / (name + ".json"))
    if not rv:
        sys.exit("No review %s: run make_checklist.py first." % name)
    dec = (_json(W / "decisions" / (name + ".json"), {}) or {}).get("sections", {})
    todo, done = [], []
    for s in rv["sections"]:
        for it in s["items"]:
            on = (dec.get(s["key"], {}).get(it["id"]) or {}).get("on", it.get("default", False))
            (done if on else todo).append(it["label"])
    print("ticked: " + (", ".join(done) or "none"))
    print("not ticked: " + (", ".join(todo) or "none"))
    return 0 if not todo else 2


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workspace", default=DEFAULT_WS)
    ap.add_argument("--name", default="sync-checklist")
    ap.add_argument("--noop-lines", action="store_true", help="also list WhatsApp as a 'nothing to do' line")
    ap.add_argument("--status", action="store_true", help="after Submit: print which items were ticked (exit 2 when some were not)")
    a = ap.parse_args()
    W = ws(a.workspace)
    if a.status:
        sys.exit(status(W, a.name))
    rv = build(W, a.noop_lines)
    path = W / "reviews" / (a.name + ".json")
    if rv is None:
        path.unlink(missing_ok=True)
        print("Nothing to do in this step (no Telegram accounts or Telegram export found, and WhatsApp needs nothing). Mark the sync phase done.")
        return
    rv["name"] = a.name
    errs = V.validate_review(rv)
    if errs:
        sys.exit("internal error, checklist is invalid: " + "; ".join(errs))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(rv, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)
    n = len(rv["sections"][0]["items"])
    print("%s: %d item%s -> %s" % (a.name, n, "" if n == 1 else "s", path))
    for it in rv["sections"][0]["items"]:
        print("  - " + it["label"])


if __name__ == "__main__":
    main()
