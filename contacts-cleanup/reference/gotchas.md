# Gotchas (learned the hard way)

## macOS Contacts
- **The AddressBook SQLite is off-limits.** Reading `~/Library/Application Support/AddressBook` fails with "Operation not permitted" because of macOS privacy protection (TCC). Always go through Contacts.app with JXA or AppleScript.
- **Automation permission prompt.** The first `osascript` call that talks to Contacts makes macOS ask the user. If the call hangs or errors with -1743 / "not authorized", the fix is: System Settings → Privacy & Security → Automation → enable Contacts for the terminal app, or Contacts → enable the app. Also check Privacy & Security → Contacts.
- **Speed.** Bulk reads (`app.people.name()`) take about a second for 1,000 cards. Per-person loops take minutes, so never loop for reads.
- **"Has a photo" checks.** `whose {image is not missing value}` returns every card. Call `p.image() !== null` per person instead; it's slow but correct.
- **Labels.** Phone labels look like `_$!<Mobile>!$_`. To keep a label when reformatting, set `phone.value = …` in place rather than deleting and re-adding.
- **Read-only corporate cards.** Cards copied from an Outlook/Exchange directory carry a note "This contact is read-only…". They can still be deleted.
- **Never delete with `whose` (`app.delete(app.people.whose({...}))`).** A test filter in this form once deleted 16 real cards along with the test cards. Delete only by id, one card at a time, and write test cards with a name prefix guard.
- **Duplicate names.** Several cards can share a name. Address cards by `id` (`app.people.byId(id)`), never by name, except for unique names you've verified.
- **Restoring.** Double-clicking the backup .vcf re-imports every card. That restores deleted cards but doesn't undo edits (the journal + `undo.py` handles those). If the user imports it over a cleaned list, they get duplicates; tell them to restore only into a fresh state.
- **Cyrillic hiding in Latin names.** A Latin-looking name like "Mаrianne" can contain a Cyrillic letter, so search and sorting break. `names.py` fixes these homoglyphs.

- **Set photos as JPEG, never TIFF.** `read … as TIFF picture` stores an uncompressed image, about 1.4 MB per card. 263 photos added about 400 MB of vCards and iCloud sync stalled. Resize to 512 px JPEG (`sips -Z 512 -s format jpeg`) and use `read … as JPEG picture`; each card then ends up around 130 KB.
- **Bulk `people.vcard()` fails (-1741) when cards are large.** Loop per person and write the result with NSString `writeToFile`.
- **Sync check.** Contacts → Settings → Accounts shows the account (it should be iCloud / CardDAV). icloud.com/contacts is the server-side truth, so check there first when the phone doesn't match the Mac.

## When the Mac doesn't sync with iCloud (it happened on the first real run)
- **What it looks like:** Contacts → Settings → Accounts showed an "iCloud CardDAV" account that was enabled and set to fetch automatically, but it had silently stopped pushing changes. The Mac had 908 cards, while iCloud and the iPhone had 914 older ones. The whole cleanup ran against the Mac's copy.
- **How to spot it:** the Mac sidebar shows only "All Contacts" with no "iCloud" section, and the count differs from the iPhone (Contacts → Lists) or from icloud.com/contacts.
- **Fix used:**
  1. On icloud.com/contacts, press ⌘A, then ⋯ → Export vCard. That's both the backup and a way to find cards that exist only on the phone; diff it against the Mac's original backup by phone, email and name.
  2. Add any phone-only cards to the clean set.
  3. Export the clean set per person, skipping test cards.
  4. On icloud.com, press ⌘A → Delete, then ⋯ → Import Contacts with each part from `icloud_import_files.py`, one at a time (see 4b).
  4b. **icloud.com rejects big imports** ("Could Not Import Some Contacts"): a 37 MB file with cards up to 750 KB failed on the first real run. Before importing, shrink every photo to ~320 px JPEG q70 (cards ≤ ~85 KB) and split into files of ~85 cards (~2 MB each); keep a no-photo file as a fallback. `scripts/contacts/icloud_import_files.py` does all of this (worked on the first real run: 5 parts, 425 cards). A partial import leaves some cards behind, so delete all again before re-importing.
  5. On the Mac, remove the stale CardDAV account and turn on System Settings → Apple Account → iCloud → Contacts. Choose **Don't Merge** when it asks about cards on this Mac, or duplicates come back.

## Numbers
- Local formats: Russia `8XXXXXXXXXX` → `+7`, UK `07…` → `+44`, `00` prefix → `+`. Every other number without `+` gets the user's home region; ask about it once if it's unclear.
- **Corporate number ranges.** Many cards whose numbers differ only in the last 2–3 digits (e.g. +7 900 123-4x-xx) are company SIMs, often dead or reassigned. Flag them; Telegram tells you whether the number now belongs to someone else.

## Telegram
- The native macOS **Telegram.app** exposes nothing to accessibility or scripting, so it's useless as a data source. **Telegram Desktop** (the Qt app, `brew install --cask telegram-desktop`) can export the contact list as JSON.
- **24-hour block.** A freshly logged-in Telegram Desktop may refuse a *full* data export for 24 hours. The contact-list-only export still worked. The API path avoids this entirely.
- **The API path needs the user's own app** from my.telegram.org (api_id + api_hash). Some agent harnesses block reading secret-store paths, so **the user runs `login.py` in their own Terminal**. It stores the hash in `W/telegram/<account>.config` (chmod 600). Never name that folder "secrets".
- **The login code goes to the Telegram app,** in the chat named "Telegram" with the blue tick, not to SMS. People look in the wrong account or folder; tell them to search "Telegram". Some accounts get it by email. A code pasted into any Telegram chat is invalidated instantly (anti-phishing). QR login (`login.py --qr`) avoids codes entirely.
- **Multiple accounts are common.** Ask "Do you have more than one Telegram account?" The second one often holds most of the real chats.
- **`contacts.resolvePhone` = an hour-long FloodWait** on the first call. Never look up numbers one by one. Use GetContacts + dialogs, then match by name.
- People hide their phone number, so name matching (transliteration + diminutives) finds about 25% more links than phone matching.
- **A phone match with a completely different name means a reassigned number.** Don't link it; offer to remove the number.
- **Two Telegram accounts on one card** usually means the user merged two people. Offer a split.
- Telegram's iOS app writes `t.me/@id123` URLs into cards. Remove them once a `t.me/<username>` link exists.
- Telegram's contact list keeps every number ever synced (1,000+ entries) until the user taps **Delete Synced Contacts** in Data Settings. Do that after the cleanup, then re-enable sync.

## UX lessons from the first real run
- Users type into the wrong column (a surname into "Phone") and the meaning is still obvious. Interpret intent and log it as an assumption; don't bounce it back.
- Users ticked all the "maybe" merges, and one was wrong (two Igors). Show the evidence on merge cards (numbers, Telegram accounts) so the user can see why two cards look like one person.
- The biggest wins come first: bulk-clear the work-import and never-chatted piles. Point to them explicitly.
- Unanswered questions pile up. Re-ask an open question once, next to the next action, then stop asking.

## Running the loop (agent mechanics)
- **Cockpit port.** `cockpit.sh start` takes 8765 only when it is free (another workspace's cockpit may hold it). Use the URL it prints, never a hard-coded one.
- **Review answers are per review name and item id.** `m1`, `SYN|0`... mean different things after `analyze.py --only review` is re-run on a changed address book, and the old `decisions/polish.json` is marked submitted (the page opens as "Sent"). For a second pass write a new review: `analyze.py --only review --name polish2`, then `label_submit.py --review polish2 --triage none`, `state.py task enrich review polish2`, `build_ops.py --from polish2`. `analyze.py` warns when `decisions/<name>.json` already exists.
- **Dry-run output carries names.** `apply.py` prints one line per op; use `-q` (SKIP/FAIL lines plus the summary) so a 600-card cleanup doesn't dump contact names into the chat.
- **Real applies outlast a tool call.** ~0.4 s per delete, so 600 deletes is 4+ minutes; the default tool timeout is 2 minutes. Run `apply.py` with `run_in_background: true` and wait. A killed run leaves a half-applied list and a journal. Just run the same `apply.py` command again: it **resumes** (skips every op the journals for that ops name record as OK, prints `resuming: N already applied, M to go`; `create` ops are matched by their stable `ref`, so no card is created twice). `--allow-reapply` ignores the journals and re-runs everything: read the journal first, and never for files with `create` ops. (Before resume existed the refusal check compared against `"ok": true` with a space, but the JXA journal writes `"ok":true`, so it never fired; don't rely on old advice that "apply refuses a second run".)
- **Metrics.** `apply.py` keeps *deleted*, *merged* and *photos* up to date. *Renamed*, *numbers fixed* and *links added* are yours to set from the ops (`state.py metric renamed "Renamed" N`); `label_submit.py --print` shows the counts.
- **One task per phase.** `state.py task enrich …` replaces the phase's previous task; the UI finds a task's step by name, so only the current one gets its "Step N of 8".
- **`ops.py --from telegram-new-people`** writes `ops/telegram-people.json` (replacing the direct one), not `ops/telegram-new-people.json`.
- **Signals only cover the apps that were read.** If the user chose WhatsApp (`state.py pref apps ...`) and it couldn't be loaded, WhatsApp-only friends would land in "No contact anywhere". `analyze.py` now guards this: when any chosen activity app (telegram, whatsapp, imessage, calls) has no activity data in `signals.json` coverage, that pile has **no bulk delete**, its hint names the unchecked apps, and signals never suggest delete (`deck.signals_unchecked` lists them; analyze prints a WARNING). Read the missing app, re-run `combine.py` and `analyze.py --only deck` to unlock it. A Telegram read for fewer accounts than `pref telegram_accounts` counts as unchecked too.
- **Contacts' accounts aren't scriptable** (no account class in its dictionary, `groups` is empty for iCloud), so the sync check is the Mac-vs-iPhone count; only a user glance at Contacts → Settings → Accounts can confirm the account.

## Closing out
- **A leftover Telegram session is a full account login.** On the first real run the session files sat in the work folder after the cleanup was done. `wrapup.py --apply` now logs out on Telegram's side (`telegram/logout.py`) before deleting, so the user doesn't have to hunt for it in Settings → Devices; sessions show there as "Contacts cleanup (Mac)".
- Users who already ended the session in Devices are fine: `logout.py` sees it as already ended and deletes the files.
