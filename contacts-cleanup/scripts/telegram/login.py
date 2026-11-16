#!/usr/bin/env python3
"""Log in to one or more Telegram accounts and save local sessions.  *** The USER runs this in their own Terminal. ***

    python3 login.py --workspace ~/ContactsCleanup --accounts main,work [--phone +4477...] [--qr | --code]
    python3 login.py --workspace ~/ContactsCleanup --account main            # one account (default name: main)

Normally the user does not type this: `make_login_command.py` (called by `setup.sh --with-telegram`) writes a double-clickable
"Telegram login.command" into the workspace that runs exactly this.

Why the user runs it: the agent cannot type into an interactive prompt, and the api_hash / login code /
2FA password must never pass through the chat.

What it does, per account (accounts are done one after another in a single run)
  1. api_id + api_hash: asked (hash hidden) only when no account in W/telegram has them yet; every further account reuses
     the same pair, because ONE my.telegram.org app works for all of a person's accounts. Stored chmod 600 in
     W/telegram/<account>.config
  2. method: the FIRST account logs in with a code (phone number -> code sent to the Telegram app / SMS / e-mail, and the
     script says WHERE the code went); from the SECOND account on QR login is the default (scan it in Telegram ->
     Settings -> Devices -> Link Desktop Device; no phone number, no code). --code forces the code flow, --qr forces QR.
  3. code prompt also accepts "sms" (resend by the next method), "qr" (switch to QR login) or "quit"; the 2FA cloud
     password is asked (hidden) if the account has one. A QR that times out falls back to code login automatically
     (unless --qr was given explicitly).
  4. prints "Logged in as ..." and writes W/telegram/<account>.json (non-secret: id, name, username)
A non-secret diagnostic log (no codes, passwords or hashes) is written to W/telegram/login-<account>.log
so the agent can see what went wrong.
"""
import argparse
import asyncio
import getpass
import re
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

SENT_WHERE = {
    "SentCodeTypeApp": 'in your Telegram app: open the chat named "Telegram" (on a phone or desktop where this '
                       "account is already logged in). It is NOT an SMS.",
    "SentCodeTypeSms": "by SMS to that phone number.",
    "SentCodeTypeCall": "by a phone call that reads the code out.",
    "SentCodeTypeFlashCall": "by a flash call: the code is the last digits of the calling number.",
    "SentCodeTypeMissedCall": "by a missed call: the code is the last digits of the calling number.",
    "SentCodeTypeEmailCode": "to your login e-mail address.",
    "SentCodeTypeFragmentSms": "via Fragment (anonymous number) - open fragment.com to read it.",
    "SentCodeTypeFirebaseSms": "by SMS to that phone number.",
    "SentCodeTypeSmsWord": "by SMS (a word, not digits).",
    "SentCodeTypeSmsPhrase": "by SMS (a phrase, not digits).",
    "SentCodeTypeSetUpEmailRequired": "-- Telegram wants you to set up a login e-mail first. Use QR login instead: "
                                      "re-run with --qr.",
}


class Login:
    """Interactive login. `ask`/`secret`/`say` are injectable so the flow can be tested with a fake client."""

    def __init__(self, W, account, client, ask=input, secret=getpass.getpass, say=print, qr_wait=25, qr_total=300):
        self.W, self.account, self.client = W, account, client
        self.ask, self.secret, self.say = ask, secret, say
        self.qr_wait, self.qr_total = qr_wait, qr_total
        self.qr_timed_out = False
        self.logfile = C.tg_dir(W, create=True) / f"login-{account}.log"

    # -- logging (never pass secrets in here)
    def log(self, msg):
        with open(self.logfile, "a", encoding="utf-8") as f:
            f.write(f"{C.now_iso()} {msg}\n")

    def out(self, msg=""):
        self.say(msg)
        if msg:
            self.log("> " + msg.replace("\n", " | "))

    # -- helpers
    def forget_bad_credentials(self):
        """Drop the saved app credentials that Telegram rejected (this account's, and any not-yet-logged-in account that copied them)."""
        bad = C.read_config(self.W, self.account)
        for name in C.accounts(self.W):
            same = bad and C.read_config(self.W, name) == bad
            if name == self.account or (same and not (C.tg_dir(self.W) / f"{name}.json").exists()):
                C.config_path(self.W, name).unlink(missing_ok=True)
        self.log("api credentials rejected by Telegram: forgot the saved config")

    def describe(self, sent):
        t = type(sent.type).__name__
        where = SENT_WHERE.get(t, f"({t}) - if nothing arrives, type 'qr' to use QR login.")
        extra = ""
        pat = getattr(sent.type, "pattern", None) or getattr(sent.type, "email_pattern", None)
        if pat:
            extra = f" (e-mail looks like {pat})"
        nxt = type(sent.next_type).__name__ if getattr(sent, "next_type", None) else None
        self.log(f"code sent: type={t} next={nxt}")
        self.out(f"\n>>> Login code sent {where}{extra}")
        if nxt:
            self.out(f"    Nothing arrived? Type 'sms' to resend by the next method ({nxt.replace('SentCodeType', '')}).")
        else:
            self.out("    No other delivery method is available. If nothing arrives, type 'qr' (QR login) or wait a few minutes.")

    async def finish(self):
        me = await self.client.get_me()
        name = " ".join(x for x in (me.first_name, me.last_name) if x)
        handle = f"@{me.username}" if me.username else "no username"
        phone = f"+{me.phone}" if me.phone else "phone hidden"
        C.write_json(C.tg_dir(self.W) / f"{self.account}.json", {
            "account": self.account, "user_id": me.id, "name": name, "username": me.username, "phone": me.phone,
            "logged_in": C.now_iso()}, private=True)
        C.lock_session_files(self.W, self.account)
        self.log(f"login ok: id={me.id}")
        self.out(f"\nLogged in as {name} ({handle}, {phone}).")
        self.out("Session saved locally. You can close this window and go back to Claude.")
        return me

    # -- password (2FA)
    async def password_flow(self):
        from telethon import errors
        hint = ""
        try:
            from telethon import functions
            pw = await self.client(functions.account.GetPasswordRequest())
            hint = getattr(pw, "hint", "") or ""
        except Exception:
            pass
        self.out("\nThis account has a cloud password (two-step verification).")
        if hint:
            self.out(f"Hint: {hint}")
        for _ in range(3):
            pwd = self.secret("Cloud password (hidden): ")
            try:
                await self.client.sign_in(password=pwd)
                self.log("2fa ok")
                return True
            except errors.PasswordHashInvalidError:
                self.out("Wrong password, try again.")
            except errors.FloodWaitError as e:
                self.out(f"Telegram says: wait {C.fmt_wait(e.seconds)} before trying again.")
                return False
        self.out("Too many wrong passwords. Re-run this script to try again.")
        return False

    # -- QR login
    @staticmethod
    def render_qr(url, color=True):
        try:
            import qrcode
        except ImportError:
            return "(Install the 'qrcode' package to see the QR: pip install qrcode)\n" + url
        q = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_L)
        q.add_data(url)
        q.make(fit=True)
        m = q.get_matrix()
        if len(m) % 2:
            m.append([False] * len(m[0]))
        lines = []
        for y in range(0, len(m), 2):
            row = ""
            for x in range(len(m[0])):
                top, bot = m[y][x], m[y + 1][x]
                row += "█" if top and bot else "▀" if top else "▄" if bot else " "
            lines.append(("\033[30;47m" + row + "\033[0m") if color else row)
        return "\n".join(lines)

    async def qr_flow(self):
        from telethon import errors
        self.log("qr login started")
        qr = await self.client.qr_login()
        t0 = time.time()
        tty = sys.stdout.isatty()
        while time.time() - t0 < self.qr_total:
            if tty and self.say is print:
                print("\033[H\033[J", end="")  # clear the screen so the refreshed QR stays in place
            self.say(self.render_qr(qr.url, color=tty))
            self.say("\nOn the phone where this Telegram account is logged in:")
            self.say("  Settings -> Devices -> Link Desktop Device -> scan this QR.")
            self.say("(the QR refreshes by itself every ~25 s; Ctrl+C to cancel)")
            try:
                await qr.wait(self.qr_wait)
                self.log("qr scanned")
                return True
            except asyncio.TimeoutError:
                await qr.recreate()
            except errors.SessionPasswordNeededError:
                self.log("qr scanned, 2fa needed")
                return await self.password_flow()
        self.qr_timed_out = True
        self.out("QR timed out after a few minutes. Re-run the script to try again.")
        return False

    # -- code login
    async def code_flow(self, phone):
        from telethon import errors
        try:
            sent = await self.client.send_code_request(phone)
        except errors.PhoneNumberInvalidError:
            self.out("Telegram says that phone number is invalid. Use the international format, e.g. +447700900123.")
            return None
        except errors.PhoneNumberBannedError:
            self.out("Telegram says this number is banned.")
            return False
        except errors.ApiIdInvalidError:
            self.forget_bad_credentials()
            self.out("Telegram rejected the api_id / api_hash (probably a typo). I forgot them: run this login again and enter\n"
                     "both again, copying them from https://my.telegram.org -> API development tools.")
            return False
        except errors.FloodWaitError as e:
            self.out(f"Telegram asks you to wait {C.fmt_wait(e.seconds)} before another code. Try later, or use --qr.")
            return False
        self.describe(sent)
        for _ in range(8):
            code = self.ask("Login code  (or: sms = resend, qr = QR login, quit): ").strip().replace(" ", "").replace("-", "")
            low = code.lower()
            if low in ("quit", "q", "exit"):
                self.out("Cancelled.")
                return False
            if low == "qr":
                return await self.qr_flow()
            if low in ("sms", "resend", "r"):
                try:
                    sent = await self.client.send_code_request(phone)  # 2nd call = ResendCode via next method
                    self.describe(sent)
                except errors.FloodWaitError as e:
                    self.out(f"Telegram asks you to wait {C.fmt_wait(e.seconds)} before resending.")
                except Exception as e:
                    self.out(f"Could not resend: {type(e).__name__}: {e}")
                continue
            if not code:
                continue
            try:
                await self.client.sign_in(phone, code, phone_code_hash=getattr(sent, "phone_code_hash", None))
                self.log("code accepted")
                return True
            except errors.SessionPasswordNeededError:
                self.log("code accepted, 2fa needed")
                return await self.password_flow()
            except errors.PhoneCodeInvalidError:
                self.out("That code is wrong. Check it and try again (or type 'sms').")
            except errors.PhoneCodeExpiredError:
                self.out("That code expired. Sending a fresh one...")
                try:
                    sent = await self.client.send_code_request(phone)
                    self.describe(sent)
                except errors.FloodWaitError as e:
                    self.out(f"Telegram asks you to wait {C.fmt_wait(e.seconds)}.")
                    return False
            except errors.PhoneNumberUnoccupiedError:
                self.out("This number has no Telegram account.")
                return False
            except errors.FloodWaitError as e:
                self.out(f"Too many attempts. Telegram asks you to wait {C.fmt_wait(e.seconds)}.")
                return False
        self.out("Too many attempts. Re-run the script, or use --qr.")
        return False

    async def run(self, phone=None, use_qr=False, qr_fallback=False):
        """qr_fallback: QR was chosen as a default (not demanded with --qr), so a QR that times out or errors falls back to code login."""
        await self.client.connect()
        if await self.client.is_user_authorized():
            self.out("This account is already logged in.")
            await self.finish()
            return True
        ok = None
        if use_qr:
            self.qr_timed_out = False
            try:
                ok = await self.qr_flow()
            except Exception as e:  # noqa: BLE001
                if not qr_fallback:
                    raise
                self.log(f"qr failed: {type(e).__name__}: {e}")
                self.qr_timed_out = True
            if not ok and qr_fallback and self.qr_timed_out:
                self.out("\nQR login didn't complete, so let's use a login code instead.")
                ok = None
                use_qr = False
        if not use_qr and ok is None:
            while ok is None:  # None = phone rejected, ask again
                p = phone or self.ask("Phone number with country code (e.g. +447700900123): ").strip()
                phone = None
                p = "+" + C.digits(p) if C.digits(p) else p
                self.log("phone entered (\u2026" + C.digits(p)[-2:] + ")")
                ok = await self.code_flow(p)
        if ok:
            await self.finish()
        return bool(ok)


def prompt_credentials(W, account, api_id_arg, ask=input, secret=getpass.getpass):
    print(f"\nFirst time. You need your own Telegram API app (free, 1 minute; one app works for all your Telegram accounts):")
    print("  1. Open https://my.telegram.org and log in with this account's phone number")
    print("  2. Click 'API development tools' -> create an application (any name, e.g. 'contacts')")
    print("  3. Copy the 'App api_id' (a number) and 'App api_hash' (32 characters)")
    print("Both stay on this Mac, in " + str(C.config_path(W, account)) + " (permissions 600).\n")
    api_id = api_id_arg
    for _ in range(3):
        if not api_id:
            api_id = ask("api_id: ").strip()
        if str(api_id).isdigit():
            break
        print("api_id must be a number.")
        api_id = None
    else:
        C.die("Giving up: no valid api_id.")
    for _ in range(3):
        h = secret("api_hash (hidden - just paste, nothing shows): ").strip()
        if re.fullmatch(r"[0-9a-fA-F]{32}", h):
            break
        print("api_hash should be 32 hex characters. Try again.")
    else:
        C.die("Giving up: no valid api_hash.")
    C.write_config(W, account, int(api_id), h)
    return int(api_id), h


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws(ap)
    ap.add_argument("--account", default=None, help="a short name for one Telegram account (default: main)")
    ap.add_argument("--accounts", help="several accounts in one run, comma-separated, e.g. main,work")
    ap.add_argument("--api-id", type=int)
    ap.add_argument("--phone", help="skip the phone prompt (first account only)")
    ap.add_argument("--qr", action="store_true", help="log in by scanning a QR for every account in this run (no fallback to a code)")
    ap.add_argument("--code", action="store_true", help="log in with a code for every account (QR is the default from the second account on)")
    ap.add_argument("--reset", action="store_true", help="forget the saved session and api_id/api_hash of the listed accounts (an app saved for another account is still reused)")
    return ap


def account_list(a):
    """-> list of unique, validated account names (from --accounts, else --account, else main)."""
    raw = [x.strip() for x in (a.accounts.split(",") if a.accounts else [a.account or "main"]) if x.strip()]
    if not raw:
        C.die("--accounts needs at least one name, e.g. --accounts main,work")
    seen = []
    for name in raw:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            C.die("account names may only contain letters, digits, - and _ (got %r)" % name)
        if name not in seen:
            seen.append(name)
    return seen


def logged_in_elsewhere(W, account):
    """True when another account of this workspace already has a saved login (its <name>.json written by login.py)."""
    return any((C.tg_dir(W) / f"{o}.json").exists() for o in C.accounts(W) if o != account)


def use_qr_for(W, account, force_qr=False, force_code=False):
    """-> (use_qr, is_default). Code for the first account; QR from the second on (another account is already logged in)."""
    if force_qr:
        return True, False
    if force_code:
        return False, False
    return logged_in_elsewhere(W, account), True


def resolve_credentials(W, account, api_id_arg, ask=input, secret=getpass.getpass, say=print):
    """api_id/api_hash for `account`: its own saved config, else another account's (one my.telegram.org app serves all accounts),
    else ask. Returns (api_id, api_hash)."""
    cfg = C.read_config(W, account, api_id_arg)
    if cfg:
        return cfg
    for other in C.accounts(W):
        if other == account:
            continue
        cfg = C.read_config(W, other, api_id_arg)
        if cfg:
            C.write_config(W, account, cfg[0], cfg[1])
            say(f"Using the same Telegram app (api_id {cfg[0]}) as account '{other}': one my.telegram.org app works for all your accounts.")
            return cfg
    return prompt_credentials(W, account, api_id_arg, ask=ask, secret=secret)


def login_one(W, account, cfg, phone, use_qr, qr_fallback):
    from telethon import TelegramClient
    client = TelegramClient(C.session_base(W, account), cfg[0], cfg[1], flood_sleep_threshold=0, device_model=C.DEVICE_NAME)
    login = Login(W, account, client)
    login.log(f"start account={account} api_id={cfg[0]} qr={use_qr} fallback={qr_fallback}")

    async def amain():
        try:
            return await login.run(phone=phone, use_qr=use_qr, qr_fallback=qr_fallback)
        except Exception as e:  # noqa: BLE001
            login.log("FAILED " + type(e).__name__ + ": " + str(e))
            login.log(traceback.format_exc().replace(str(cfg[1]), "<hash>"))
            print(f"\nFAILED: {type(e).__name__}: {e}\n(Details were saved to {login.logfile})")
            return False
        finally:
            try:
                await client.disconnect()
            except Exception:
                pass
            C.lock_session_files(W, account)

    return asyncio.run(amain())


def main():
    a = build_parser().parse_args()
    if a.qr and a.code:
        C.die("--qr and --code contradict each other: pick one.")
    if a.account and a.accounts:
        C.die("Use either --account NAME or --accounts a,b,c, not both.")
    W = C.workspace(a.workspace)
    names = account_list(a)
    C.need_telethon(W)
    C.tg_dir(W, create=True)
    if a.reset:
        for name in names:
            for ext in (".config", ".session", ".session-journal", ".json"):
                (C.tg_dir(W) / f"{name}{ext}").unlink(missing_ok=True)
    results = {}
    try:
        for i, name in enumerate(names):
            if len(names) > 1:
                print(f"\n=== Account {i + 1} of {len(names)}: {name} ===")
            cfg = resolve_credentials(W, name, a.api_id)
            use_qr, is_default = use_qr_for(W, name, a.qr, a.code)
            if use_qr and is_default:
                print("This is another account, so we'll use a QR code (no phone number or code to type). Add --code to type a code instead.")
            results[name] = login_one(W, name, cfg, a.phone if i == 0 else None, use_qr, qr_fallback=is_default)
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(130)
    if len(names) > 1:
        done = [n for n, ok in results.items() if ok]
        failed = [n for n, ok in results.items() if not ok]
        print("\nLogged in: " + (", ".join(done) or "none") + (("   |   NOT logged in: " + ", ".join(failed)) if failed else ""))
        if failed:
            print("Run the same login again to retry the ones that failed (the ones that worked are skipped).")
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
