# Rolling back a cleanup

`$S` = the skill folder, `$W` = the workspace, `$PY` = `$W/.venv/bin/python` (as in SKILL.md). Run the commands below from anywhere.

Two safety nets exist, and you can use them separately or together.

## 1. The backup (`backup/contacts-<ts>.vcf`)

A full vCard of every contact, photos included, written by `backup.py` before anything changes (the JSON next to it is the same data in the engine's own format).

- **Restore deleted cards:** double-click the `.vcf` (or Contacts > File > Import). Contacts re-adds the cards in the file.
  It does **not** undo edits made to cards that still exist, and if you import the whole file Contacts may ask about duplicates -
  keep your existing cards and only add the missing ones ("Review Duplicates").
- **Restore only some cards** (usually just the ones that were deleted) so nothing gets imported twice:
  ```
  $PY $S/scripts/contacts/vcf_extract.py --vcf $W/backup/contacts-<ts>.vcf --out $W/restore.vcf --journal $W/journal/<ts>-<name>.jsonl     # every card that journal deleted
  $PY $S/scripts/contacts/vcf_extract.py --vcf $W/backup/contacts-<ts>.vcf --out $W/restore.vcf --ids "<ID1>,<ID2>"                     # specific cards
  ```
  then double-click `restore.vcf` (macOS shows a confirmation dialog that needs a click).
- **Restore without any dialog:** `$PY $S/scripts/contacts/restore_cards.py --workspace $W --journal $W/journal/<ts>-<name>.jsonl --apply` re-creates the deleted cards straight from the
  backup (names, company, note, birthday, phones/emails/links with labels, photo). They get new ids, and postal addresses are not restored by this path -
  use the vcf if you need those.

## 2. The journal (`journal/<ts>-<name>.jsonl`)

`apply.py` records every applied op with the card's state before and after. `undo.py` turns that into a reverse ops file:

```
$PY $S/scripts/contacts/undo.py --workspace $W --journal $W/journal/<ts>-<name>.jsonl            # writes ops/undo-<...>.json and prints what it would do
$PY $S/scripts/contacts/apply.py --workspace $W --ops $W/ops/undo-<...>.json --dry-run          # preview
$PY $S/scripts/contacts/undo.py --workspace $W --journal $W/journal/<ts>-<name>.jsonl --apply  # do it
```

| What the apply did | Undo |
|---|---|
| rename / field update (`update`) | fields restored |
| `phones`, `add`, `remove` | the card's phones / emails / links restored exactly (labels included) |
| `merge` | the survivor goes back to its pre-merge fields, phones, emails and links; the donors were deleted, so bring them back from the vcf (undo.py writes `journal/<name>-deleted.vcf` with just those cards when a backup exists) |
| `create` | the created card is deleted |
| `delete` | not undoable from the journal - use the vcf (above) |
| `photo` | not undone (to remove a photo, clear it in Contacts) |

Not reversed after a merge: addresses and birthdays that were copied onto the survivor.

Typical full rollback of a polish run: `undo.py --apply` (restores survivors and edited cards), then import `journal/<name>-deleted.vcf` (brings back the merged-away and deleted cards).

## iCloud sync

After any apply or restore, iCloud can take a few minutes to push changes to your phone and other devices.
https://www.icloud.com/contacts shows what the server actually holds - check it there if a device looks out of date.
