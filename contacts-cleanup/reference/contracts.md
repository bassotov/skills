# Data contracts

Every piece of the skill talks through **files in one workspace folder** plus a tiny local HTTP server ("the cockpit"). The agent writes the *questions* (decks, reviews, galleries, state). The user answers them in the browser, and the cockpit saves the *answers* (decisions). The agent then turns the answers into *ops* and applies them. Nothing is ever downloaded or uploaded by hand.

```
agent ──writes──▶ state.json, decks/, reviews/, galleries/      ──▶ cockpit UI (browser)
agent ◀──reads── decisions/<name>.json, events/<ts>-<name>.json ◀── user clicks
agent ──builds──▶ ops/<name>.json ──apply.js──▶ Contacts.app ──▶ journal/<ts>.jsonl
```

## Workspace layout

Default: `~/ContactsCleanup/`. Override with `--workspace`. Created by `scripts/setup.sh`.

```
W/
  state.json                 journey state — the agent writes it, the UI renders it (polled every 2s)
  snapshot/contacts-<ts>.json  exports from Contacts.app (export.js)
  backup/contacts-<ts>.vcf   full vCard backup (backup.py); restore = double-click
  decks/<name>.json          swipe/triage decks           → UI route #/deck/<name>
  reviews/<name>.json        review sheets (merge/edit/toggle/form) → #/review/<name>
  galleries/<name>.json      photo grids                  → #/gallery/<name>
  decisions/<name>.json      the user's answers (UI autosaves on every action)
  events/<ts>-<name>.json    "user pressed Submit on <name>" (wait_for.py watches this)
  ops/<name>.json            operations built from decisions (input to apply.js)
  journal/<ts>-<name>.jsonl  every change applied, for audit/undo
  media/                     photos etc., served at /media/...
  sources/                   imported raw data (telegram export, whatsapp db copy, …)
  telegram/                  Telethon session + config (chmod 700) — never name this folder "secrets"
  .venv/                     python venv (phonenumbers, telethon optional)
```

## state.json

```json
{
  "title": "Contacts cleanup",
  "started": "2026-11-15",
  "counts": {"start": 908, "now": 422},
  "metrics": [
    {"key": "deleted", "label": "Deleted", "value": 637},
    {"key": "merged",  "label": "Merged",  "value": 18},
    {"key": "photos",  "label": "Photos added", "value": 263}
  ],
  "phases": [
    {"key": "backup",  "title": "Backup", "status": "done", "summary": "908 contacts saved"},
    {"key": "triage",  "title": "Keep or delete", "status": "waiting_user",
     "summary": "908 cards in 4 piles", "task": {"type": "deck", "name": "icloud-triage"}, "eta_min": 20}
  ],
  "now": {
    "title": "Swipe through your contacts",
    "detail": "Start with 'Work import' — it's 186 cards you can probably clear at once.",
    "eta_min": 20,
    "open": "#/deck/icloud-triage",
    "who": "user"
  },
  "log": [{"t": "2026-11-15T21:07:00", "text": "Backup saved: 908 contacts"}],
  "busy": null
}
```

- `phases[].status`: `todo | active | waiting_user | done | skipped`. `active` = the agent is working; `waiting_user` = the ball is with the user.
- `now.who`: `user` (show a big call to action button) or `agent` (show "Claude is working…" with `busy`).
- `busy`: `null` or `{"text": "Applying 637 deletions", "done": 120, "total": 637}` — the UI shows a live progress bar.
- With `who: agent` and no `busy`, the UI shows an indeterminate bar, and after two minutes without any state change a hint to type "continue" in the chat. Set `busy` as soon as you pick a submit up.
- `log`: newest last. The UI shows the last ~8 entries.
- `prefs` (optional, not rendered): kickoff answers saved with `state.py pref <key> <value>` (names, apps, region, telegram accounts) so a resumed session can read them.
- Write state only through `scripts/state.py` (atomic write, keeps the schema).

## Deck (`decks/<name>.json`) — the swipe triage

```json
{
  "name": "icloud-triage",
  "title": "Keep or delete?",
  "subtitle": "Go pile by pile. Undecided cards stay as they are.",
  "actions": [
    {"key": "keep",   "label": "Keep",     "hotkey": "k", "tone": "positive", "swipe": "right"},
    {"key": "delete", "label": "Delete",   "hotkey": "d", "tone": "negative", "swipe": "left"},
    {"key": "unsure", "label": "Not sure", "hotkey": "u", "tone": "neutral",  "swipe": "up"}
  ],
  "buckets": [
    {"key": "dupes", "label": "Duplicates", "hint": "Same number as another card.", "bulk": ["delete"]},
    {"key": "rest",  "label": "Everyone else", "hint": "Would you ever contact them?", "bulk": []}
  ],
  "cards": [
    {
      "id": "ABC:ABPerson",
      "bucket": "dupes",
      "title": "Anna Petrova",
      "subtitle": "BCG · Consultant",
      "avatar": "/media/photos/123.jpg",
      "initials": "AP",
      "fields": [
        {"icon": "phone", "text": "+7 900 000-00-01", "sub": "🇷🇺 mobile"},
        {"icon": "email", "text": "anna@example.com"},
        {"icon": "telegram", "text": "@anna", "href": "https://t.me/anna"},
        {"icon": "note", "text": "Met at the conference"},
        {"icon": "clock", "text": "Last chat 2026-09-20"}
      ],
      "flags": [{"tone": "warn", "text": "Same number as Anna P."}],
      "suggest": "delete",
      "reason": "No phone or email"
    }
  ]
}
```

- `icon` set: `phone email telegram whatsapp note clock org link birthday location`.
- `bulk`: actions offered as "Mark the rest of this pile as …".
- `suggest`: the agent's guess. The UI shows it subtly ("Claude suggests: delete") and never auto-applies it.
- Field order: the UI always shows the `clock` field first (it is the fastest signal) and drops a leading "Last talked: " because the row is already labelled "Talked".
- Optional `submit_note` (one line shown above the Send button: what happens next, e.g. "Nothing is deleted yet…"), `submit_label` (button text, default "Send to Claude") and `sent_note` (first line of the "Sent" panel). Use them to say whether sending changes anything.

**Decisions** `decisions/<deck>.json`:
```json
{"kind": "deck", "decisions": {"ABC:ABPerson": "delete"}, "cursor": {"dupes": 12}, "updated": "…"}
```

## Review (`reviews/<name>.json`) — check proposed changes

```json
{
  "name": "polish",
  "title": "Review the changes",
  "subtitle": "Untick anything you disagree with. Nothing changes until you press Apply.",
  "submit_label": "Apply these changes",
  "sections": [
    {"key": "merges", "type": "merge", "title": "Merge duplicates", "hint": "…",
     "items": [{"id": "m1", "default": true, "why": "Same number",
                "survivor": "A", "cards": [{"id": "A", "title": "Ben Okafor", "lines": ["+65 9000 0002"]},
                                            {"id": "B", "title": "Benjamin Okafor", "lines": ["+65 6000 0003"]}]}]},
    {"key": "renames", "type": "edit", "title": "Rename to English",
     "columns": [{"key": "first", "label": "First"}, {"key": "last", "label": "Last"}, {"key": "org", "label": "Company / note"}],
     "items": [{"id": "C", "default": true, "label": "Аня Климова", "sub": "", "why": "",
                "values": {"first": "Anya", "last": "Klimova", "org": ""}}]},
    {"key": "phones", "type": "toggle", "title": "Fix number formats", "collapsed": true, "bulk_toggle": true,
     "items": [{"id": "D|0", "default": true, "label": "Anna", "before": "89000000005", "after": "+7 900 000-00-04"}]},
    {"key": "details", "type": "form", "title": "Fill in the gaps",
     "columns": [{"key": "first", "label": "First"}, {"key": "last", "label": "Last"}, {"key": "note", "label": "Who is this?"}],
     "items": [{"id": "E", "label": "AT", "sub": "+7 900 000-00-06", "values": {}, "allow_delete": true}]}
  ]
}
```

- `merge`: checkbox per group. The user may pick a different survivor by clicking a card.
- `edit`: checkbox + editable inputs, prefilled.
- `toggle`: checkbox per row, plus an optional "toggle all".
- `form`: empty inputs plus an optional Delete checkbox. Skipped when left blank.

**Decisions** `decisions/<review>.json`:
```json
{"kind": "review", "sections": {
  "merges":  {"m1": {"on": true, "survivor": "A"}},
  "renames": {"C":  {"on": true, "values": {"first": "Anya", "last": "Klimova", "org": ""}}},
  "phones":  {"D|0": {"on": false}},
  "details": {"E":  {"values": {"first": "Alex", "last": "T"}, "delete": false}}
}, "updated": "…"}
```
Items missing from decisions fall back to `default`.

## Gallery (`galleries/<name>.json`)

```json
{"name": "photos", "title": "263 photos from Telegram", "subtitle": "Tap any that look wrong.",
 "toggle_action": {"key": "remove", "label": "Remove"},
 "items": [{"id": "ABC:ABPerson", "title": "Ben Okafor", "src": "/media/photos/100000001.jpg", "sub": "@benokafor"}]}
```
Decisions: `{"kind": "gallery", "decisions": {"ABC:ABPerson": "remove"}}`.

## Events and waiting

- The UI calls `POST /api/submit/<name>`. The server writes `events/<ts>-<name>.json` = `{"name", "at", "summary": {...counts}}` and sets that phase's status to `active` in state.json. The log line uses the task's title ("You sent “Keep or delete?”").
- The agent waits with `python3 scripts/cockpit/wait_for.py --workspace W --name <name>`. Run it **in the background** so the agent is re-invoked automatically the moment the user presses Submit, with no "done" message needed in chat. It prints the event JSON and exits 0.

## HTTP API (scripts/cockpit/server.py, stdlib only)

| Method | Path | Does |
|---|---|---|
| GET | `/` | `app/index.html` |
| GET | `/app/<file>` | static UI assets |
| GET | `/api/state` | state.json (or a stub if missing) |
| GET | `/api/deck/<name>` `/api/review/<name>` `/api/gallery/<name>` | the question files |
| GET | `/api/decisions/<name>` | saved answers or `{}` |
| PUT | `/api/decisions/<name>` | autosave answers (whole JSON body) |
| POST | `/api/submit/<name>` | write event, mark phase active, return `{ok:true}` |
| GET | `/media/<path>` | files under W/media |
| GET | `/api/health` | `{ok:true, workspace}` |

Binds to 127.0.0.1 only. Port 8765 by default (next free port if taken). `cockpit.sh start|stop|status|url` manages it as a background daemon.

## Ops (`ops/<name>.json`) — input to `scripts/contacts/apply.js`

```json
{"name": "round1", "ops": [
  {"op": "delete", "id": "X"},
  {"op": "update", "id": "Y", "set": {"first": "Anya", "last": "Klimova", "org": "", "nick": "Аня", "note": "…", "job": ""}, "clean_note": false, "note_append": ""},
  {"op": "merge", "into": "Y", "from": ["Z1", "Z2"]},
  {"op": "phones", "id": "Y", "map": {"89000000005": "+7 900 000-00-04"}, "dedupe": true},
  {"op": "add", "id": "Y", "phones": [{"label": "mobile", "value": "+44…"}], "emails": [], "urls": [{"label": "Telegram", "value": "https://t.me/x"}]},
  {"op": "remove", "id": "Y", "phones": ["+7 929…"], "emails": [], "urls": ["t.me/@id123"], "urls_matching": "ms-outlook://"},
  {"op": "create", "ref": "new1", "set": {"first": "Lena", "last": "Komarova", "org": "", "note": "From Telegram"},
   "phones": [{"label": "mobile", "value": "+44…"}], "urls": [{"label": "Telegram", "value": "https://t.me/lenakom"}]},
  {"op": "photo", "id": "Y", "file": "/abs/path.jpg", "only_if_empty": true}
]}
```

- Order inside a file: merge → update → phones → add/remove → create → photo → delete.
- `update` needs at least one of `set` / `clean_note` / `note_append`; `remove` at least one of `phones` / `emails` / `urls` / `urls_matching` (`_validate.py` checks this).
- `create` needs a stable `ref` (derived from the person, e.g. `tg<userid>`, `wa-<last 10 digits>`; `apply.py` derives one from the op's content when it is missing). Later ops may use the ref as their `id`.
- `apply.py` **resumes** by default: journals for the same ops name tell it which ops already ran OK (`create` by `ref`, `delete` by card id, the rest by exact spec), so it skips those, re-points ops that use an already-created card's ref at its real id, and prints `resuming: N already applied, M to go`. A file whose ops all ran says so and exits 0. `--allow-reapply` ignores the journals and runs everything again (duplicates `create` cards).
- `apply.js --dry-run` prints a human summary and changes nothing.
- Every applied op is appended to the journal as `{"t", "op", "id", "ok", "op_spec", "ref", "before", "after"}` (`op_spec` is what resume matches on; a failed op is journalled with `ok: false` and is retried).

## UI behaviour the agent should know (round 2)
- After Submit the UI returns to the Journey by itself after ~3 s (any click or key cancels).
- `#/<kind>/<name>?edit` reopens a sent task with its answers; the Journey shows "Change my answers" while the phase is `active` and `busy` is null. A re-submit writes a new `events/` file for the same name; `decisions/<name>.json` always holds the latest answers.
- Toggle sections with more than 12 rows (or `collapsed: true`) start folded and always offer Tick all / Untick all.
- Form rows ("Fill in the gaps") are collapsed one-liners by default.
- `phases[].eta_min` on the next phase feeds the journey strip in decks and reviews (`state.py eta <key> <min>`).
- The waiting ETA is computed from how fast `busy.done` changes, so update `busy` with done/total regularly during long work.
