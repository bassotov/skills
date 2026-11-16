#!/usr/bin/env python3
"""End this tool's Telegram sessions on Telegram's side (the "Contacts cleanup (Mac)" entry in Settings -> Devices), then delete
the local session + config files. The only Telegram write this skill makes; run it only from the wrap-up step the user approved.

    logout.py --workspace W --all | --account NAME [--keep-files]

Prints one line per account: <account>  LOGGED OUT | ALREADY ENDED | OFFLINE (files kept) | ERROR ...
Files are deleted after a successful log-out or when the session was already dead; when Telegram can't be reached they are
kept so the log-out can be retried (wrapup.py then tells the user to end it in Settings -> Devices instead).
"""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402


def local_files(W, acct):
    base = Path(C.session_base(W, acct))
    d = base.parent
    return [p for p in (base.with_name(base.name + ".session"), base.with_name(base.name + ".session-journal"),
                        C.config_path(W, acct), d / f"{acct}.json") if p.exists()]


async def logout(W, acct):
    if not Path(C.session_base(W, acct) + ".session").exists():
        return "NO SESSION"
    try:
        client = C.make_client(W, acct)
    except Exception:  # corrupt / not a session database: nobody can sign in with it, safe to delete
        return "UNUSABLE"
    try:
        await asyncio.wait_for(client.connect(), 30)
        if not await client.is_user_authorized():
            return "ALREADY ENDED"
        ok = await client.log_out()
        return "LOGGED OUT" if ok else "ERROR log_out returned False"
    except asyncio.TimeoutError:
        return "OFFLINE"
    except Exception as e:  # noqa: BLE001
        return f"ERROR {type(e).__name__}: {e}"
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws(ap)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--all", action="store_true")
    g.add_argument("--account")
    ap.add_argument("--keep-files", action="store_true")
    a = ap.parse_args()
    W = C.workspace(a.workspace)
    C.need_telethon(W)
    accts = C.accounts(W) if a.all else [a.account]
    bad = 0
    for acct in accts:
        st = asyncio.run(logout(W, acct))
        if st in ("LOGGED OUT", "ALREADY ENDED", "NO SESSION", "UNUSABLE") and not a.keep_files:
            for p in local_files(W, acct):
                p.unlink()
        if st not in ("LOGGED OUT", "ALREADY ENDED", "NO SESSION", "UNUSABLE"):
            bad += 1
            st += " (files kept)"
        print(f"{acct:<10} {st}")
    if not accts:
        print("no Telegram accounts in this workspace")
    sys.exit(2 if bad else 0)


if __name__ == "__main__":
    main()
