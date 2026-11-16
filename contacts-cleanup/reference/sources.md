# Sources: where contact data and "who do I actually talk to" signals come from

A decision guide for the orchestrating agent. Two kinds of source:

- **Address-book sources** (the cards to clean): iCloud, Google, Exchange/Outlook. They arrive through Contacts.app (or a vCard/CSV the user exports). The Contacts engine reads them; this file only says how to get them there.
- **People sources** (signals about who the user really talks to, plus enrichment): Telegram, WhatsApp, iMessage/SMS, call history, LinkedIn. Each reader writes `W/sources/<source>/people.json` in one shared shape; `combine.py` merges them into per-card signals.

Confidence tags: **[verified]** I ran it on this Mac (macOS 27, shell without Full Disk Access) or on a synthetic fixture; **[researched]** from primary or reputable secondary sources, not run against a live install; **[assumed]** general knowledge, not checked.

## 0. How to run this phase

1. Ask the user which apps they chat in and which phone they have. Offer only what fits; every source except the address book is optional.
2. Default order (cheapest first): iCloud/Google/Exchange cards in Contacts.app, Telegram, **LinkedIn** (zero permissions, 10 minutes of waiting you can overlap with other work), **WhatsApp** (iPhone backup or Mac app), **iMessage/SMS** (Full Disk Access, opt-in), call history (same).
3. Start long waits early: LinkedIn archive email, an iPhone backup. Fill the time with the keep/delete triage.
4. After the readers ran: `combine.py`, then use `signals.json` in the triage deck (section 4).
5. Never read message text. Never operate on the live databases: every reader copies first. Offer Full Disk Access as a temporary opt-in and tell the user to switch it off afterwards.
6. If a reader exits non-zero, relay its message; each one says exactly what to click. Exit codes are uniform: `2` not found / bad args, `3` encrypted source, `4` macOS privacy denied, `5` schema not understood.

### Decision table

| Source | Value for cleanup | User effort | Needs | Reader | Status |
|---|---|---|---|---|---|
| iCloud Contacts via Contacts.app | the cards themselves | none | Contacts permission (sibling engine) | `scripts/contacts/*` | default |
| Google Contacts | the cards (Google users), job titles, "Other contacts" | 2 min | account added in Contacts.app, or a vCard/CSV export | Contacts.app or manual import | researched |
| Exchange / Outlook directory | explains the "work import" pile | 0 | Contacts.app only | `scripts/contacts/*` | assumed |
| Telegram | who you chat with + usernames + photos | login | Telethon login | `scripts/telegram/*` (sibling) | sibling |
| WhatsApp | chat partners missing from the book, last chat, photos | 10 to 30 min | iPhone backup (unencrypted) or Mac app; Full Disk Access or Finder copy | `scripts/whatsapp/read.py` | **beta**, synthetic-tested |
| iMessage / SMS | strongest "who do I really text" signal, last text date | 2 min | Full Disk Access (opt-in) | `scripts/sources/imessage.py` | synthetic-tested |
| Call history | who you call | 2 min | iPhone calls on Mac + Full Disk Access | `scripts/sources/calls.py` | **beta**, synthetic-tested |
| LinkedIn | company + job title (+ sometimes email) for matching cards | 10 min wait | none | `scripts/sources/linkedin.py` | synthetic-tested |
| Signal | strong signal, but unreachable | n/a | n/a | none | out of scope |
| Instagram / Facebook | almost nothing | n/a | n/a | none | skip |

## 1. The shared "people" shape

File: `W/sources/<source>/people.json`

```json
{
  "source": "whatsapp",
  "generated": "2026-11-15T21:07:00",
  "meta": {"free-form diagnostics: counts, coverage_first_message, coverage_last_message, warnings, status"},
  "people": [
    {
      "key": "+447700900123",
      "names": ["Marco R", "Marco Rossi"],
      "phones": ["+447700900123"],
      "emails": [],
      "last_contact": "2026-10-20",
      "count": 33,
      "source": "whatsapp",
      "extra": {"company": null, "position": null, "username": null, "photo": null, "...source specific...": null}
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `key` | Stable id inside the source: phone as E.164 (`+447…`), else `tel:<digits>` (national format with no country), email, `@username`, or `lid:<id>` / `linkedin:<slug>`. |
| `names[]` | Every name seen, best first (name saved in the phone book, then names the person chose for themselves). May be empty (iMessage, calls). |
| `phones[]` / `emails[]` | Normalised (E.164 / lower-case). Matching uses the **last 10 digits** of a phone and the lower-cased email. |
| `last_contact` | ISO date (local day) of the latest message/call, `null` for enrichment-only sources (LinkedIn). |
| `count` | Messages or calls, if known. |
| `source` | Source folder name (`whatsapp`, `imessage`, `calls`, `linkedin`, `telegram`). |
| `extra` | Always present: `company`, `position`, `username`, `photo` (absolute path under `W/media/`). Source-specific extras are allowed; the ones `combine.py` understands: `sent`, `received`, `first_contact`, `one_way` (true = you never replied / never answered), `url`. |

A reader that is only an enrichment source leaves `last_contact` null. `combine.py` reads through a lenient loader (`_common.load_people_file`) that also accepts a bare list and **the Telegram module's own shape** (`people` as a dict keyed by id, `phone` as bare digits, `usernames[]`, `last_chat`, `is_contact`, `unread`/`last_out`), so `W/sources/telegram/people.json` works as is; `unread` with no reply from you and not a saved contact is read as one-way.

Photos: absolute path of a JPEG copied to `W/media/<source>/…`. The deck/gallery use `/media/<source>/…` as the URL, and the `photo` op takes the absolute path.

## 2. combine.py and signals.json

```
python3 scripts/sources/combine.py --workspace W --snapshot W/snapshot/contacts-<ts>.json [--recent-days 180] [--sources whatsapp,imessage]
```

Matching, per source person: (1) any phone, last 10 digits against every phone on every card; (2) any email; (3) only if neither hit, a name match (>=2 words on both sides): `scripts/contacts/names.py` (`same_person()` score >= 0.8, handles Cyrillic, homoglyphs, nicknames) when importable, otherwise a built-in matcher with transliteration and nickname folding; `signals.json` records which one ran. A name matching two or more cards is dropped as ambiguous and counted. Several cards sharing a number all receive the evidence (so duplicates stay visible).

Output `W/sources/signals.json`:

```json
{
  "generated": "…", "today": "2026-11-15", "snapshot": "contacts-….json", "name_matcher": "builtin-fallback", "recent_days": 180,
  "coverage": {"whatsapp": {"people": 312, "role": "activity", "first": "2023-01-02", "last": "2026-11-14"},
               "linkedin": {"people": 1450, "role": "enrichment", "first": null, "last": null}},
  "sources":  {"whatsapp": {"people": 312, "matched_cards": 140, "by_phone": 130, "by_email": 0, "by_name": 10,
                            "ambiguous": 2, "unmatched_with_activity": 90}},
  "summary":  {"cards": 422, "recent": 120, "stale": 80, "weak": 20, "none": 202, "suggest_delete": 202},
  "cards": {
    "<card id>": {
      "name": "Anna Petrova",
      "signal": "recent",
      "last_contact_any": "2026-10-02",
      "last_contact_two_way": "2026-10-02",
      "last_source": "whatsapp",
      "days_since": 44,
      "human": "6 weeks ago on WhatsApp",
      "deck_field": {"icon": "clock", "text": "Last talked: 6 weeks ago on WhatsApp"},
      "evidence": [{"source": "whatsapp", "last_contact": "2026-10-02", "count": 212, "how": "phone",
                    "two_way": true, "keys": ["+44…"], "first_contact": "2023-01-02"}],
      "enrich": {"company": "BCG", "position": "Consultant", "url": "https://www.linkedin.com/in/…", "from": "linkedin",
                 "how": "email", "fill": {"org": "BCG", "job": "Consultant"}},
      "suggest": null, "reason": null
    }
  },
  "unmatched": {"whatsapp": [{"key": "+44…", "names": ["Marco R"], "last_contact": "2026-10-20", "count": 33}]}
}
```

- `signal`: `recent` = a two-way contact within `--recent-days`; `stale` = two-way but older; `weak` = only one-way contact (they texted, you never replied) or only enrichment evidence (a LinkedIn connection); `none` = no evidence anywhere.
- `last_contact_any` includes one-way inbound (spam, OTP, marketing show up here). `last_contact_two_way` is the honest "we talked" date. `human`, `days_since`, `last_source`, `deck_field` describe the two-way date when there is one; otherwise the one-way date, with `", one-way (you never replied)"` appended and `deck_field` starting "Last contact:".
- `how: "name"` evidence is lower confidence (the number differs from the card): `human` says "(matched by name)". It still blocks a delete suggestion (when unsure, keep).
- `enrich.fill` lists only the fields the card has empty (`org`, `job`): good defaults for an "enrich" review section; show `how` so the user can untick name-only matches.
- `suggest: "delete"` appears only when at least one **activity** source was loaded and the card has no evidence at all. It is a soft hint: dentists, landlords and plumbers have no chat history and are legitimately kept. Tell the user which sources the hint is based on (the `reason` does) and how far back they reach (`coverage`; iMessage may keep only 30 days or 1 year, the Mac WhatsApp app only what synced to it).
- `unmatched` = people with activity who match no card: feed for "people missing from your address book" decks (WhatsApp has its own deck builder; use this for iMessage/calls).

How the triage deck builder uses it: add `deck_field` to `card.fields`, use `suggest`/`reason` as `card.suggest`/`card.reason` when the card has none of its own, and put cards with `signal == "none"` into a "No contact anywhere" pile.

## 3. Sources in detail

### 3.1 iCloud Contacts via Contacts.app (the default)
- **Value:** it is the book being cleaned. Syncs to iPhone/iPad, so one clean-up fixes everything.
- **How the user gets it:** nothing to do if Contacts.app is signed in to iCloud (Settings > Apple Account > iCloud > Contacts on). Back up first (Contacts > File > Export > Export vCard, or the Contacts engine's `backup.sh`). Fallback when Contacts.app cannot be scripted: icloud.com/contacts > select all > Export vCard.
- **How the agent reads it:** the Contacts engine (`scripts/contacts/*`), through Contacts.app; the snapshot JSON is what every source script matches against.
- **Privacy:** local only. Needs the Contacts permission for the app running the scripts (system prompt on first use).
- **Status:** [assumed] the sibling module owns it.

### 3.2 Google Contacts (and Android users)
Three ways, easiest first:
1. **Connected account in Contacts.app** (Mac with an Android phone, or iPhone with Gmail contacts). System Settings > Internet Accounts > Add Account > Google > switch on **Contacts** (or Contacts > Add Account). Google cards then appear in Contacts.app under a "Google" group and the Contacts engine sees them. Caveats: some users report slow or missing sync; macOS pushes changes to the account that owns a card but does not keep two accounts in sync. [researched: Apple's Contacts guide + MacRumors/third-party threads; not tested here]
2. **vCard export:** contacts.google.com > Export (sidebar) > choose Contacts or a label > **vCard (for iOS Contacts)** > Export. Double-click the `.vcf` to import into Contacts.app (choose an account for the imported cards). vCard drops photos and labels; Google CSV keeps labels. [researched: third-party guides]
3. **Google Takeout:** takeout.google.com > Deselect all > Contacts > create export. Good for a full backup; folder structure not verified. [researched]
- **Value:** the cards, job titles (CSV column "Organization Title"), and **Other contacts** (people auto-saved because you emailed them: a free "who do I write to" list). Whether Other contacts are in the standard export differs between guides: check the Other contacts sidebar entry; Takeout is the fallback. [researched, conflicting]
- **Android users:** the step-by-step branch (connect Google in Contacts.app, or export and re-import; what to skip) is in `reference/android.md` [researched, untested]. WhatsApp's database is encrypted on Android and Signal/Telegram data is not reachable the same way, so treat **Google Contacts as the single source of truth**: connect it in Contacts.app or import the vCard, clean there, then export a vCard back and re-import into Google (replace, do not merge, or duplicates return). Telegram works the same on any phone (Telethon). LinkedIn works for everyone.
- **Reader:** none needed (Contacts.app engine). A vCard/CSV people reader could be added later; `linkedin.py` shows the pattern.
- **Privacy:** the export file contains the whole book: keep it in the workspace, delete it at wrap-up.
- **Status:** [researched], not exercised here.

### 3.3 Outlook / Exchange accounts and corporate directories in Contacts.app
- **What they are:** an Exchange/Microsoft 365 account added in Internet Accounts with Contacts switched on shows that account's server contacts in Contacts.app in their own group. A company directory (GAL) is normally search-only (looked up, not stored), but Outlook for Mac's sync-with-Contacts option or a one-off import can leave hundreds of cards in the user's *own* (iCloud) account, often carrying `ms-outlook://` links and the note "This contact is read-only…". That is the typical "work import" pile.
- **Value for cleanup:** explains a big bulk-delete pile; no relationship signal (nobody chose to add these).
- **What to do:** copies sitting in the iCloud account are ordinary cards that can be deleted despite the read-only note (confirmed in `reference/gotchas.md`; the contract's `urls_matching: "ms-outlook://"` removes just the link). Cards that live **inside the Exchange account itself** are server-managed: deleting them may delete them on the server, so do not bulk-delete those; instead offer System Settings > Internet Accounts > the account > switch Contacts off (hides them locally, deletes nothing).
- **Privacy:** corporate data on a personal device may be subject to company policy: do not export it anywhere.
- **Status:** [assumed] general macOS behaviour; the read-only-note and deletability part comes from the original run recorded in gotchas.md; not re-verified here.

### 3.4 Telegram
Owned by the Telegram module (`scripts/telegram/*`): it writes `W/sources/telegram/people.json` in its own richer shape (see `scripts/telegram/_people.py`), which `combine.py` reads directly (above). Its deck uses action keys `keep` / `delete` / `unsure`; the WhatsApp deck uses the same ones.

### 3.5 WhatsApp  (`scripts/whatsapp/`)
- **Value:** high for "people I chat with who are not saved" and last-chat dates; profile photos are a bonus.
- **How the user gets it:** Mac app (Full Disk Access or a Finder copy) or an unencrypted iPhone backup in Finder (untick "Encrypt local backup", Back Up Now). Detailed clicks, exit codes and the full verification table: `scripts/whatsapp/README.md`.
- **How the agent reads it:** `read.py` copies `ChatStorage.sqlite` (+ `-wal`/`-shm`), introspects the schema, writes `people.json`; `build.py` makes `decks/whatsapp-people.json` (+ photo gallery); `ops.py` turns the answers into ops.
- **Privacy:** copy only, text column never selected, working copy deleted, groups skipped.
- **Not possible:** Android (`msgstore.db` crypt14/15, needs the key from a rooted phone or the 64-digit E2EE backup key), WhatsApp's iCloud backup (`*.enc`; found on this Mac, unreadable), encrypted iPhone backup without password plus `iphone-backup-decrypt`. Per-chat "Export chat" `.txt` only helps for one person.
- **Status:** **beta**. [verified] reader/deck/ops on synthetic data, backup file-id rule, protected paths on macOS 27; [researched] everything about the live schema and the Mac container (single forensic KB plus the WhatsApp-Chat-Exporter source; press reports name the Mac file `Axolotl.sqlite`; the reader scans every sqlite file in the container); [unknown] whether macOS 27 lets a Full-Disk-Access terminal and the Finder copy read the container, and how `@lid` ids look in the table.

### 3.6 iMessage / SMS  (`scripts/sources/imessage.py`)
- **Value:** the best "who do I text" signal for iPhone users: iMessage plus SMS/RCS forwarded to the Mac. Gives handle (phone/email), message count, sent/received, first and last message date. No names (match by phone/email to the card). Short codes, alphanumeric senders and Messages-for-Business handles are skipped (counted).
- **How the user gets it:** grant **Full Disk Access** to the app that runs Claude: System Settings > Privacy & Security > Full Disk Access > add Terminal/iTerm/T3 Code/Claude > reopen the app. Takes about 2 minutes; switch it off afterwards. Alternative without FDA: copy `chat.db`, `chat.db-wal`, `chat.db-shm` in Finder and pass `--db`.
- **The trade-off to explain:** Full Disk Access lets that app read *everything* in the user's account (mail, messages, browser data), not only chat.db. That is why it is **opt-in**, why only a copy is read, and why we ask to turn it off after. A user who declines loses little: WhatsApp/Telegram/call signals still work.
- **How the agent reads it:** `python3 scripts/sources/imessage.py --workspace W [--db …]`. A 1:1 conversation = a chat with exactly one handle and no `room_name` (`chat.style` is not used: sources disagree whether 43 or 45 means group). Dates are nanoseconds since 2001-01-01 (older values in seconds are handled).
- **Privacy:** never selects `text` or `attributedBody`; copy deleted after reading; output holds only handles, counts and dates.
- **Limits:** history length depends on Settings > General > Keep Messages (30 days / 1 year / forever); Messages in iCloud may not have everything locally; `chat.db` has no display names.
- **Status:** [verified] this Mac refuses access without FDA (`Operation not permitted`), the reader reports that cleanly (exit 4); reader tested on a synthetic `chat.db`, Python 3.9 and 3.15, with and without `phonenumbers`. [researched] schema (message/handle/chat/chat_handle_join/chat_message_join), FDA requirement since macOS 10.14. Not run against a real chat.db.

### 3.7 Call history  (`scripts/sources/calls.py`, beta)
- **Value:** medium. Cellular and FaceTime calls: who you ring, answered or missed, duration. The file only exists when iPhone cellular calls on Mac ("Calls on Other Devices" on the iPhone, FaceTime > Settings > Calls from iPhone) or FaceTime are in use, and may hold little history.
- **Path:** `~/Library/Application Support/CallHistoryDB/CallHistory.storedata` (Core Data SQLite, table `ZCALLRECORD`: `ZADDRESS` blob, `ZDATE` seconds since 2001, `ZDURATION`, `ZORIGINATED`, `ZANSWERED`, `ZNAME`, `ZISO_COUNTRY_CODE`). [researched: forensic knowledge base; one older paper says `ZADDRESS` may be encrypted, so undecodable rows are counted and skipped] [verified: the path exists and is protected on this Mac: `Operation not permitted`.]
- **User effort / privacy / reading:** same as iMessage (Full Disk Access or Finder copy; copy only; no content). `python3 scripts/sources/calls.py --workspace W`.
- **Status:** **beta**, synthetic-tested only.

### 3.8 LinkedIn connections  (`scripts/sources/linkedin.py`)
- **Value for cleanup:** enrichment, not relationship: company and position for the cards you keep (fills the empty `org` / `job` fields), sometimes an email (only for connections who allow it, about 10% in practice). No last-contact date (`connected_on` is kept in `extra` only). Matching is by email first, then by name, so show `how` in the review.
- **How the user gets it (zero permissions, 10 minutes to 24 hours):** linkedin.com > Me > Settings & Privacy > Data privacy > **Get a copy of your data** > pick the larger archive (it includes Connections) > Request archive > LinkedIn emails a link > download the zip. LinkedIn's own help page says nothing about a connections-only option and quotes no waiting time; reports range from minutes to a day.
- **How the agent reads it:** `python3 scripts/sources/linkedin.py --workspace W --input ~/Downloads/<archive>.zip` (also accepts `Connections.csv` or the extracted folder). Reads only `Connections.csv`, in memory from the zip. Header: `First Name, Last Name, URL, Email Address, Company, Position, Connected On`; the reader finds the header row itself because the file starts with a "Notes:" preamble (about 3 lines); handles quoted multi-line notes, ISO or "11 Mar 2026" dates, UTF-8 or Windows-1252, credentials such as "Doe, PhD".
- **Privacy:** the export contains your professional network (names, employers). Stays local; delete the zip at wrap-up. `messages.csv` in the archive holds LinkedIn DMs with text: **not read**.
- **Limits:** only first-degree connections; CJK/Hebrew names may be mangled in the CSV.
- **Status:** [verified] on a synthetic file reproducing the documented layout; [researched] header, preamble and date format from third-party docs (LinkedIn does not document the file).

### 3.9 Signal
Out of scope. Signal Desktop's database is SQLCipher; since mid-2024 its key is protected with Electron's `safeStorage` (macOS Keychain) instead of plain text in `config.json`, and Signal on iPhone has no readable local store. Signal is also the app where the user least expects tooling to look. [researched: 2024 press + Signal commits]. If asked: Signal contacts are phone numbers already in the address book; there is no list worth importing.

### 3.10 Instagram / Facebook
Low value, skip. The data downloads list followers/following by username and name, with no phone numbers and no conversation recency that maps to cards. Only worth it for someone who knows people *only* by Instagram handle. [assumed, not researched in depth]

### 3.11 Other candidates (not built)
- **Email** (Gmail via the connector, Spark CLI, Mail.app's `Envelope Index`): last emailed per address is a strong signal for work contacts. A people reader would aggregate sender/recipient addresses and dates only. Not implemented; Mail.app's database also needs Full Disk Access. [assumed]
- **Calendar attendees:** meetings as a signal; same idea, not built.
- **Viber / WeChat / Line:** regionally important (Viber in CIS/Eastern Europe, WeChat in China). WeChat's local database is encrypted; Viber Desktop keeps a SQLite file under `~/Library/Application Support/ViberPC/`, unexplored. [assumed]

## 4. macOS privacy mechanics worth knowing (all verified on this Mac unless marked)

- `~/Library/Messages`, `~/Library/Application Support/CallHistoryDB`, `~/Library/Application Support/MobileSync/Backup` and other apps' folders in `~/Library/Group Containers` answer `Operation not permitted` to a process without Full Disk Access (shell on macOS 27.0). Listing `~/Library/Group Containers` itself works.
- There is **no prompt** for these in a non-interactive shell: the error is the only symptom. Readers translate it into instructions and exit with code 4.
- Full Disk Access belongs to the *app that launches the command*; after toggling it, that app must be fully quit and reopened. When that app is the one running the agent, the session ends at that moment: finish everything else first and resume from `state.json` afterwards.
- The Finder is allowed into these folders, so "copy these files in Finder" is a fallback that needs no FDA [assumed; not tested on macOS 27]. Copy the `-wal` and `-shm` files too: in WAL mode the newest rows live there (the fixtures prove the readers cope).
- On macOS 15+ app groups of other developers are increasingly blocked (a third-party article on macOS 27 says "denied by default" with no prompt). A Mac app's group container may therefore be unreadable even with a normal terminal. [researched, third-party]
- All readers open a copy with SQLite `mode=ro` (falling back to the disposable copy if WAL recovery needs write access) and delete it afterwards unless `--keep-copy`.

## 5. Personas

| User | Address book | Signals, in order |
|---|---|---|
| iPhone + Mac (the default) | iCloud via Contacts.app | Telegram, LinkedIn, WhatsApp (iPhone backup), iMessage (opt-in), calls (opt-in) |
| iPhone + Mac, Gmail contacts | iCloud and/or Google account in Contacts.app | same; mention Google "Other contacts" |
| Android + Mac | Google Contacts (connected account or vCard import) | Telegram, LinkedIn; WhatsApp is unreachable (encrypted) unless the user accepts an unofficial linked-device tool |
| Corporate Exchange mix | iCloud plus Exchange group | switch Exchange contacts off before triage; do not delete server cards |
| No Mac, Windows/Linux | out of the skill's macOS scope | the people scripts are portable; address-book writing is not |

## 6. Known gaps

- Nothing here was run against a live WhatsApp, Messages or call-history database (this shell has no Full Disk Access and WhatsApp is not installed). Treat first real runs as tests and read the `warnings` in each `meta`.
- WhatsApp: Mac container name/filename, `@lid` handling and ContactsV2 columns are the main unknowns; profile-photo layout on the Mac is unconfirmed; no decryption of encrypted iPhone backups.
- No vCard/CSV people reader (Google export) and no email/calendar reader yet.
- `combine.py` / `build.py` name matching imports `scripts/contacts/names.py` (`same_person`, `norm_tokens`, `canon`); if that API changes they silently use the weaker built-in matcher (`signals.json` / the build summary say which).
