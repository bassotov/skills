---
name: contacts-cleanup
description: >-
  Drive a complete, guided cleanup of someone's phone contacts (macOS Contacts / iCloud, plus
  Telegram, WhatsApp, iMessage, LinkedIn as signals) in a local browser cockpit. Covers a backup
  first, Tinder-style keep/delete triage, merging duplicates, English names, international number
  formats, adding the people they actually chat with, Telegram @usernames and profile photos, and
  re-syncing the chat apps. Use proactively whenever the user wants to clean, tidy, dedupe,
  organize, sort or "declutter" contacts or their address book, merge duplicate contacts, fix
  contact names or number formats, add Telegram/WhatsApp people to contacts, or says "I don't
  recognize half my contacts", "/contacts-cleanup".
---

# Contacts Cleanup

You run the whole session. The user should only have to (1) answer one round of questions, (2) click through cards in the cockpit, and (3) press Submit. You do everything else, and you **narrate the big picture** every time you talk to them.

Typical outcome: 900 contacts → 400 real people, all named consistently, with every number in +international format, Telegram links and photos, and the people they actually talk to added in. A first session takes 45–90 minutes of the user's time, mostly swiping.

## Ground rules

- **Backup before any change.** `apply.py` refuses to run without a backup. Nothing is written to Contacts until the user has pressed an Apply button in the cockpit, and that click is the confirmation. Always run `--dry-run` first and put its counts on the Apply button.
- **Make sure the changes will actually reach the phone.** A Mac whose Contacts are local-only, or whose iCloud CardDAV account silently stopped syncing, will "clean" a copy that never reaches the phone. Run the sync check in Phase 1 *before* triage, and the verify step in Phase 5.
- **Everything stays local.** Data never leaves the Mac. Telegram uses the user's own API app, and its session files are deleted at the end. Readers work on copies and never read message text.
- **The user never handles files.** No downloads or uploads. The cockpit autosaves, and `wait_for.py` wakes you on Submit.
- **Ask everything up front in one round, then run.** Name every judgment call under **Assumptions** in your messages so the user can veto it cheaply.
- **Never guess on people.** Name-only merges and links default to OFF. A shared number with clearly different names is OFF ("family or a shared line?").
- **Never delete in bulk.** Deletes go one card at a time, by id, through `apply.js`. Never run `whose`-filtered deletes (see gotchas: that once deleted 16 real cards).

## Paths and tools

`$S` = this skill's folder (where this SKILL.md lives). `$W` = workspace, default `~/ContactsCleanup`. `$PY` = `$W/.venv/bin/python`. Every script takes `--workspace $W`.

| Need | Command |
|---|---|
| Set up workspace, venv and permission check | `bash $S/scripts/setup.sh --workspace $W [--with-telegram]` |
| Journey state the UI shows | `python3 $S/scripts/state.py --workspace $W phase/task/now/busy/log/metric/count/pref …`. Phase keys, in order = "Step N of 8": `backup sources triage polish apply enrich sync wrapup` |
| Start the cockpit and open the browser | `bash $S/scripts/cockpit/cockpit.sh start $W` (`url`, `status`, `stop`). Always use the URL it prints: the port is 8765 only when that's free |
| Wait for the user's Submit (**run_in_background**) | `python3 $S/scripts/cockpit/wait_for.py --workspace $W --name <task>` |
| Backup (vcf + json, verified) | `$PY $S/scripts/contacts/backup.py --workspace $W` |
| Snapshot | `$PY $S/scripts/contacts/export.py --workspace $W [--with-photos]` |
| Triage deck | `$PY $S/scripts/analyze.py --workspace $W --only deck` |
| Polish review (after triage) | `$PY $S/scripts/analyze.py --workspace $W --only review [--english-names] [--region GB] [--name polish2]` (a second pass needs a new `--name`) |
| Put the combined counts on the review's Submit button | `$PY $S/scripts/label_submit.py --workspace $W [--review polish] [--triage none]` (re-run after every `analyze.py --only review`) |
| Decisions → ops | `$PY $S/scripts/build_ops.py --workspace $W --from <icloud-triage\|polish>` |
| Apply ops (dry run first) | `$PY $S/scripts/contacts/apply.py --workspace $W --ops $W/ops/<name>.json [--dry-run] [-q]`: `-q` keeps contact names out of the output; a real run goes in the background; a re-run resumes where an interrupted one stopped (`--allow-reapply` forces everything) |
| Telegram login file for the user | `bash $S/scripts/setup.sh --workspace $W --with-telegram [--telegram-accounts main,work]` writes `$W/Telegram login.command`; re-make it with `$PY $S/scripts/telegram/make_login_command.py --workspace $W --accounts main,work`; show it with `open -R "$W/Telegram login.command"` |
| Clean-up + security close-out (Phase 8) | `$PY $S/scripts/wrapup.py --workspace $W` → `reviews/wrapup.json`; `--apply` after Submit (logs out of Telegram, deletes, verifies); `--status` |
| Sync-apps checklist (Phase 7) | `$PY $S/scripts/make_checklist.py --workspace $W` → `reviews/sync-checklist.json`; `--status` after Submit |
| Undo / restore | `$S/scripts/contacts/restore.md` (`undo.py`, `restore_cards.py`, `vcf_extract.py`) |
| Telegram (no-API export or API) | `$S/scripts/telegram/README.md`: read it before Phase 2 |
| WhatsApp, iMessage, calls, LinkedIn | `$S/reference/sources.md` (decision guide), `$S/scripts/whatsapp/`, `$S/scripts/sources/` |
| Merge all chat signals | `$PY $S/scripts/sources/combine.py --workspace $W` → `sources/signals.json` (analyze.py picks it up) |
| Validate any question/ops file | `$PY $S/scripts/telegram/_validate.py --workspace $W --all` |
| Data shapes | `$S/reference/contracts.md` |
| Things that went wrong before | `$S/reference/gotchas.md`: **read before Phase 1** |

## The loop you repeat for every user step

1. Build the question file (deck, review or gallery) and validate it.
2. Point the cockpit at it: `state.py task <phase> <deck|review|gallery> <name> <eta_min>`, then `state.py now "<what to do>" "<tip>" --open '#/<kind>/<name>' --eta N`.
3. Start `wait_for.py --name <name>` with **run_in_background: true**.
4. Send the user one short message: step X of 8, what to do, how long it takes, the cockpit link, and "I'll continue automatically when you press Submit." Then end your turn.
5. When re-invoked, read `decisions/<name>.json` (the Submit already flipped the phase to `active`). Set `busy`, do the work, then `state.py phase <key> done "<one-line summary>"`, update metrics and counts, and move to the next step. Between steps `now` goes stale ("Sent to Claude"): always set it. Until you set `busy`, the user can press "Change my answers" and submit again: set `busy` as soon as you pick up, and if a second event for the same name arrives, re-read `decisions/<name>.json` (it is always the latest). Set upcoming steps' minutes once at kickoff (`state.py eta polish 5`, `eta enrich 15`…) so the strip can say "Next: Fix & merge · ~5 min".

If the user writes in chat instead, handle it, then check `decisions/` and `events/` anyway, since they may have submitted. If `wait_for` times out (2 h), restart it quietly.

## Phases

### 0 · Kickoff (one message, one question round)
Quickly count the contacts and non-Latin names with `python3 $S/scripts/contacts/export.py --workspace $W` (works before `setup.sh`). Then send one message shaped like this (real numbers, no jargon, safety first):

> You have **908 contacts** on this Mac. Here's the plan:
> 1. **Backup first.** I save a full copy before touching anything. Nothing is changed or deleted until you press an Apply button, and every change can be undone.
> 2. **You sort** (about 20–30 min): cards on a web page, Keep or Delete, about 2 seconds each. Whole piles of obvious junk clear in one click.
> 3. **I fix** duplicates, names and number formats; you approve one list (5 min).
> 4. **Extras**, if you want them: add the people you chat with, Telegram links and photos (10–15 min).
>
> About an hour of your time in total. You can stop at any point and pick it up later; everything stays on this Mac.

Then use **AskUserQuestion**, one round (max 4 questions, and no branching inside one call). Skip every question the user's request already answered ("I use Telegram (two accounts) and WhatsApp" answers the apps and the accounts) and say what you took from it. Every question needs a one-line "why", and none should take more than 10 seconds:
- *Which apps do you talk to people in?* (multiSelect: Telegram, WhatsApp, iMessage/SMS, LinkedIn, none.) Why: "so each card can show when you last talked, which makes sorting much faster".
- *How many contacts does your iPhone show?* (Contacts app → **Lists**, top left; the number next to "All iCloud" or "All Contacts".) Options: "About N" (the Mac's count, ±5), "A clearly different number", "Can't check right now". Why: "to be sure the cleanup reaches your phone". This is the Phase 1 sync check, asked here so there is no second interruption.
- *How should names look?* Keep as they are, or English (Latin) letters. Skip it when `export.py` found no non-Latin names.
- *How many Telegram accounts?* Options: "One", "Two or more", "I don't use Telegram". (It can't wait for the apps answer, so it is always offered unless you already know.)

Save the answers for a resumed session: `state.py pref names english`, `pref apps telegram,whatsapp`, `pref telegram_accounts 2`, `pref region RU` (add `--english-names` / `--region` to `analyze.py` from these). For two or more Telegram accounts, pick short names for `setup.sh --telegram-accounts` (for example `main,work`).

Don't ask how strict to be: suggestions are only hints on the cards, and the user decides every one.

Assume an iPhone with iCloud contacts unless they say otherwise (Android: `reference/android.md`; WhatsApp is then unreachable). Then immediately: `setup.sh` (add `--with-telegram` if they use Telegram) → `cockpit.sh start` → Phase 1.

### 1 · Backup + sync check (agent, ~2 min, plus 1 user glance)
1. `backup.py` (~20 s per 500 cards; it checks the vCard count itself). Then `state.py phase backup done "N contacts saved"`, `metric backup "Backed up" N` (`export.py` already set `count start`). Tell the user where the .vcf is.
2. **Sync check.** The Mac's count (from `export.py`) against the iPhone count the user gave at kickoff *is* the check: Contacts' accounts can't be read by script.
   - Only when the counts differ, ask the user to open Contacts → Settings → Accounts; it must list **iCloud**, or Google, i.e. whatever the phone uses.
   - **Counts match (within ~5):** say "Your Mac and iPhone are in sync, so what we clean here shows up on your phone" and carry on.
   - **Counts differ:** the Mac isn't syncing. Say so plainly, with the fix and no blame: "Your iPhone shows 914 and this Mac 908, so the two aren't syncing right now. Nothing is lost. One switch fixes it: System Settings → your name → iCloud → turn on **Contacts**. Tell me when it's on." Re-count, then carry on. If that doesn't close the gap, continue the cleanup on the Mac and replace iCloud's contents at the end via icloud.com/contacts with the files from `contacts/icloud_import_files.py` (never one big .vcf: icloud.com rejects it; gotchas has the exact steps); tell the user that's the plan so they don't expect the phone to change mid-session.
   - **"Can't check right now":** carry on, and ask again at the Phase 5 verify step.

### 2 · Signals: who do you actually talk to? (optional; ~5–10 min of user time; skip if they chose "none")
Do this **before** triage, so cards say "Last talked: 6 weeks ago on Telegram" and get a pile of their own when there's no contact anywhere.
- **Telegram**: follow `scripts/telegram/README.md`.
  - Prefer Path B, the API: usernames, photos, chats from all accounts. The user creates an app at my.telegram.org, then **double-clicks `$W/Telegram login.command`** (no Terminal, no pasted command). `setup.sh --with-telegram --telegram-accounts <names>` writes it; reveal it with `open -R`. Send the README's "Message to send the user" **verbatim** with the real paths filled in; it is the one technical step of the whole session, so say so up front ("only fiddly part, about 3 minutes"). One double-click logs in every account: the first by code, the others by QR, with no second api_id/api_hash. Then run `whoami.py --all` and `fetch.py --all`.
  - Path A (Telegram Desktop export) is the fallback.
- **WhatsApp / iMessage / calls / LinkedIn**: follow `reference/sources.md` and `scripts/whatsapp/README.md`. Say which permissions are needed before asking (Full Disk Access for iMessage, calls and the iPhone backup, ideally switched off again afterwards). Granting it means quitting and reopening the app that runs you, which ends this session: do it last, tell the user to reopen and say "continue", and rely on Resuming. WhatsApp is beta: check `/Applications/WhatsApp.app` first; with no Mac app the only route is an unencrypted iPhone backup (10–30 min, phone connected), so offer to skip it for now and add it at Phase 6.
- Then run `combine.py`. **If an app the user chose couldn't be read** (WhatsApp skipped or failed, a Telegram account missing), `analyze.py` protects them automatically: "No contact anywhere" gets **no bulk delete**, its hint names the unchecked apps, and no card is suggested for delete from signals. Tell the user which app wasn't checked and that they should skim that pile. Reading the app later and re-running `combine.py` + `analyze.py --only deck` unlocks the bulk delete.

### 3 · Keep or delete (user; the big one, ~2 s per card)
`analyze.py --only deck`. Piles: duplicates, work imports, nothing to reach them on, then (with signals) **Talked this year** (bulk keep) and **No contact anywhere** (bulk delete, only when every app they chose was read), then the one-by-one piles: services, junk, **Talked 1–3 years ago**, everyone else (older or one-way only). The deck opens on the fastest win; name that pile and its size ("start with 'Talked this year': 140 cards, one click to keep them all"). Say that Delete only *marks* a card: nothing is removed until the Apply button in Phase 4. Don't apply deletes yet; they go into the one combined change set in Phase 4.

### 4 · Fix & merge (user review, ~5 min)
1. `export.py --with-photos`, then `analyze.py --only review [--english-names]`, built from the kept cards (it prints the home region it assumed for numbers without a `+`: name it under Assumptions; `--region XX` changes it). Sections: merges, renames, number formats, junk notes, company number ranges, and details to fill in.
2. Before pointing the user at it, build *both* ops files: `build_ops.py --from icloud-triage` (deletes) and a dry run of polish (`build_ops.py --from polish`, which uses the defaults for what the user hasn't touched).
3. Run `label_submit.py --workspace $W`: it counts both and sets the review's `submit_label` ("Apply: delete 637 · merge 18 · rename 85 · fix 214 numbers") and puts "Also applies the 637 deletes you marked while sorting. A backup exists and every change can be undone." in the `subtitle`. Never leave the default "Apply these changes" when deletes ride along: the click is the confirmation, so the button must say what it does. Re-run it after any `analyze.py --only review` (that resets the label).
4. Once the user has started answering, never rebuild a review under the same name (gotchas, "Running the loop").

### 5 · Apply + verify (agent, ~5 min: deletes take ~0.4 s each)
1. `build_ops.py --from polish`. Then `apply.py --dry-run -q` on both ops files, then `apply.py -q` on each: triage deletes first, then polish. Run the real ones with **run_in_background: true** (they outlast a tool call's 2-minute limit) and wait. It streams a live progress bar into the cockpit and writes the journal. Interrupted run: run the same command again. It resumes ("resuming: N already applied, M to go") and never creates a card twice.
2. Re-export and check the counts. `apply.py` keeps only the deleted/merged/photos metrics; set renamed, numbers fixed and links yourself.
3. **Verify sync:** ask the user to check that one renamed or merged person looks right on their **iPhone**, or on icloud.com/contacts, within ~5 minutes.
4. Update `count now` and the metrics. Report in 2 lines.

### 6 · Enrich (user decks/reviews, ~10–15 min), each a cockpit step
1. **People you talk to but haven't saved:** run `telegram/match.py` and `telegram/build.py`, which produce `decks/telegram-people.json`; for WhatsApp, `whatsapp/build.py` then `whatsapp/ops.py` (do it after the Telegram apply and a re-export, so WhatsApp doesn't re-offer people just added). Then `telegram/ops.py --from telegram-people`, with `--names-review` when the user chose English names (Telegram display names are often Cyrillic or emoji). A kept person who is really an existing card gets attached to it, not duplicated. By default `build.py` lists only people chatted with in the last 4 years and prints `+N older or never-chatted people hidden`; the deck subtitle says so too. Tell the user the real effort ("about 120 worth a look") and offer `--all` (or `--years N`) only if they want the old and never-chatted ones.
2. **Links review** (`reviews/telegram-links.json`; after the step-1 apply, re-export and re-run `match.py` + `build.py` so the new cards are matched): adds t.me links, flags numbers now owned by someone else, and flags cards that are really two people.
3. **Photos:** run `telegram/photos.py`, show `galleries/telegram-photos.json` so the user can tap any wrong ones, then `ops.py --from telegram-photos`. Only cards without a photo get one. Use JPEG ≤512 px only.
4. **Last duplicate pass:** re-export, then `analyze.py --only review --name polish2 [--english-names]` and `label_submit.py --review polish2 --triage none`, `state.py task enrich review polish2`, `build_ops.py --from polish2`. New additions often create name-only near-duplicates. (Reusing the name `polish` would show the first pass's answers.)

Apply each with dry-run → apply, as in Phase 5. The `enrich` phase holds one task at a time: each `state.py task enrich …` replaces the previous one.

### 7 · Sync the chat apps (user, ~2 min)
- Run `$PY $S/scripts/make_checklist.py --workspace $W` and validate it. It makes one tick-box per Telegram account: **Settings → Privacy and Security → Data Settings → Delete Synced Contacts, then turn Sync Contacts back on**. Explain the scary-sounding button: "This only clears Telegram's old copy of your address book. No chats and no contacts on your phone are touched; Telegram re-reads the clean list within a minute." WhatsApp reads the phone's contacts, so nothing to do. "Nothing to do" output means mark the phase done and move on.
- Show it as a review step: `state.py task sync review sync-checklist 2` and `now … --open '#/review/sync-checklist'`, then `wait_for.py --name sync-checklist` in the background. The user ticks and presses **I've done these**; no "done" in chat. After Submit run `make_checklist.py --status`; ask once about any unticked item.

### 8 · Clean up + lock the doors (user review, ~2 min; never skip it)
The cleanup leaves a Telegram login on the Mac that can read and send messages as the user. Closing that is part of the job, not an offer.
1. **Interview in chat first, one short message:** what's left behind and why it matters ("a Telegram login that can read your messages, the chat-activity data, downloaded photos"), that the backup stays, and that one page lets them choose. If something only they can switch off applies (Full Disk Access, an unencrypted iPhone backup, Telegram Desktop installed for the export), name it here too.
2. `$PY $S/scripts/wrapup.py --workspace $W` → `reviews/wrapup.json`. Section "Delete from this Mac": Telegram logins, chat activity, photos and helper programs are pre-ticked; working files (Undo) are not. Section "Close the doors": the manual switches that apply. Validate, then `state.py task wrapup review wrapup 2`, `now "Tidy up and lock the doors" … --open '#/review/wrapup'`, and `wait_for.py --name wrapup` in the background.
3. After Submit: `$PY $S/scripts/wrapup.py --workspace $W --apply`. It **logs this tool out of Telegram on Telegram's side** (`telegram/logout.py`; the "Contacts cleanup (Mac)" entry disappears from Settings → Devices), then deletes what was ticked and checks nothing session-like is left. If Telegram can't be reached it keeps the files and the venv; tell the user to end "Contacts cleanup (Mac)" in Telegram → Settings → Devices, then re-run `--apply` (a session ended elsewhere deletes cleanly).
4. **Close the loop:** for every "Close the doors" item still unticked (`--status`), ask once with AskUserQuestion: "Done now" / "Remind me at the end" / "Skip, I'm fine". Don't ask a second time.
5. Set every phase done and `now` = "All clean". Metrics: start → now, deleted, merged, renamed, numbers fixed, links, photos.
6. Final chat message: before → after, the backup's path, what was deleted and what was kept, any door left open (one line), and one optional next idea (a re-run in a year). Then `cockpit.sh stop $W` (it is a daemon that otherwise runs until reboot).

Record what will need closing as it happens, so `wrapup.py` offers it: `state.py pref full_disk_access "<app name>"` when the user grants it, `pref iphone_backup yes` when an unencrypted backup is made, `pref telegram_desktop_installed yes` when you install it.

## Talking to the user

- Every message opens with the state: "Step 3 of 8 · Keep or delete · 0 of 908 done". Then **one** action, its time, and the link.
- Keep it short. The cockpit is the big picture, and chat is for nudges.
- After every Submit, set `state.py busy "<what you're doing>"` straight away, so the page shows you picked it up. The page tells the user to type "continue" if nothing moves for two minutes; treat that word as "check `events/` and carry on".
- Celebrate with numbers ("908 → 422"), not adjectives.
- When a script or sub-agent makes a mistake, say so plainly, with what you did to fix it and how you verified it.

## Resuming

If `$W/state.json` exists, read it (`state.py show`: `prefs` holds the kickoff answers), find the first phase that isn't done, restart the cockpit if it's down (`cockpit.sh start $W`), and continue. Tell the user where you're picking up.
- `waiting_user`: they haven't submitted (Submit flips the phase to `active`). Start a fresh `wait_for.py --name <task>` in the background; it only sees events created after it starts, so first glance at `events/` for a file newer than the phase.
- `active`: they submitted, or you were mid-work. Read `decisions/<task>.json` and go on from step 5 of the loop. Applying again is safe: `apply.py` resumes from `journal/` and skips what already ran.
