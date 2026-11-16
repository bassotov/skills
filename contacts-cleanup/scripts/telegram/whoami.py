#!/usr/bin/env python3
"""Verify saved Telegram sessions (read-only; one get_me call per account).

    whoami.py --workspace W [--account NAME | --all] [--json]

Prints one line per account:  <account>  OK  <name>  @username  +phone  id=N      or      <account>  NOT AUTHORIZED
Exit code 0 if every checked account is logged in, 2 otherwise.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402


async def check(W, acct):
    if not C.config_path(W, acct).exists():
        return {"account": acct, "status": "NO CONFIG"}
    if not Path(C.session_base(W, acct) + ".session").exists():
        return {"account": acct, "status": "NO SESSION"}
    client = C.make_client(W, acct)
    try:
        await asyncio.wait_for(client.connect(), 30)
        if not await client.is_user_authorized():
            return {"account": acct, "status": "NOT AUTHORIZED"}
        me = await client.get_me()
        return {"account": acct, "status": "OK", "id": me.id,
                "name": " ".join(x for x in (me.first_name, me.last_name) if x),
                "username": me.username, "phone": me.phone}
    except asyncio.TimeoutError:
        return {"account": acct, "status": "OFFLINE (cannot reach Telegram)"}
    except Exception as e:  # noqa: BLE001
        return {"account": acct, "status": f"ERROR {type(e).__name__}: {e}"}
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws(ap)
    ap.add_argument("--account")
    ap.add_argument("--all", action="store_true", help="every account found in W/telegram (default when no --account)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    W = C.workspace(a.workspace)
    C.need_telethon(W)
    accts = [a.account] if a.account and not a.all else C.accounts(W)
    if not accts:
        C.die(f"No Telegram accounts in {C.tg_dir(W)} - run login.py first.", 2)

    async def go():
        return [await check(W, x) for x in accts]
    res = asyncio.run(go())
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        for r in res:
            if r["status"] == "OK":
                print(f"{r['account']}\tOK\t{r['name']}\t@{r['username'] or '-'}\t+{r['phone'] or '?'}\tid={r['id']}")
            else:
                print(f"{r['account']}\t{r['status']}")
    sys.exit(0 if all(r["status"] == "OK" for r in res) else 2)


if __name__ == "__main__":
    main()
