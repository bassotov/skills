#!/usr/bin/env python3
"""Write "Telegram login.command" into the workspace: a double-clickable file that runs login.py for the user.

    make_login_command.py --workspace W --accounts main,work [--python PY] [--out PATH]

The user double-clicks the file in Finder instead of pasting a long command into Terminal. It opens a Terminal window, goes to the
workspace, runs `login.py --workspace W --accounts ...` with the workspace's venv python and waits for a key at the end so the
"Logged in as ..." line can be read. The agent can reveal it for the user with:  open -R "W/Telegram login.command"
(or start it directly with `open "W/Telegram login.command"`, which opens the Terminal window).

Files created here carry no quarantine flag, so macOS runs them without a Gatekeeper prompt. Contains no secrets (paths and account
names only): api_id/api_hash are typed by the user into login.py and stored chmod 600 in W/telegram/.
"""
import argparse
import os
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

NAME = "Telegram login.command"
LOGIN = Path(__file__).resolve().parent / "login.py"

TEMPLATE = """#!/bin/bash
# Telegram login for the contacts cleanup. Double-click this file. It only talks to Telegram and stores the login in {ws_comment}/telegram
cd {ws} || {{ echo "Cannot open the workspace folder."; read -r -p "Press Return to close."; exit 1; }}
clear
echo "Connecting Telegram account(s): {accounts_comment}"
echo "Your messages are never read and nothing leaves this Mac. Answer the questions below, pressing Return after each."
echo
{py} {login} --workspace {ws} --accounts {accounts}
rc=$?
echo
if [ $rc -eq 0 ]; then
  echo "All done. You can close this window and tell Claude: done."
else
  echo "That did not finish. Scroll up to read the message, then tell Claude what it says."
fi
echo
if [ -t 0 ]; then read -n 1 -s -r -p "Press any key to close this window."; echo; fi
exit $rc
"""


def default_python(W):
    v = Path(W) / ".venv" / "bin" / "python"
    return str(v) if v.exists() else sys.executable


def has_telethon(py):
    try:
        return subprocess.run([py, "-c", "import telethon"], capture_output=True, timeout=30).returncode == 0
    except Exception:
        return False


def write_command(W, accounts, python=None, out=None):
    """Create the .command file (mode 755) and return its path. `accounts`: list of account names."""
    W = Path(W).expanduser().resolve()
    names = [a for a in accounts if a]
    if not names:
        raise ValueError("at least one account name is needed")
    for a in names:
        if not all(ch.isalnum() or ch in "-_" for ch in a):
            raise ValueError("account names may only contain letters, digits, - and _ (got %r)" % a)
    py = python or default_python(W)
    path = Path(out).expanduser() if out else W / NAME
    one_line = lambda x: x.replace("\n", " ")
    path.write_text(TEMPLATE.format(
        ws=shlex.quote(str(W)), ws_comment=one_line(str(W)), py=shlex.quote(py), login=shlex.quote(str(LOGIN)),
        accounts=",".join(names), accounts_comment=", ".join(names)), encoding="utf-8")
    os.chmod(path, 0o755)
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws(ap)
    ap.add_argument("--accounts", default="main", help="comma-separated account names, e.g. main,work (default: main)")
    ap.add_argument("--python", help="python that has telethon (default: <workspace>/.venv/bin/python, else this python)")
    ap.add_argument("--out", help="where to write the file (default: <workspace>/%s)" % NAME)
    a = ap.parse_args()
    W = C.workspace(a.workspace)
    try:
        path = write_command(W, [x.strip() for x in a.accounts.split(",")], a.python, a.out)
    except ValueError as e:
        C.die(str(e))
    py = a.python or default_python(W)
    print(f"wrote {path}")
    print(f'  reveal it for the user:  open -R {shlex.quote(str(path))}')
    if not has_telethon(py):
        print(f"  warning: {py} cannot import telethon yet. Run: bash <skill>/scripts/setup.sh --workspace {W} --with-telegram", file=sys.stderr)


if __name__ == "__main__":
    main()
