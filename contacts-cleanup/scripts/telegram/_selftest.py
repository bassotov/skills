#!/usr/bin/env python3
"""Offline self-test for the Telegram module (synthetic data only, no network, no real accounts).

    python3 _selftest.py            # use W/.venv/bin/python (or any python with telethon) to include the login test

Builds a tiny fake workspace in a temp dir and drives fetch(merge) -> match -> build -> ops with the real CLIs,
validates every produced file against the contract, and runs login.py's flow against a scripted fake client.
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ENV = dict(os.environ, CC_TODAY="2026-11-15")
FAILS = []


def run(*args):
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, env=ENV)
    if r.returncode not in (0,):
        print(r.stdout, r.stderr)
        raise SystemExit(f"command failed: {args}")
    return r.stdout


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def jl(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def card(i, name, phones=(), urls=(), photo=False, nick="", first=None, last=None):
    f, l = (first, last) if first is not None else ((name.split(" ", 1) + [""])[:2])
    return {"id": i, "name": name, "first": f, "last": l, "org": "", "nick": nick, "note": "",
            "phones": list(phones), "emails": [], "urls": list(urls), "has_photo": photo}


def person(uid, name, phone=None, username=None, chat=None, contact=True, kind="message", out=True, unread=False):
    return {"id": uid, "name": name, "phone": phone, "username": username, "date": chat, "kind": kind,
            "out": out, "unread": unread, "contact": contact}


def contact(uid, first, last="", phone=None, username=None):
    return {"id": uid, "first": first, "last": last, "phone": phone, "username": username, "usernames": [],
            "deleted": False, "bot": False}


def build_world(W):
    (W / "snapshot").mkdir(parents=True)
    (W / "decisions").mkdir()
    (W / "sources" / "telegram").mkdir(parents=True)
    cur = [
        card("c1", "Anna Petrova", ["+7 913 111-00-01"]),
        card("c2", "Ben Okafor", ["+65 9137 0002"], ["https://t.me/benok"]),
        card("c3", "Dmitry Kuznetsov", ["+7 913 111-00-03"]),
        card("c4", "Old Corp Guy", ["+7 913 111-00-04"]),
        card("c5", "Two People", ["+7 913 111-00-05", "+44 7700 900105"]),
        card("c6", "Maria Ivanova", ["+7 913 111-00-06"]),
        card("c6b", "Maria Ivanova", ["+7 913 111-00-66"]),
        card("c8", "Stas Belov"),
        card("c9", "Kolya Nine", ["+7 913 111-00-09"], ["https://t.me/@id100109"]),
        card("c12", "Zoe Photo", ["+7 913 111-00-12"], photo=True),
        card("c13", "Tom Renamed", ["+7 913 111-00-13"]),
    ]
    prev = [dict(c) for c in cur if c["id"] != "c13"] + [
        card("c13", "Tomas Oldname", ["+7 913 111-00-13"]),
        card("gone1", "Rejected Person", ["+7 913 111-00-10"]),
    ]
    (W / "snapshot" / "contacts-20261115-100000.json").write_text(json.dumps(prev))
    (W / "snapshot" / "contacts-20261115-110000.json").write_text(json.dumps(cur))
    (W / "decisions" / "icloud-triage.json").write_text(json.dumps(
        {"kind": "deck", "decisions": {"gone1": "delete", "c1": "keep"}}))
    a = {"account": "a", "me": {"id": 999, "first": "Me"}, "complete": True,
         "contacts": [contact(101, "Anna", "Petrova", "79131110001", "annap"),
                      contact(104, "Olga", "Smirnova", "79131110004"),
                      contact(105, "Two", "People", "79131110005"),
                      contact(106, "Two", "Other", "447700900105", "tomp"),
                      contact(108, "Stas", "B", "79131110008", "stasb"),
                      contact(100109, "Kolya", "Nine", "79131110009", "kolya9"),
                      contact(110, "Rejected", "Person", "79131110010"),
                      contact(111, "Лена", "Комарова", "79131110011", "lenakom"),
                      contact(113, "Old", "Friend", "79131110015"),
                      contact(114, "Never", "Chatted", "79131110014"),
                      contact(117, "Tomas", "Oldname", "79131110013")],
         "dialogs": [person(101, "Anna Petrova", "79131110001", "annap", "2026-10-01"),
                     person(102, "Ben Okafor", None, "benok", "2026-01-01"),
                     person(107, "Мария Иванова", None, None, "2026-03-03", contact=False),
                     person(111, "Лена Комарова", "79131110011", "lenakom", "2026-09-01"),
                     person(112, "John Smith", None, "jsmith", "2023-05-05", contact=False),
                     person(113, "Old Friend", "79131110015", None, "2015-05-05"),
                     person(115, "Батон", None, None, "2026-02-02", contact=False),
                     person(116, "Joined Recently", None, None, "2026-11-01", kind="signup", contact=False),
                     person(118, "Spammy Sam", None, None, "2026-11-10", contact=False, out=False, unread=True),
                     person(103, "Дмитрий Кузнецов", None, None, "2026-06-06", contact=False),
                     person(999, "Saved Messages", None, None, "2026-11-14")]}
    b = {"account": "b", "me": {"id": 998, "first": "Me2"}, "complete": True,
         "contacts": [contact(101, "Anna", "Petrova", "79131110001", "annap")],
         "dialogs": [person(101, "Anna Petrova", "79131110001", "annap", "2026-11-01")]}
    (W / "sources" / "telegram" / "a.json").write_text(json.dumps(a))
    (W / "sources" / "telegram" / "b.json").write_text(json.dumps(b))


def test_pipeline():
    print("== pipeline")
    W = Path(tempfile.mkdtemp(prefix="cc-tg-selftest-"))
    build_world(W)
    run(HERE / "fetch.py", "--workspace", W, "--merge-only")
    people = jl(W / "sources/telegram/people.json")["people"]
    check(len(people) == 18 and "999" not in people, f"merged 18 people, own account excluded ({len(people)})")
    check(people["101"]["accounts"] == ["a", "b"] and people["101"]["last_chat"] == "2026-11-01",
          "same user id across accounts merged, newest chat date wins")
    check(people["116"]["last_chat"] is None and people["116"]["joined_on"] == "2026-11-01",
          "'joined Telegram' service message is not a chat")
    out = run(HERE / "match.py", "--workspace", W)
    m = jl(W / "sources/telegram/matches.json")
    st = {k: v["status"] for k, v in m["people"].items()}
    check(m["people"]["101"].get("method") == "phone" and m["people"]["101"]["card"] == "c1", "101 -> c1 by phone")
    check(m["people"]["102"].get("method") == "url", "102 -> c2 by existing t.me link")
    check(m["people"]["100109"].get("method") == "url", "100109 -> c9 via Telegram-iOS t.me/@id link")
    check(m["people"]["103"].get("method") == "name" and m["people"]["103"]["card"] == "c3",
          "Cyrillic name matched by transliteration -> c3 (name)")
    check(st["104"] == "reassigned", "number now owned by a different name -> reassigned")
    check(any(s["card"] == "c5" for s in m["split"]), "card with 2 different accounts -> split")
    check(st["107"] == "ambiguous" and set(m["ambiguous"][0]["cards"]) == {"c6", "c6b"}, "two same-name cards -> ambiguous")
    check(m["people"]["117"].get("method") == "phone" and m["people"]["117"]["card"] == "c13",
          "matched by phone to a renamed card (original name kept in older snapshot)")
    check(st["108"] == "unmatched", "'Stas B' stays unmatched (attach happens at ops time)")
    check(st["110"] == "unmatched", "rejected person is unmatched (filtered in build)")
    run(HERE / "build.py", "--workspace", W, "--all")
    deck = jl(W / "decks/telegram-people.json")
    ids = {c["id"] for c in deck["cards"]}
    check("tg:110" not in ids, "person whose number was deleted in triage is not offered again")
    check({"tg:108", "tg:111", "tg:112", "tg:113", "tg:114", "tg:115", "tg:116", "tg:118"} <= ids, "deck has the new people")
    bk = {c["id"]: c["bucket"] for c in deck["cards"]}
    check(bk["tg:111"] == "recent" and bk["tg:112"] == "mid" and bk["tg:113"] == "old" and bk["tg:114"] == "never",
          "buckets by last chat: recent / 2-4y / older / never")
    sug = {c["id"]: c.get("suggest") for c in deck["cards"]}
    check(sug["tg:111"] == "keep" and sug["tg:113"] == "delete" and sug["tg:118"] is None,
          "suggestions: keep recent, delete old, no suggestion for an unread stranger")
    check(any("Stas Belov" in f["text"] for c in deck["cards"] if c["id"] == "tg:108" for f in c["flags"]),
          "deck warns that 'Stas B' is probably an existing card")
    # default build: only people chatted with in the last 4 years; the rest is counted, not listed
    out = run(HERE / "build.py", "--workspace", W)
    deck = jl(W / "decks/telegram-people.json")
    ids2 = {c["id"] for c in deck["cards"]}
    check(ids2 == {"tg:111", "tg:112", "tg:115", "tg:118"},
          "default build hides the 5+ years, never-chatted and joined-only people, keeps the rest (%s)" % sorted(ids2))
    check(deck["hidden"] == {"count": 4, "old": 1, "never": 3, "years": 4} and "4 older or never-chatted people are hidden" in deck["subtitle"],
          "hidden count is in the deck subtitle and the deck's additive 'hidden' field")
    check("+4 older or never-chatted people hidden" in out and "--all" in out, "build summary reports the hidden people and how to see them")
    check({b["key"] for b in deck["buckets"]} == {"recent", "mid"}, "no empty/hidden piles in the deck")
    run(HERE / "build.py", "--workspace", W, "--years", "11")
    d9 = jl(W / "decks/telegram-people.json")
    check(d9["hidden"]["count"] == 3 and "tg:113" in {c["id"] for c in d9["cards"]}, "--years 11 brings the 2015 chat back")
    check({b["key"]: b["label"] for b in d9["buckets"]}["old"] == "5-11 years ago", "bucket labels follow --years")
    run(HERE / "build.py", "--workspace", W)
    c112 = next(c for c in deck["cards"] if c["id"] == "tg:112")
    check(any(f["icon"] == "phone" and f["text"].startswith("No number") and "Telegram link" in f["text"] for f in c112["fields"])
          and not any("No phone number visible" in fl["text"] for fl in c112["flags"]),
          "no visible phone -> one clear 'No number' line instead of a warning chip")
    check(any(f["text"].startswith("Telegram account:") for c in deck["cards"] for f in c["fields"]),
          "two accounts -> cards say which account")
    rv = jl(W / "reviews/telegram-links.json")
    keys = [s["key"] for s in rv["sections"]]
    check(keys == ["links", "name_links", "reassigned", "split", "ambiguous"], f"review sections {keys}")
    links = next(s for s in rv["sections"] if s["key"] == "links")
    check(links["collapsed"] and links["bulk_toggle"] and all(i["default"] for i in links["items"]),
          "links: collapsed + bulk toggle, default on")
    check(all(not i["default"] for k in ("name_links", "reassigned", "split", "ambiguous")
              for i in next(s for s in rv["sections"] if s["key"] == k)["items"]), "risky sections default OFF")
    c9 = next(i for i in links["items"] if i["id"] == "c9")
    check(c9["data"]["remove_urls_matching"] == ["t.me/@id100109"], "iOS t.me/@id link is replaced by the username link")
    print(run(HERE / "_validate.py", "--workspace", W).rstrip())
    if "FAIL" in run(HERE / "_validate.py", "--workspace", W):
        FAILS.append("validator")

    # ---- decisions -> ops
    (W / "decisions" / "telegram-people.json").write_text(json.dumps({"kind": "deck", "decisions": {
        "tg:108": "keep", "tg:111": "keep", "tg:112": "keep", "tg:115": "keep", "tg:113": "delete"}}))
    run(HERE / "ops.py", "--workspace", W, "--from", "telegram-people")
    ops = jl(W / "ops/telegram-people.json")["ops"]
    add = [o for o in ops if o["op"] == "add"]
    cre = {o["ref"]: o for o in ops if o["op"] == "create"}
    check(len(add) == 1 and add[0]["id"] == "c8" and add[0]["phones"][0]["value"] == "+7 913 111-00-08"
          and add[0]["urls"][0]["value"] == "https://t.me/stasb", "'Stas B' attached to the existing card, not duplicated")
    check(cre["tg111"]["set"]["first"] == "Lena" and cre["tg111"]["set"]["last"] == "Komarova", "Cyrillic name -> Lena Komarova")
    check(cre["tg115"]["set"]["nick"] == "Батон" and cre["tg115"]["set"]["first"] == "Baton", "one-word Cyrillic name kept as nickname")
    check(cre["tg111"]["urls"] == [{"label": "Telegram", "value": "https://t.me/lenakom"}], "create carries t.me link")
    check(cre["tg112"]["phones"] == [] and cre["tg112"]["urls"][0]["value"] == "https://t.me/jsmith", "no phone -> link only")
    # names review path
    run(HERE / "ops.py", "--workspace", W, "--from", "telegram-people", "--names-review")
    nr = jl(W / "reviews/telegram-new-people.json")
    items = nr["sections"][0]["items"]
    check(len(items) == 3, "names review lists only the 3 new contacts (attach excluded)")
    (W / "decisions" / "telegram-new-people.json").write_text(json.dumps({"kind": "review", "sections": {"names": {
        "tg:111": {"on": True, "values": {"first": "Helen", "last": "Komarova", "org": "", "nick": ""}},
        "tg:112": {"on": False}}}}))
    run(HERE / "ops.py", "--workspace", W, "--from", "telegram-new-people")
    ops2 = jl(W / "ops/telegram-people.json")["ops"]
    cre2 = {o["ref"]: o for o in ops2 if o["op"] == "create"}
    check(cre2["tg111"]["set"]["first"] == "Helen" and "tg112" not in cre2 and "tg115" in cre2, "edited names applied, unticked skipped")
    # links
    run(HERE / "ops.py", "--workspace", W, "--from", "telegram-links")
    lops = jl(W / "ops/telegram-links.json")["ops"]
    check(not any(o["op"] == "create" for o in lops) and not any(o.get("phones") and o["op"] == "remove" for o in lops),
          "defaults: nothing risky (no split, no number removal)")
    adds = {o["id"]: o for o in lops if o["op"] == "add"}
    check("c1" in adds and "c9" in adds and "c3" not in adds, "defaults add phone/link-matched links, not name-only")
    check(any(o["op"] == "remove" and o.get("urls_matching") == "t.me/@id100109" for o in lops), "old t.me/@id link removed")
    rvd = {"kind": "review", "sections": {
        "reassigned": {i["id"]: {"on": True} for i in next(s for s in rv["sections"] if s["key"] == "reassigned")["items"]},
        "split": {"c5": {"on": True}}, "name_links": {"c3": {"on": True}}}}
    (W / "decisions" / "telegram-links.json").write_text(json.dumps(rvd))
    run(HERE / "ops.py", "--workspace", W, "--from", "telegram-links")
    lops = jl(W / "ops/telegram-links.json")["ops"]
    check(any(o["op"] == "remove" and o["id"] == "c4" and o["phones"] == ["+7 913 111-00-04"] for o in lops), "reassigned number removed on toggle")
    check(any(o["op"] == "create" and o["set"]["last"] == "Other" for o in lops)
          and any(o["op"] == "remove" and o["id"] == "c5" and o.get("phones") == ["+44 7700 900105"] for o in lops),
          "split: second account moved to its own card")
    check("c3" in {o["id"] for o in lops if o["op"] == "add"}, "name-only link applied once toggled on")
    for f in ("telegram-people", "telegram-links"):
        r = subprocess.run([sys.executable, HERE / "_validate.py", "--file", W / "ops" / f"{f}.json", "--kind", "ops"],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"ops/{f}.json valid: {r.stdout.strip()[:80]}")
    # photos gallery + ops
    media = W / "media" / "photos"
    media.mkdir(parents=True)
    (media / "101.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    (media / "100109.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    (W / "sources/telegram/photos.json").write_text(json.dumps({"cards": {
        "c1": {"person": "101", "method": "phone"}, "c9": {"person": "100109", "method": "url"}}, "none": []}))
    run(HERE / "build.py", "--workspace", W)
    g = jl(W / "galleries/telegram-photos.json")
    check(len(g["items"]) == 2 and g["items"][0]["src"].startswith("/media/photos/"), "gallery built from photos.json")
    (W / "decisions" / "telegram-photos.json").write_text(json.dumps({"kind": "gallery", "decisions": {"c9": "remove"}}))
    run(HERE / "ops.py", "--workspace", W, "--from", "telegram-photos")
    pops = jl(W / "ops/telegram-photos.json")["ops"]
    check(len(pops) == 1 and pops[0]["id"] == "c1" and pops[0]["only_if_empty"] and pops[0]["file"].endswith("101.jpg"),
          "photo ops skip removed items, point at JPEG, only_if_empty")
    r = subprocess.run([sys.executable, HERE / "_validate.py", "--workspace", W, "--all"], capture_output=True, text=True)
    check(r.returncode == 0, "all files validate")
    return W


def test_export():
    print("== no-API export")
    W = Path(tempfile.mkdtemp(prefix="cc-tg-selftest-exp-"))
    res = {"about": "x",
           "contacts": {"about": "", "list": [
               {"first_name": "Anna", "last_name": "Petrova", "phone_number": "+7 913 111 00 01", "date": "2024-01-02T03:04:05"},
               {"first_name": "Лена", "last_name": "Комарова", "phone_number": "+7 913 111 00 11", "date": "2023-01-02T03:04:05"},
               {"first_name": "", "last_name": "", "phone_number": "+7 913 111 00 99", "date": "2023-01-02T03:04:05"}]},
           "frequent_contacts": {"about": "", "list": [
               {"id": 555, "category": "people", "type": "user", "name": "Лена Комарова", "rating": 0.9},
               {"id": 556, "category": "people", "type": "user", "name": "Not In List", "rating": 0.1},
               {"id": 557, "category": "calls", "type": "user", "name": "Anna Petrova", "rating": 0.1}]}}
    p = W / "result.json"
    p.write_text(json.dumps(res, ensure_ascii=False))
    run(HERE / "import_export.py", "--workspace", W, "--file", p)
    pe = jl(W / "sources/telegram/people.json")
    ppl = pe["people"]
    check(pe["meta"]["source"] == "export" and len(ppl) == 4, f"export -> 4 people keyed by phone/id ({len(ppl)})")
    lena = next(v for v in ppl.values() if v["phone"] == "79131110011")
    check(lena["frequent"] and lena["id"] == 555 and lena["saved_on"] == "2023-01-02", "frequent contact linked to saved contact by name")
    # build with an address book that already has Anna
    (W / "snapshot").mkdir()
    (W / "snapshot" / "contacts-1.json").write_text(json.dumps([card("c1", "Anna Petrova", ["+7 913 111-00-01"])]))
    run(HERE / "match.py", "--workspace", W)
    run(HERE / "build.py", "--workspace", W)
    deck = jl(W / "decks/telegram-people.json")
    check({c["bucket"] for c in deck["cards"]} <= {"often", "saved"} and len(deck["cards"]) == 3, "export deck: 'often' + 'saved' buckets, no last-chat buckets")
    check(not any(f["text"].startswith("Telegram account:") for c in deck["cards"] for f in c["fields"]),
          "export deck (no API accounts): no 'Telegram account' noise")
    check("hidden" not in deck["subtitle"] and deck["hidden"]["count"] == 0, "export people have no chat dates, so none are hidden")
    pj = jl(W / "sources/telegram/people.json")["people"]
    check(not any(v["usernames"] for v in pj.values()), "export has no usernames (as documented)")
    r = subprocess.run([sys.executable, HERE / "_validate.py", "--workspace", W], capture_output=True, text=True)
    check(r.returncode == 0, "export-path files validate")


def test_login():
    print("== login flow (fake client)")
    try:
        from telethon import errors
        from telethon.tl.types.auth import SentCode, SentCodeTypeApp, SentCodeTypeSms
    except ImportError:
        print("  skip (telethon not installed in this python)")
        return
    import login as L
    import _common as C

    class Me:
        id, first_name, last_name, username, phone = 42, "Test", "User", "tester", "10000000000"

    class FakeQR:
        url = "tg://login?token=abc"
        n = 0

        async def wait(self, t):
            FakeQR.n += 1
            if FakeQR.n == 1:
                raise asyncio.TimeoutError
            return Me()

        async def recreate(self):
            pass

    class Fake:
        def __init__(self, scenario):
            self.sc, self.sent, self.auth, self.pwd = scenario, 0, False, False

        async def connect(self): pass
        async def disconnect(self): pass
        async def is_user_authorized(self): return self.auth

        async def send_code_request(self, phone):
            self.sent += 1
            return SentCode(type=SentCodeTypeApp(length=5) if self.sent == 1 else SentCodeTypeSms(length=5),
                            phone_code_hash="h", next_type=None if self.sent > 1 else SentCodeTypeSms(length=5))

        async def sign_in(self, phone=None, code=None, password=None, phone_code_hash=None):
            if password is not None:
                if password != "pw":
                    raise errors.PasswordHashInvalidError(request=None)
                self.auth = True
                return Me()
            if code != "12345":
                raise errors.PhoneCodeInvalidError(request=None)
            if self.sc == "2fa" and not self.pwd:
                self.pwd = True
                raise errors.SessionPasswordNeededError(request=None)
            self.auth = True
            return Me()

        async def __call__(self, req): raise RuntimeError("no hint in test")
        async def get_me(self): return Me()
        async def qr_login(self): return FakeQR()

    def drive(scenario, answers, secrets, use_qr=False):
        W = Path(tempfile.mkdtemp(prefix="cc-tg-selftest-login-"))
        say = []
        ans, sec = iter(answers), iter(secrets)
        lg = L.Login(W, "t", Fake(scenario), ask=lambda p: next(ans), secret=lambda p: next(sec),
                     say=lambda *a, **k: say.append(" ".join(map(str, a))), qr_wait=0.01)
        ok = asyncio.run(lg.run(use_qr=use_qr))
        return ok, "\n".join(say), W

    ok, text, W = drive("plain", ["+1 (000) 000-0000", "00000", "sms", "12345"], [])
    check(ok and "Telegram app" in text and "SMS" in text and "Logged in as Test User (@tester" in text,
          "code login: says where the code went, accepts resend + retry, prints 'Logged in as'")
    check((W / "telegram" / "t.json").exists() and "12345" not in (W / "telegram" / "login-t.log").read_text(),
          "meta written, login log contains no code")
    ok, text, _ = drive("2fa", ["+10000000000", "12345"], ["bad", "pw"])
    check(ok and "Wrong password" in text, "2FA: wrong password retried, then accepted")
    FakeQR.n = 0
    ok, text, _ = drive("plain", [], [], use_qr=True)
    check(ok and "Link Desktop Device" in text, "QR login: refreshes on timeout and completes")
    check(len(L.Login.render_qr("tg://login?token=abc", color=False).splitlines()) > 5, "QR renders as terminal blocks")
    # QR default + fallback: a QR that times out falls back to code login unless --qr was explicit
    class DeadQR(FakeQR):
        async def wait(self, t): raise asyncio.TimeoutError

    class FakeDead(Fake):
        async def qr_login(self): return DeadQR()

    def drive2(client, answers, secrets, **kw):
        W = Path(tempfile.mkdtemp(prefix="cc-tg-selftest-login-"))
        say, ans, sec = [], iter(answers), iter(secrets)
        lg = L.Login(W, "t", client, ask=lambda p: next(ans), secret=lambda p: next(sec),
                     say=lambda *a, **k: say.append(" ".join(map(str, a))), qr_wait=0.01, qr_total=0.05)
        return asyncio.run(lg.run(**kw)), "\n".join(say)

    ok, text = drive2(FakeDead("plain"), ["+10000000000", "12345"], [], use_qr=True, qr_fallback=True)
    check(ok and "use a login code instead" in text and "Logged in as" in text, "default QR that times out falls back to code login")
    ok, text = drive2(FakeDead("plain"), [], [], use_qr=True, qr_fallback=False)
    check(not ok and "QR timed out" in text, "explicit --qr does not silently switch to code login")

    # Telegram rejects the typed api_id/api_hash: the saved config is forgotten so the next run asks again
    class FakeBadApi(Fake):
        async def send_code_request(self, phone): raise errors.ApiIdInvalidError(request=None)

    Wb = Path(tempfile.mkdtemp(prefix="cc-tg-selftest-badapi-"))
    C.write_config(Wb, "t", 1, "0123456789abcdef0123456789abcdef")
    say, ans = [], iter(["+10000000000"])
    lg = L.Login(Wb, "t", FakeBadApi("plain"), ask=lambda p: next(ans), secret=lambda p: "", say=lambda *a, **k: say.append(" ".join(map(str, a))))
    ok = asyncio.run(lg.run())
    check(not ok and not C.config_path(Wb, "t").exists() and "typo" in "\n".join(say), "rejected api_id/api_hash: saved config forgotten, user told to re-enter")

    # several accounts, shared api app, QR from the second account
    ap = L.build_parser()
    a = ap.parse_args(["--workspace", "/x", "--accounts", "main, work,main"])
    check(L.account_list(a) == ["main", "work"], "--accounts main,work parses (trimmed, de-duplicated)")
    a = ap.parse_args(["--workspace", "/x"])
    check(L.account_list(a) == ["main"], "no account flag -> main")
    W = Path(tempfile.mkdtemp(prefix="cc-tg-selftest-multi-"))
    C.tg_dir(W, create=True)
    check(L.use_qr_for(W, "main") == (False, True), "first account: code login by default")
    C.write_config(W, "main", 777, "0123456789abcdef0123456789abcdef")
    check(L.use_qr_for(W, "work") == (False, True), "a configured but not yet logged-in account does not make the next one QR")
    (W / "telegram" / "main.json").write_text("{}")
    check(L.use_qr_for(W, "work") == (True, True), "second account: QR by default once another account is logged in")
    check(L.use_qr_for(W, "work", force_code=True) == (False, False) and L.use_qr_for(W, "main", force_qr=True) == (True, False),
          "--code / --qr override the default")
    def no_ask(p):
        raise AssertionError("must not prompt: credentials come from the first account")
    said = []
    cfg2 = L.resolve_credentials(W, "work", None, ask=no_ask, secret=no_ask, say=said.append)
    check(cfg2 == (777, "0123456789abcdef0123456789abcdef") and C.read_config(W, "work") == cfg2
          and oct(C.config_path(W, "work").stat().st_mode & 0o777) == "0o600" and "main" in said[0],
          "second account reuses api_id/api_hash from the first (no prompt), saved chmod 600")
    check(L.resolve_credentials(W, "main", None, ask=no_ask, secret=no_ask) == cfg2, "an account with its own config just uses it")
    # the whole multi-account run (login_one stubbed): app asked once, code first, QR second, summary + exit code
    Wm = Path(tempfile.mkdtemp(prefix="cc-tg-selftest-run-"))
    calls, asked = [], []

    def stub_prompt(W_, account, api_id_arg, **kw):
        asked.append(account)
        C.write_config(W_, account, 4242, "fedcba9876543210fedcba9876543210")
        return 4242, "fedcba9876543210fedcba9876543210"

    def stub_login_one(W_, account, cfg, phone, use_qr, qr_fallback):
        calls.append((account, use_qr, qr_fallback, phone, cfg[0]))
        (C.tg_dir(W_) / f"{account}.json").write_text("{}")
        return account != "bad"

    saved = (L.prompt_credentials, L.login_one, C.need_telethon, sys.argv)
    L.prompt_credentials, L.login_one, C.need_telethon = stub_prompt, stub_login_one, lambda *a, **k: None
    try:
        sys.argv = ["login.py", "--workspace", str(Wm), "--accounts", "main,work,bad", "--phone", "+10000000000"]
        try:
            L.main()
            rc = 0
        except SystemExit as e:
            rc = e.code
    finally:
        L.prompt_credentials, L.login_one, C.need_telethon, sys.argv = saved
    check(asked == ["main"] and calls == [("main", False, True, "+10000000000", 4242), ("work", True, True, None, 4242),
                                          ("bad", True, True, None, 4242)] and rc == 1,
          "login.py --accounts main,work,bad: api app asked once, code for the first, QR (with fallback) after, exit 1 when one fails")
    for argv in (["--qr", "--code"], ["--account", "a", "--accounts", "b"], ["--accounts", "bad name"]):
        try:
            sys.argv = ["login.py", "--workspace", str(Wm), *argv]
            L.main()
            check(False, f"login.py {' '.join(argv)} should be refused")
        except SystemExit as e:
            check(e.code not in (0, None), f"login.py {' '.join(argv)} is refused")
        finally:
            sys.argv = saved[3]
    # make_login_command.py: the double-clickable file
    import make_login_command as M
    Wc = Path(tempfile.mkdtemp(prefix="cc-tg-selftest-cmd-")) / "My Contacts Cleanup"
    Wc.mkdir()
    fake_py = Wc / "fake python"
    fake_py.write_text('#!/bin/bash\necho "ARGS: $@"\necho "CWD: $(pwd)"\n')
    fake_py.chmod(0o755)
    out = M.write_command(Wc, ["main", "work"], python=str(fake_py))
    syn = subprocess.run(["bash", "-n", str(out)], capture_output=True, text=True)
    check(out.name == "Telegram login.command" and os.access(out, os.X_OK) and syn.returncode == 0,
          "Telegram login.command is written, executable, valid bash (workspace path with spaces)")
    r = subprocess.run([str(out)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    cwd = next((ln[5:].strip() for ln in r.stdout.splitlines() if ln.startswith("CWD: ")), "")
    check(r.returncode == 0 and "--accounts main,work" in r.stdout and f"--workspace {Wc.resolve()}" in r.stdout
          and "login.py" in r.stdout and Path(cwd).resolve() == Wc.resolve(),
          "running the .command cd's into the workspace and calls login.py with the workspace and accounts")
    W = Path(tempfile.mkdtemp(prefix="cc-tg-selftest-cfg-"))
    answers = iter(["abc", "12345"])
    secrets = iter(["short", "0123456789abcdef0123456789abcdef"])
    cfg = L.prompt_credentials(W, "acc", None, ask=lambda p: next(answers), secret=lambda p: next(secrets))
    cp = C.config_path(W, "acc")
    check(cfg == (12345, "0123456789abcdef0123456789abcdef") and oct(cp.stat().st_mode & 0o777) == "0o600"
          and "secrets" not in str(cp).lower() and oct(C.tg_dir(W).stat().st_mode & 0o777) == "0o700",
          "credentials: validated, config chmod 600 in a 700 'telegram' folder (never 'secrets')")
    check(C.read_config(W, "acc") == cfg, "config round-trips")
    legacy = W / "telegram" / "old.config"
    legacy.write_text("0123456789abcdef0123456789abcdef")
    check(C.read_config(W, "old") is None and C.read_config(W, "old", api_id=7) == (7, "0123456789abcdef0123456789abcdef"),
          "legacy bare-hash config needs --api-id")


if __name__ == "__main__":
    try:
        import phonenumbers  # noqa: F401  (number formatting is part of what's tested)
    except ImportError:
        sys.exit("phonenumbers is missing in this python; run with the workspace venv: <W>/.venv/bin/python _selftest.py")
    test_pipeline()
    test_export()
    test_login()
    print("\n" + ("ALL PASSED" if not FAILS else f"{len(FAILS)} FAILED:\n  - " + "\n  - ".join(FAILS)))
    sys.exit(1 if FAILS else 0)
