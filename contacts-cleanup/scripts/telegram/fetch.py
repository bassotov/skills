#!/usr/bin/env python3
"""Pull contacts + private chats from logged-in Telegram accounts (READ-ONLY, cheap calls only).

    fetch.py --workspace W [--account NAME | --all] [--merge-only]

Per account it makes exactly two kinds of call: contacts.GetContacts and iter_dialogs. It never calls
ResolvePhone / ImportContacts / DeleteContacts (those trigger FloodWait or change your data) and never
reads message text. A FloodWait stops that account cleanly and is reported.

Writes  W/sources/telegram/<account>.json   (raw per-account dump)
        W/sources/telegram/people.json      (all accounts merged, keyed by Telegram user id; see _people.py)
"""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402
import _people  # noqa: E402


async def fetch_account(W, acct):
    from telethon import errors, functions
    res = {"account": acct, "ok": False, "stopped": None}
    client = C.make_client(W, acct)
    try:
        await asyncio.wait_for(client.connect(), 30)
        if not await client.is_user_authorized():
            res["error"] = "NOT AUTHORIZED - run login.py for this account"
            return res
        me = await client.get_me()
        dump = {"account": acct, "fetched": C.now_iso(),
                "me": {"id": me.id, "first": me.first_name, "last": me.last_name, "username": me.username,
                       "phone": me.phone},
                "contacts": [], "dialogs": [], "complete": False, "stopped": None}
        try:
            r = await client(functions.contacts.GetContactsRequest(hash=0))
            for u in r.users:
                dump["contacts"].append({
                    "id": u.id, "phone": u.phone, "username": u.username,
                    "usernames": [x.username for x in (getattr(u, "usernames", None) or []) if x.username],
                    "first": u.first_name, "last": u.last_name, "deleted": bool(u.deleted), "bot": bool(u.bot),
                    "mutual": bool(getattr(u, "mutual_contact", False))})
            async for d in client.iter_dialogs():
                if not d.is_user:
                    continue
                u = d.entity
                if getattr(u, "bot", False) or getattr(u, "deleted", False) or getattr(u, "is_self", False) \
                        or u.id in C.SERVICE_IDS or getattr(u, "support", False):
                    continue
                m = d.message
                action = type(getattr(m, "action", None)).__name__ if m is not None and getattr(m, "action", None) else None
                dump["dialogs"].append({
                    "id": u.id, "name": d.name, "phone": u.phone, "username": u.username,
                    "date": d.date.date().isoformat() if d.date else None,
                    "kind": "signup" if action == "MessageActionContactSignUp" else "message",
                    "out": bool(getattr(m, "out", False)), "unread": bool(d.unread_count),
                    "contact": bool(getattr(u, "contact", False))})
            dump["complete"] = True
            res["ok"] = True
        except errors.FloodWaitError as e:
            dump["stopped"] = f"FloodWait {e.seconds}s"
            res["stopped"] = f"FloodWait: Telegram asks to wait {C.fmt_wait(e.seconds)}. Partial data saved; retry later."
        C.write_json(C.src_dir(W) / f"{acct}.json", dump, private=True)
        res.update(contacts=len(dump["contacts"]), chats=len(dump["dialogs"]),
                   with_username=sum(1 for u in dump["contacts"] if u["username"]))
        return res
    except asyncio.TimeoutError:
        res["error"] = "cannot reach Telegram (timeout) - check the internet connection"
        return res
    except Exception as e:  # noqa: BLE001
        res["error"] = f"{type(e).__name__}: {e}"
        return res
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws(ap)
    ap.add_argument("--account")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--merge-only", action="store_true", help="skip the network, just rebuild people.json")
    a = ap.parse_args()
    W = C.workspace(a.workspace)
    bad = 0
    if not a.merge_only:
        C.need_telethon(W)
        accts = [a.account] if a.account and not a.all else C.accounts(W)
        if not accts:
            C.die(f"No Telegram accounts in {C.tg_dir(W)} - run login.py first.", 2)

        async def go():
            return [await fetch_account(W, x) for x in accts]
        for r in asyncio.run(go()):
            if r.get("error"):
                bad += 1
                print(f"[{r['account']}] ERROR {r['error']}")
            elif r.get("stopped"):
                bad += 1
                print(f"[{r['account']}] {r['stopped']}  (saved {r['contacts']} contacts, {r['chats']} chats so far)")
            else:
                print(f"[{r['account']}] {r['contacts']} contacts ({r['with_username']} with @username), "
                      f"{r['chats']} private chats")
    out = _people.merge_people(W)
    c = out["meta"]["counts"]
    print(f"people.json: {c['people']} people  ({c['contacts']} saved contacts, {c['with_chat']} with a chat date, "
          f"{c['with_username']} with @username, {c['with_phone']} with a phone) from accounts "
          f"{out['meta']['accounts'] or '-'} -> {C.src_dir(W) / 'people.json'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
