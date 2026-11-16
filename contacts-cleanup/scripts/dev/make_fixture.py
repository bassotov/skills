#!/usr/bin/env python3
"""Build a synthetic demo workspace (no real data) so the cockpit UI can be developed and tested.

    python3 make_fixture.py --workspace /tmp/cc-demo [--cards 60] [--scenario triage]
    bash ../cockpit/cockpit.sh start /tmp/cc-demo

Scenarios (journey state only; decks/reviews/galleries are always written):
    triage    the user is asked to swipe the deck (default)
    busy      Claude is applying changes — live progress bar
    review    triage done, the "polish" review and "photos" gallery wait for the user
    finished  every phase done, final counts
--cards N  deck size (try 1500 for a performance check).
"""
import argparse, json, os, random, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(); ap.add_argument("--workspace", required=True)
ap.add_argument("--cards", type=int, default=60)
ap.add_argument("--scenario", default="triage", choices=["triage", "busy", "review", "finished"])
a = ap.parse_args()
W = Path(os.path.expanduser(a.workspace)); W.mkdir(parents=True, exist_ok=True)
random.seed(7)

FIRST = ["Anna", "Ben", "Chloe", "Dmitry", "Elena", "Farid", "Grace", "Hiro", "Ivan", "Julia", "Kofi", "Lena", "Marco", "Nadia", "Omar", "Priya", "Quinn", "Rosa", "Sergey", "Tara"]
LAST = ["Petrova", "Okafor", "Martin", "Kuznetsov", "Garcia", "Haddad", "Lee", "Tanaka", "Sidorov", "Novak", "Mensah", "Komarova", "Rossi", "Ali", "Khan", "Sharma", "Doyle", "Silva", "Volkov", "Singh"]
CYR = [("Аня", "Климова"), ("Вова", "Иванов"), ("Домофон", "Садик"), ("Электрик", "Гараж"), ("Мама", "")]
ORGS = ["", "", "", "Acme Corp", "BCG", "Stripe", "Dentist", "Landlord", "Plumber", "Uni"]


def phone():
    cc = random.choice(["+44 7", "+7 9", "+1 4", "+971 5", "+49 1"])
    return cc + "".join(str(random.randint(0, 9)) for _ in range(3)) + " " + "".join(str(random.randint(0, 9)) for _ in range(6))


# avatars: simple generated SVGs (no network)
(W / "media" / "photos").mkdir(parents=True, exist_ok=True)
def avatar(i):
    hue = (i * 47) % 360
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="240" height="240"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="hsl({hue},45%,70%)"/><stop offset="1" stop-color="hsl({(hue+40)%360},45%,45%)"/></linearGradient></defs><rect width="240" height="240" fill="url(#g)"/><circle cx="120" cy="96" r="44" fill="rgba(255,255,255,.55)"/><rect x="50" y="150" width="140" height="90" rx="70" fill="rgba(255,255,255,.55)"/></svg>'
    p = W / "media" / "photos" / f"p{i}.svg"; p.write_text(svg); return f"/media/photos/p{i}.svg"


cards = []
buckets = [
    {"key": "dupes", "label": "Duplicates", "hint": "The same number is on another card. Delete the extra copy.", "bulk": ["delete"]},
    {"key": "work", "label": "Work import", "hint": "Read-only cards copied from a company directory. Usually safe to clear at once.", "bulk": ["delete", "keep"]},
    {"key": "empty", "label": "No phone or email", "hint": "Name only — nothing to reach them on.", "bulk": ["delete"]},
    {"key": "rest", "label": "Everyone else", "hint": "Do you know them, and would you ever contact them?", "bulk": []},
]
N = max(a.cards, 10)
cut = lambda frac: max(1, int(N * frac))
for i in range(N):
    if i < 5:
        f, l = CYR[i]
    else:
        f, l = random.choice(FIRST), random.choice(LAST)
    b = "dupes" if i < cut(.13) else "work" if i < cut(.33) else "empty" if i < cut(.43) else "rest"
    fields = []
    if b != "empty":
        fields.append({"icon": "phone", "text": phone(), "sub": "mobile"})
    if random.random() < 0.3:
        fields.append({"icon": "email", "text": f"{f.lower()}.{l.lower() or 'x'}@example.com"})
    if random.random() < 0.4:
        fields.append({"icon": "telegram", "text": f"@{f.lower()}{random.randint(1,99)}", "href": "https://t.me/example"})
    if random.random() < 0.25:
        fields.append({"icon": "note", "text": random.choice(["Met at the Lisbon conference", "Flat viewing, March", "Tennis coach", "Friend of Sasha"])})
    if random.random() < 0.3:
        fields.append({"icon": "clock", "text": "Last talked: " + random.choice(["2 weeks ago on Telegram", "3 months ago on WhatsApp", "5 years ago on Telegram (matched by name)", "yesterday on iMessage"])})
    card = {"id": f"C{i}:ABPerson", "bucket": b, "title": f"{f} {l}".strip(), "subtitle": random.choice(ORGS),
            "avatar": avatar(i % 120) if random.random() < 0.35 else None, "initials": (f[:1] + (l[:1] or "")).upper(), "fields": fields, "flags": []}
    if b == "dupes":
        card["flags"].append({"tone": "warn", "text": f"Same number as {f} {random.choice(LAST)}"}); card["suggest"] = "delete"; card["reason"] = "Duplicate"
    if b == "work":
        card["suggest"] = "delete"; card["reason"] = "Corporate directory import"
    cards.append(card)

deck = {"name": "icloud-triage", "title": "Keep or delete?", "subtitle": "Go pile by pile. Undecided cards stay as they are.",
        "actions": [{"key": "keep", "label": "Keep", "hotkey": "k", "tone": "positive", "swipe": "right"},
                    {"key": "delete", "label": "Delete", "hotkey": "d", "tone": "negative", "swipe": "left"},
                    {"key": "unsure", "label": "Not sure", "hotkey": "u", "tone": "neutral", "swipe": "up"}],
        "buckets": buckets, "cards": cards,
        "submit_note": "Nothing is deleted yet. Next you get one list of every change to approve, and a backup already exists.",
        "sent_note": "Nothing has been deleted - you approve the final list in the next step."}
(W / "decks").mkdir(exist_ok=True); (W / "decks" / "icloud-triage.json").write_text(json.dumps(deck, ensure_ascii=False, indent=1))

review = {"name": "polish", "title": "Review the changes", "subtitle": "Untick anything you disagree with. Nothing changes until you press Apply.",
  "submit_label": "Apply these changes",
  "sections": [
    {"key": "merges", "type": "merge", "title": "Merge duplicates", "hint": "Phones, emails and notes are combined into the highlighted card.",
     "items": [{"id": "m1", "default": True, "why": "Ben = Benjamin, both Singapore numbers", "survivor": "A1",
                "cards": [{"id": "A1", "title": "Ben Okafor", "lines": ["+65 9000 0002", "@benokafor"]}, {"id": "A2", "title": "Benjamin Okafor", "lines": ["+65 6000 0003"]}]},
               {"id": "m2", "default": False, "why": "Same name, different numbers — maybe two people?", "survivor": "B1",
                "cards": [{"id": "B1", "title": "Галя Соколова", "lines": ["+7 900 000-00-08"]}, {"id": "B2", "title": "Соколова Галина", "lines": ["+7 300 000-00-09"]}]}]},
    {"key": "renames", "type": "edit", "title": "Rename to English", "hint": "Edit inline. The company field shows under the name on your phone.",
     "columns": [{"key": "first", "label": "First"}, {"key": "last", "label": "Last"}, {"key": "org", "label": "Company / note"}],
     "items": [{"id": "R1", "default": True, "label": "Аня Климова", "values": {"first": "Anya", "last": "Klimova", "org": ""}},
               {"id": "R2", "default": True, "label": "Нина Петровна Бабушка Сони", "why": "Relationship moved out of the name", "values": {"first": "Nina Petrovna", "last": "", "org": "Sonya's grandmother"}},
               {"id": "R3", "default": True, "label": "Holt Mаrianne", "why": "First/last swapped; hidden Cyrillic 'а'", "values": {"first": "Marianne", "last": "Holt", "org": ""}}]},
    {"key": "phones", "type": "toggle", "title": "Fix number formats", "hint": "International format works from any country and lets Telegram/WhatsApp match people.", "collapsed": True, "bulk_toggle": True,
     "items": [{"id": f"P{i}|0", "default": True, "label": random.choice(FIRST), "before": b, "after": c} for i, (b, c) in enumerate([("89000000005", "+7 900 000-00-04"), ("00 353 (80) 000 0010", "+353 80 000 0010"), ("07000000013", "+44 7000 000012")])]},
    {"key": "details", "type": "form", "title": "Fill in the gaps", "hint": "Add a surname or a note so future-you knows who this is. Leave blank to skip.",
     "columns": [{"key": "first", "label": "First"}, {"key": "last", "label": "Last"}, {"key": "note", "label": "Who is this?"}],
     "items": [{"id": "D1", "label": "AT", "sub": "+7 900 000-00-06", "values": {}, "allow_delete": True},
               {"id": "D2", "label": "Tolik", "sub": "+7 900 000-00-14", "values": {}, "allow_delete": True}]},
  ]}
(W / "reviews").mkdir(exist_ok=True); (W / "reviews" / "polish.json").write_text(json.dumps(review, ensure_ascii=False, indent=1))

gallery = {"name": "photos", "title": "24 photos from Telegram", "subtitle": "Tap any that look wrong — a logo, a meme, the wrong person.",
           "toggle_action": {"key": "remove", "label": "Remove"},
           "items": [{"id": f"G{i}", "title": f"{random.choice(FIRST)} {random.choice(LAST)}", "src": avatar(100 + i), "sub": f"@user{i}"} for i in range(24)]}
(W / "galleries").mkdir(exist_ok=True); (W / "galleries" / "photos.json").write_text(json.dumps(gallery, ensure_ascii=False, indent=1))

st = [sys.executable, str(HERE.parent / "state.py"), "--workspace", str(W)]
run = lambda *args: subprocess.run(st + list(args), check=True)
for d in ("decisions", "events"):
    for f in (W / d).glob("*.json"):
        f.unlink()
run("init", "--force")
run("phase", "backup", "done", f"{N} contacts saved to backup/contacts-demo.vcf")
run("phase", "sources", "done", "iCloud · Telegram (2 accounts)")
run("count", "start", str(N))
run("metric", "backup", "Backed up", str(N))
run("log", f"Backup saved: {N} contacts")
run("log", f"Found {cut(.13)} duplicates, {cut(.33) - cut(.13)} work imports, {cut(.43) - cut(.33)} without phone or email")
deleted = int(N * .52)
if a.scenario == "triage":
    run("task", "triage", "deck", "icloud-triage", str(max(2, N // 10)))
    run("count", "now", str(N))
    run("now", "Swipe through your contacts", f"Start with “Work import” — {cut(.33) - cut(.13)} cards you can probably clear at once.", "--open", "#/deck/icloud-triage", "--eta", str(max(2, N // 10)))
elif a.scenario == "busy":
    run("task", "triage", "deck", "icloud-triage"); run("task", "polish", "review", "polish"); run("task", "enrich", "gallery", "photos")
    run("phase", "triage", "done", f"{N} cards sorted · {deleted} to delete")
    run("phase", "polish", "done", "3 merges · 3 renames · 3 number fixes")
    run("phase", "enrich", "skipped", "No Telegram account connected")
    run("phase", "apply", "active", "Writing changes to Contacts")
    run("count", "now", str(N))
    run("metric", "deleted", "To delete", str(deleted))
    run("metric", "merged", "Merged", "3")
    run("log", f"You submitted the triage: {deleted} to delete")
    run("log", "Built the change list (dry run looks good)")
    run("now", "Applying your changes", "Deleting the contacts you swiped away. Takes a minute or two.", "--who", "agent")
    run("busy", f"Applying {deleted} deletions", str(deleted // 3), str(deleted))
elif a.scenario == "review":
    run("task", "triage", "deck", "icloud-triage")
    run("phase", "triage", "done", f"{N} cards sorted · {deleted} to delete")
    run("task", "polish", "review", "polish", "4")
    run("count", "now", str(N - deleted))
    run("metric", "deleted", "Deleted", str(deleted))
    run("log", f"Deleted {deleted} contacts")
    run("now", "Check the fixes", "3 merges, 3 renames and 3 number formats. Untick anything that looks wrong.", "--open", "#/review/polish", "--eta", "4")
elif a.scenario == "finished":
    run("task", "triage", "deck", "icloud-triage"); run("task", "polish", "review", "polish"); run("task", "enrich", "gallery", "photos")
    for k, summ in [("triage", f"{N} cards sorted · {deleted} deleted"), ("polish", "3 merges · 3 renames · 3 number fixes"),
                    ("enrich", "24 photos · 11 @usernames"), ("apply", "All changes written"), ("sync", "Telegram re-synced"), ("wrapup", "Temporary files removed")]:
        run("phase", k, "done", summ)
    run("count", "now", str(N - deleted - 3))
    run("metric", "deleted", "Deleted", str(deleted))
    run("metric", "merged", "Merged", "3")
    run("metric", "photos", "Photos added", "24")
    run("metric", "usernames", "@usernames", "11")
    run("log", "Telegram re-synced with the clean list")
    run("log", "Cleaned up temporary files and the Telegram login")
    run("now", "Your contacts are clean", f"From {N} down to {N - deleted - 3}. The backup stays in the workspace if you ever need it.", "--who", "agent")
print("demo workspace ready:", W, f"({a.scenario}, {N} cards)")
