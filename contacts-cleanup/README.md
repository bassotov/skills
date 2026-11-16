# contacts-cleanup

Your address book has 900 contacts and you recognise 400 of them. This skill lets Claude run the whole cleanup with you: you answer one round of questions, sort cards in a local web page, and press Submit. Claude does the rest and tells you where you are at every step.

![Keep or delete](docs/deck.png)

## What you get

- **A backup first.** Nothing changes until you press Apply, and every change can be undone.
- **Keep or delete, pile by pile.** Duplicates, work imports and "no contact anywhere" clear in one click; the rest take about 2 seconds a card. Each card shows when you last talked (Telegram, WhatsApp, iMessage, calls).
- **Fix & merge.** Duplicates merged with the evidence shown, names in English letters if you want, every number in +international format.
- **Extras.** People you chat with but never saved, Telegram @usernames and profile photos.
- **Clean up + lock the doors.** It logs itself out of Telegram, deletes its temporary files, and walks you through anything only you can switch off.

| Journey | Review |
|---|---|
| ![Journey](docs/journey.png) | ![Review](docs/review.png) |

## Privacy

Everything stays on your Mac. The web page runs on `127.0.0.1`, readers work on copies, message text is never read, and Telegram uses your own API app (my.telegram.org) with a session that is ended at the end.

## Requirements

- macOS with Contacts.app (iCloud or local). Android/Google notes: `reference/android.md` (untested).
- Python 3.9+. `scripts/setup.sh` creates a venv with `phonenumbers` (and `telethon` with `--with-telegram`).
- Optional: a Telegram API app for usernames, photos and chat dates.

## Status

| Part | Tested |
|---|---|
| Contacts backup, triage, merge, rename, number formats, apply/undo | real address book (900 → 425 cards) |
| Telegram contacts, chats, links, photos (two accounts) | real accounts |
| iCloud replace via icloud.com (`icloud_import_files.py`) | real account |
| Cockpit UI (desktop + mobile) | Playwright, synthetic data |
| WhatsApp, iMessage, calls, LinkedIn readers | synthetic fixtures only |
| Telegram log-out at wrap-up | synthetic only |

## Layout

`SKILL.md` is what the agent reads. `reference/` holds the data contracts and the gotchas learned on the first real run. `scripts/` has everything the agent runs; `app/` is the cockpit. Self-test: `scripts/telegram/_selftest.py` (run it with the workspace venv).
