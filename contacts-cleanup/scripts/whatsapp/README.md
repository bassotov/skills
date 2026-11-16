# WhatsApp source (BETA, not verified against a live install)

Finds the people you chat with on WhatsApp **who are not in your address book**, with the date of the last chat, and optionally
their WhatsApp profile photos. Read-only: it works on a *copy* of WhatsApp's database and never reads message text.

`$S` = the skill folder, `$W` = the workspace, `$PY` = `$W/.venv/bin/python` (as in SKILL.md).

## What was verified, and what was not

| Claim | Status |
|---|---|
| Reader, deck builder and ops builder run end to end on a **synthetic** database (`_fixture.py`), incl. WAL file, iPhone-backup lookup, encrypted-backup refusal, Python 3.9 | verified here |
| iPhone-backup file id = `sha1("<domain>-<relativePath>")` (e.g. `AppDomainGroup-group.net.whatsapp.WhatsApp.shared-ChatStorage.sqlite` = `7c7fba66…cf01d`) | verified here (computed, matches the published hash) |
| This Mac's shell is denied access to other apps' group containers, `~/Library/Messages`, `MobileSync/Backup` (`Operation not permitted`, macOS 27) | verified here |
| WhatsApp's iCloud backup folder on a Mac (`~/Library/Mobile Documents/*whatsapp*/Accounts/<phone>/backup/`) holds only encrypted `*.enc` files | verified here (folder exists on this Mac; the `.enc` contents were not opened) |
| Mac app stores a plain (not encrypted) Core Data SQLite `ChatStorage.sqlite` in `~/Library/Group Containers/group.net.whatsapp.WhatsApp.shared/` | research only: one forensic knowledge base; press coverage of Mysk's May 2026 report names the file `Axolotl.sqlite` instead. The reader therefore scans every `*.sqlite` in the container for a `ZWACHATSESSION` table |
| Table/column names `ZWACHATSESSION(ZCONTACTJID, ZPARTNERNAME, ZSESSIONTYPE 0/1/2/3, ZLASTMESSAGEDATE, ZMESSAGECOUNTER)`, `ZWAMESSAGE(ZCHATSESSION, ZMESSAGEDATE, ZISFROMME)`, `ZWAPROFILEPUSHNAME(ZJID, ZPUSHNAME)`, Core Data epoch 2001-01-01 | research only (several forensic write-ups + the WhatsApp-Chat-Exporter source code, which targets the iOS app). The reader introspects the schema and degrades with warnings |
| Profile photos at `Media/Profile/<phone>-<timestamp>.jpg` / `.thumb` (group photos have two ids) | research only (iOS; Mac layout unconfirmed) |
| `ContactsV2.sqlite` / `ZWAADDRESSBOOKCONTACT(ZWHATSAPPID, ZABOUTTEXT)` | partly: table and those two columns appear in the exporter's source; the name columns are guesses, read defensively |
| Whether macOS 27 lets a terminal read the Mac app's container without Full Disk Access | unknown. Evidence is that it does not (see above); one third-party article says other-team group containers are "denied by default" on macOS 27 with no prompt |
| `@lid` ids (WhatsApp's privacy ids that hide the phone number) appear in `ZCONTACTJID` | unknown. Handled defensively: such chats are listed as `lid:<id>` with no phone and cannot become contacts |

Treat the first real run as a test: the reader prints warnings when the schema differs, and writes a `meta` block into `people.json`.

## Pick a route

Decide in this order: (1) `ls ~/Library/Group\ Containers | grep -i whatsapp` finds a folder: route A. (2) No Mac app but an iPhone: route B (needs Full Disk Access or a Finder copy, and an unencrypted backup; 10 to 30 minutes with the phone connected). (3) Android, or the user doesn't want either: skip WhatsApp, say so, and note in your Assumptions that "No contact anywhere" doesn't cover it. `read.py` with no flags tells you which of these applies.

**A. WhatsApp for Mac** (Mac App Store / whatsapp.com app, logged in). It is a *linked device*, so it may hold less history than your phone.

```
$PY $S/scripts/whatsapp/read.py --workspace $W
```
If macOS answers "Operation not permitted" (likely on macOS 15+/27) either:
1. System Settings > Privacy & Security > **Full Disk Access** > switch on the app you run Claude from > quit and reopen it > run again; switch it off afterwards, or
2. In **Finder**: Go > Go to Folder... > `~/Library/Group Containers/` > open the WhatsApp folder, copy `ChatStorage.sqlite` **and** `ChatStorage.sqlite-wal` **and** `ChatStorage.sqlite-shm` (and `ContactsV2.sqlite`, the `Media` folder if you want photos) into `$W/sources/whatsapp/raw/`, then
```
$PY $S/scripts/whatsapp/read.py --workspace $W --db $W/sources/whatsapp/raw
```
(Finder copy is untested on macOS 27.) Delete `sources/whatsapp/raw/` afterwards: it contains your messages.

**B. iPhone backup in Finder** (best coverage; about 10 to 30 minutes, mostly waiting). Needs an **unencrypted** backup:
Finder > your iPhone > General > "Back up all of the data on your iPhone to this Mac", **untick "Encrypt local backup"** (macOS asks for the old password to switch it off), Back Up Now. Then
```
$PY $S/scripts/whatsapp/read.py --workspace $W --from-iphone-backup
```
The reader lists `~/Library/Application Support/MobileSync/Backup/*` (also protected: same Full Disk Access / Finder-copy options as above, then add `--backup-dir <copied folder>`), picks the newest backup that contains WhatsApp, finds `ChatStorage.sqlite` through `Manifest.db` and copies it. Re-enable backup encryption afterwards if you use it.

An **encrypted** backup is refused with exit code 3. Reading it needs the backup password and a library such as `iphone-backup-decrypt` (PyPI): extract domain `AppDomainGroup-group.net.whatsapp.WhatsApp.shared`, path `ChatStorage.sqlite` (and `ContactsV2.sqlite`) into `sources/whatsapp/raw/` and use `--db`. Decryption is deliberately not built in.

**Not usable**
- WhatsApp's own iCloud backup (`Mobile Documents/*whatsapp*`, `*.enc`): encrypted with WhatsApp's key.
- Android: `msgstore.db.crypt14/15` is encrypted (needs the key file from a rooted phone or the 64-digit end-to-end backup key). Use Google Contacts as the source of truth instead (see `reference/sources.md`).
- "Export chat" (per-chat `.txt`) works for one person at a time only: handy to check a single last-chat date, useless for a list.
- Linking an unofficial client (whatsmeow/Baileys-based tools such as `wacli`) works for any phone including Android, but is unofficial and may put the WhatsApp account at risk; not implemented here.

## Then

```
$PY $S/scripts/whatsapp/build.py --workspace $W      # -> decks/whatsapp-people.json (+ galleries/whatsapp-photos.json)
# user swipes the deck in the cockpit, then:
$PY $S/scripts/whatsapp/ops.py   --workspace $W      # -> ops/whatsapp-people.json  (apply.js --dry-run first)
```
People whose card you deleted in the keep-or-delete triage (`decisions/icloud-triage.json`) are left out of the deck, and a same-name person is flagged "You deleted a card with this name earlier".

Deck actions use the same keys as the Telegram deck: `keep` (button "Add to contacts"), `delete` (button "Skip"), `unsure`. `keep` on a card from the "Maybe already saved" pile adds the number to the matching existing card; elsewhere it creates a new contact (cards that only have a number and no name are not created: ask the user who they are). Names are used as WhatsApp shows them; run the names polish afterwards. Gallery decisions: `remove` = do not set that photo; photos are saved as JPEG of at most 512 px (`sips`), as `reference/gotchas.md` requires.

## What gets written

`sources/whatsapp/people.json` (shape in `reference/sources.md`): per 1:1 chat the phone as E.164 (from the WhatsApp id), names seen (name in your phone book, WhatsApp "push" name the person chose for themselves, ContactsV2 name), first/last chat date, message count, how many you sent, and `extra.photo`. Groups, broadcasts, status and channels are skipped and only counted in `meta`. Profile photos go to `media/whatsapp/<digits>.jpg`. The working copy of the database is deleted after reading (`--keep-copy` to keep).

## Privacy

- Nothing leaves your Mac. The reader opens a copy, selects counts/dates/names/ids only; the message text column is never queried.
- WhatsApp's own profile photos are shown only if the other person's privacy setting allows it; check the gallery before applying.
- Chat names and numbers of people who never gave you their number end up in your address book only if you press "Add".
- The raw database copy you may have placed in `sources/whatsapp/raw/` contains message text: remove it after the run.

## Exit codes

0 ok | 2 not found / bad arguments | 3 encrypted iPhone backup | 4 macOS privacy denied access | 5 not a WhatsApp database or schema not understood.
