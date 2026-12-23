# skills

Agent skills for Claude Code (and other agents that read `SKILL.md`). Each folder is one self-contained skill.

| Skill | What it does |
|---|---|
| [design-capture](design-capture/) | Paste a URL, learn how it was made: the page taken apart layer by layer, its real fonts, spacing and motion, then a DESIGN.md so your agent can use the same techniques with your brand. |
| [contacts-cleanup](contacts-cleanup/) | Guided cleanup of your phone contacts: backup, Tinder-style keep/delete, merges, English names, +international numbers, Telegram links and photos, then a security close-out. |
| [wrapped](wrapped/) | Your year as a page you'd be happy to post: an interview, your real numbers (GitHub, Spotify, Strava, Health, books, screenshots), 19 ways to draw them or your own, and share images for X and LinkedIn. |

## Install

Take only the ones you want.

**Claude Code**

```
/plugin install design-capture --marketplace bassotov/skills
/plugin install wrapped --marketplace bassotov/skills
/plugin install contacts-cleanup --marketplace bassotov/skills
```

**Claude app and claude.ai:** Plugins (or Customize → Plugins) → Add → Add marketplace → `bassotov/skills`. `contacts-cleanup` works on your Mac's address book, so it needs Claude Code or another agent on that Mac.

**Codex, Cursor and [others](https://github.com/vercel-labs/skills/blob/main/docs/agents.md)**

```bash
npx skills add bassotov/skills --skill design-capture -g
npx skills add bassotov/skills --skill wrapped -g
npx skills add bassotov/skills --skill contacts-cleanup -g
```

**By hand**

```bash
git clone https://github.com/bassotov/skills.git
mkdir -p ~/.claude/skills
ln -s "$PWD/skills/design-capture" ~/.claude/skills/design-capture
ln -s "$PWD/skills/contacts-cleanup" ~/.claude/skills/contacts-cleanup
ln -s "$PWD/skills/wrapped" ~/.claude/skills/wrapped
```

Then paste a URL and ask "how did they make this?", or say "help me clean up my contacts" or "make my wrapped". To try `wrapped` without installing it, paste the prompt from [barbash.in/wrapped-skill](https://barbash.in/wrapped-skill).
