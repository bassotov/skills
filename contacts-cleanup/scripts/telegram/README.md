# Telegram module

Adds the people you actually talk to on Telegram to the address book, links each card to its Telegram
account, fills in missing profile photos, and flags problems (numbers that now belong to someone else,
cards that are really two people). Everything runs on the user's Mac; nothing is uploaded anywhere.

`$S` = the skill folder, `$W` = the workspace (default `~/ContactsCleanup`), `$PY` = `$W/.venv/bin/python`.

## Pick a path

| | **A. No-API export** | **B. API (Telethon)** |
|---|---|---|
| Setup for the user | install Telegram Desktop, one export (~5 min) | create a free Telegram "app" + log in (~3 min per account) |
| You get | saved contacts with phone numbers, plus "people you chat with often" | everything in A, plus **@usernames, user ids, last-chat dates, profile photos**, several accounts |
| You don't get | @usernames, chat dates, photos | - |
| Best for | "I just want my Telegram people in my contacts" | the full job; recommended when the user is happy to do one extra step |

Both paths end in the same file (`sources/telegram/people.json`) and the same decks and reviews. They can be
combined (API for the main account, an export for another one).

## Path A: no-API export (Telegram Desktop)

What the user does (tell them exactly this):

1. Install **Telegram Desktop**, the Qt app from telegram.org, not the native "Telegram" app from the Mac App Store.
   You can run `brew install --cask telegram-desktop` for them. The native macOS app can't export anything.
2. Open it and log in. Easiest: on the phone go to Settings -> Devices -> **Link Desktop Device** and scan the QR.
3. In Telegram Desktop: **Settings -> Advanced -> Export Telegram data**.
4. Untick everything except **Contacts list**. Set the format to **Machine-readable JSON**. Click **Export**. It takes under a minute.
5. Tell Claude it's done. Claude finds `~/Downloads/Telegram Desktop/DataExport_<date>/result.json` itself.

Notes:
- A brand-new Desktop login sometimes makes Telegram refuse a *full* export for 24 hours ("for security
  reasons"). The contacts-only export normally still works. If even that is refused, use path B.
- The export has no @usernames or photos, and no chat dates (unless the user also ticks "Personal chats").
  Cards are sorted into "chat often" and "saved" instead of by last chat.

Agent:
```
$PY $S/scripts/telegram/import_export.py --workspace $W --file ~/Downloads/"Telegram Desktop"/DataExport_*/result.json
```
Several saved entries with the same full name (one person, two numbers) are collapsed into one person with
several numbers. Then continue at "Agent flow" below, from `match.py`.

## Path B: API (Telethon)

The agent can't type into prompts, and secrets must not go through chat, so **the user runs the login themselves**, by
double-clicking a file, once for all their Telegram accounts. It is the only technical step of the whole cleanup; say so.

**Agent, before sending the message** (`$PY` = `$W/.venv/bin/python`):
```
bash $S/scripts/setup.sh --workspace $W --with-telegram --telegram-accounts main,work   # or just --with-telegram for one account
# already set up? re-write only the file:
$PY $S/scripts/telegram/make_login_command.py --workspace $W --accounts main,work
open -R "$W/Telegram login.command"      # shows the file selected in a Finder window; the user double-clicks it
```
Account names are short labels the user never types (`main`, `work`, anything letters/digits/`-`/`_`); one per account they
told you about at kickoff. The file `cd`s into the workspace and runs `login.py --workspace $W --accounts main,work` with the
workspace's venv python, then waits for a key so the result can be read.

### Message to send the user (copy it, replace `$W` with the real absolute path and `<number of accounts>`, change nothing else)

> **Connect Telegram (about 3 minutes, the only fiddly step).** It lets me see who you actually chat with,
> so every contact card can say "last talked 2 weeks ago". I only read the list of people and dates, never
> your messages, and nothing leaves this Mac.
>
> **Part 1: get two codes from Telegram (browser)**
> 1. Open **https://my.telegram.org** and type your phone number with the country code (like +44…).
> 2. Telegram sends a login code **inside the Telegram app**, not by SMS: open Telegram on your phone, search
>    for the chat called **Telegram** (blue tick), and type the code from its newest message into the website.
> 3. Click **API development tools**. Fill in only *App title* and *Short name* (e.g. `contacts` for both),
>    leave the rest as it is, and click **Create application**.
> 4. Leave that page open. You need two things from it in a moment: **App api_id** (a short number) and
>    **App api_hash** (a long line of letters and digits).
>
> **Part 2: log in (one double-click)**
> 5. In the Finder window I just opened, double-click **Telegram login** (it is also at `$W/Telegram login.command`).
>    A Terminal window opens and asks a few questions. If macOS asks whether you're sure, click **Open**.
> 6. Answer them, pressing Return after each:
>    - **api_id**: paste the number from the page.
>    - **api_hash**: paste the long line. *Nothing appears while you paste. That's normal, it's hidden like a password.*
>    - **phone number**: with the country code, like +44…
>    - **code**: a new code arrives in that same **Telegram** chat on your phone. Type it in.
>    - **cloud password**: only if you set up two-step verification in Telegram (hidden as well).
> 7. You have <number of accounts> accounts, so it then repeats for the next one **without asking for api_id or
>    api_hash again**, and with **no code to type**: it shows a QR code. On your phone open Telegram **for that
>    account** → Settings → Devices → **Link Desktop Device** and scan it. (To switch to another account in the
>    Telegram app, tap and hold the profile tab, or use Settings → your name → the account list.)
> 8. When the window says **All done**, tell me "done". (Only one account? Skip step 7.)
>
> **If something goes wrong**
> - *No code in the Telegram chat after a minute?* Type `qr` instead of a code. A QR code appears; on your
>   phone open Telegram → Settings → Devices → **Link Desktop Device** and scan it. No code needed.
> - *The QR doesn't work or times out?* The window switches to a login code by itself.
> - *The website shows "ERROR" when you create the application?* Turn off any VPN or ad blocker, reload, try again.
> - *macOS won't open the file?* Right-click it → **Open** → **Open**.
> - *Never paste a login code into a Telegram chat.* Telegram cancels the code if you do.
> - Stuck anywhere? Tell me what the Terminal window says and I'll sort it out.
>
> You can undo this at any time: Telegram → Settings → Devices shows the session, and I remove it at the end.

(Delete step 7 and the "<number of accounts>" wording for a single account. Part 1 is only needed once: **one my.telegram.org app
works for every account**, so `login.py` reuses the api_id/api_hash of the first account for the others.)

If the double-click is impossible (no Finder, remote session) the same thing from a Terminal:
`$PY $S/scripts/telegram/login.py --workspace $W --accounts main,work`.
A **later** account (the user remembers one more after the first login): add it with
`make_login_command.py ... --accounts work` and ask for one more double-click; no app credentials are asked again.

What the script does at each prompt, for when the user reports what they see:
- It says **where the login code went**: "in your Telegram app" (the chat named Telegram on a device that is
  already logged in; it is *not* an SMS), or "SMS" / "e-mail" / "phone call".
- At the code prompt it also accepts `sms` (resend by the next method), `qr` (switch to QR) and `quit`.
- Method: the first account logs in with a code, **QR is the default from the second account on** (no phone number, no code); `--code` forces codes
  and `--qr` forces QR for every account of the run. A default QR that times out falls back to a code by itself; an explicit `--qr` does not.
- The QR appears in the terminal and refreshes by itself every ~25 s.
- On success it prints `Logged in as <name> (@username, +phone)`.

Time: about 3 minutes for the first account (creating the app is most of it), about 1 minute for each next one (scan a QR, nothing to type).

Agent (after the user says it worked):
```
$PY $S/scripts/telegram/whoami.py --workspace $W --all      # name / @username / phone, or NOT AUTHORIZED
$PY $S/scripts/telegram/fetch.py  --workspace $W            # ~10-30 s: contacts + private chats -> people.json
```
If the login failed, read `$W/telegram/login-<account>.log` (no secrets in it: error names, which code type
was sent, masked phone). Typical fixes: wrong api_id/api_hash -> login.py forgets them by itself when Telegram rejects them, so just ask for another
double-click (it asks for both again); code never arrives -> type `qr`. Accounts that already logged in are skipped
("already logged in"), so a re-run only does the missing ones.

## Agent flow (both paths)

0. Snapshot with photo info: `$PY $S/scripts/contacts/export.py --workspace $W --with-photos` (photos.py needs `hasImage`; without it everything is still safe because apply uses `only_if_empty`).
1. `match.py` links people to cards (link -> number -> name, using each card's original pre-rename name and its nickname from older snapshots) and prints a summary.
   `$PY $S/scripts/telegram/match.py --workspace $W` (defaults: newest snapshot, older ones as "previous")
2. `build.py` writes `decks/telegram-people.json`, `reviews/telegram-links.json` (and the photo gallery if photos exist).
   Show the deck first: `state.py task enrich deck telegram-people`. Wait for Submit with `wait_for.py --name telegram-people` (background).
3. (Path B, optional but nice) `photos.py --scope deck`, then `build.py` again: the swipe cards get avatars.
4. Decisions -> ops. Either directly, or with a names review so the user can fix spellings first:
   - `ops.py --from telegram-people` -> `ops/telegram-people.json`
   - or `ops.py --from telegram-people --names-review`, wait for `telegram-new-people`, then `ops.py --from telegram-new-people` (it writes `ops/telegram-people.json`, replacing the direct one)
   Apply: `apply.py --ops $W/ops/telegram-people.json --dry-run`, then for real. Kept people who already exist (same link / same number / loose name match, e.g. "Stas B" = "Stas Belov") are **attached** to the existing card instead of duplicated.
5. Re-run `export.py --with-photos`, `match.py`, `build.py` (the new cards are now linked), then show `reviews/telegram-links.json`; `ops.py --from telegram-links`; dry-run; apply.
6. (Path B) `photos.py` -> `galleries/telegram-photos.json`; the user taps wrong ones; `ops.py --from telegram-photos`; apply.
7. **Last step for the user, on every Telegram account** (phone app): Settings -> Privacy and Security -> Data Settings -> **Delete Synced Contacts**, then switch **Sync Contacts** back on. Telegram then mirrors the clean address book.
8. Wrap-up: offer to delete `$W/telegram/` and `$W/sources/telegram/` (see Privacy).

## What the user sees

- **Deck "People from Telegram"** (people not in the address book). By default only people chatted with in the last 4 calendar years are listed (`build.py --years N` changes that, `--all` lists everyone): the rest is a count, "+487 older or never-chatted people hidden", in the build summary and the deck subtitle, so the deck is the ~120 worth a look instead of 600+. Piles by last chat: *Chatted this year or last* (suggest Add) / *2-4 years ago*; with `--all` also *5+ years ago* (bulk Skip) / *Saved, never chatted* (bulk Skip). People with no chat dates at all (export path) are never hidden. Export path: *You chat with them often* / *Saved in Telegram*. Each card: @username (link), number (or one line "No number — will be saved with their Telegram link"), last chat, which of your accounts (only when you have more than one), other names, and a warning when a card with that name was deleted earlier or when it probably is an existing card.
  People whose number was on a card the user deleted in the triage step are not offered again.
- **Review "Telegram links and fixes"**: `links` (same number or existing link; on, collapsed, "toggle all"), `name_links` (names only; **off**), `reassigned` (number now registered under a totally different name; **off**; on = remove it from the card), `split` (a card with two different Telegram accounts; **off**; on = move the second one to its own card), `ambiguous` (a person who matches several cards; **off**; turn on the card where the link belongs). Empty sections are left out.
- **Gallery "photos from Telegram"**: only cards without a photo; tap the wrong ones.

## Privacy and revoking

- Everything stays on this Mac, under `$W`. The scripts talk only to Telegram, with the user's own API app. They never read message text and never write to Telegram.
- Cheap read calls only: contacts list, dialog list, profile photos. Never `ResolvePhone` (it triggers an hours-long FloodWait) and never import/delete contacts. A FloodWait stops that step cleanly and prints how long to wait.
- `api_hash` is typed hidden and stored in `$W/telegram/<account>.config` (permissions 600, folder 700; the folder is deliberately not called "secrets"). The login code and 2FA password are never written anywhere.
- **To revoke:** (1) delete the session: `rm -r $W/telegram` (that removes the session files and the saved api_hash); (2) in Telegram: Settings -> **Devices** -> terminate the session that was created (it shows the API app's name); (3) delete the fetched data: `rm -r $W/sources/telegram $W/media/photos`. The Telegram API app on my.telegram.org can simply be left unused.

## Files

| File | Purpose |
|---|---|
| `login.py` | user-run login (code / SMS resend / 2FA / QR), `--accounts main,work` in one run, shared api app, QR from the 2nd account |
| `make_login_command.py` | writes the double-clickable `W/Telegram login.command` (`setup.sh --with-telegram` calls it) |
| `whoami.py` | verify sessions (read-only) |
| `fetch.py` | contacts + private chats per account -> `sources/telegram/<account>.json`, merged into `people.json` |
| `import_export.py` | tdesktop `result.json` -> `sources/telegram/export-<label>.json` + `people.json` |
| `match.py` | people <-> cards -> `sources/telegram/matches.json` |
| `build.py` | deck + review (+ gallery refresh) |
| `photos.py` | profile photos (JPEG <=512 px, <200 KB) -> `media/photos/<userid>.jpg`, gallery |
| `ops.py` | decisions -> `ops/<name>.json` |
| `_validate.py` | checks decks / reviews / galleries / ops against `reference/contracts.md` |
| `_selftest.py` | offline end-to-end test on synthetic data (run with the venv python to include the login test) |
| `_common.py`, `_people.py`, `_attach.py`, `_names.py` | shared helpers (`_names.py` delegates to `scripts/contacts/names.py`) |

### `people.json` (written by fetch.py / import_export.py)
`{"meta": {...}, "people": {"<key>": {key, id, names[], phone, phones[], usernames[], last_chat, accounts[], is_contact, contact_in[], chat_in[], chat_known, frequent, frequent_rating, saved_on, joined_on, unread, last_out, source}}}`.
Key = Telegram user id (global across accounts, so one human on two of the user's accounts is one person), or `ph<digits>` for export-only entries.
A dialog whose only message is "X joined Telegram" does **not** count as a chat (`joined_on` instead of `last_chat`).

### Additive fields (not in the contract; the UI ignores them)
- review items carry `data` (machine-readable payload that `ops.py` reads, so the ops match exactly what the user saw)
- review sections `name_links` (extra section key) and the review `telegram-new-people` (an `edit` section with prefilled English names)
- deck flag tone `info` (neutral chip; only `warn` is styled specially by the UI)
- deck cards use the optional `avatar` field when a photo was downloaded

## Self-test
```
$PY $S/scripts/telegram/_selftest.py      # offline, synthetic data, ~2 s
```
