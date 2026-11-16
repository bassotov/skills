# skills

Agent skills for Claude Code (and other agents that read `SKILL.md`). Each folder is one self-contained skill.

| Skill | What it does |
|---|---|
| [contacts-cleanup](contacts-cleanup/) | Guided cleanup of your phone contacts: backup, Tinder-style keep/delete, merges, English names, +international numbers, Telegram links and photos, then a security close-out. |

## Install

```bash
git clone https://github.com/bassotov/skills.git
mkdir -p ~/.claude/skills
ln -s "$PWD/skills/contacts-cleanup" ~/.claude/skills/contacts-cleanup
```

Then in Claude Code: `/contacts-cleanup`, or just say "help me clean up my contacts".
