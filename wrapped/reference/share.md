# Sharing it

## 1. Read it as a stranger

Before anything is public, go through the page with them once, out loud:

- **Other people:** names, faces, relationships. Did they say yes?
- **Work:** clients, revenue, hours, anything under an NDA or a policy.
- **Health and money:** still fine when a future employer reads it?
- **Where and when:** a home, a daily route, a trip that is still going on.
- **Numbers:** what is approximate has its `~`, and nothing is there that they could not back up.

What they said must stay off in the interview is off. `"noindex": true` keeps the page out of search engines, but anybody with the link can still open it.

## 2. Put it somewhere

The page is one file, `site/index.html`, with `og.jpg` beside it. It opens from a disk, a mail or any host. Ask which they already have. Publish **only after a clear yes**, with their account, from the `site` folder and never from `$W`, which holds their raw data.

| They have | Do |
|---|---|
| A website | Copy the two files into its static folder, e.g. `public/wrapped/2026/` |
| Vercel | `npx vercel deploy $W/site --prod` |
| Cloudflare | `npx wrangler pages deploy $W/site --project-name <name>` |
| GitHub | A repository with the two files, then Settings → Pages |
| None, and no wish to have one | app.netlify.com/drop: they drag the `site` folder onto the page |
| No wish for a page | Only the images in `share/` |

Then set `"url"` to the real address, `build.py`, `shoot.py share`, and upload again. Open the address in a private window, and check that `<url>/og.jpg` loads: X and LinkedIn need it for the preview. If an old preview sticks on LinkedIn, their Post Inspector (linkedin.com/post-inspector) reads the page again.

## 3. The images

| File | Size | For |
|---|---|---|
| `site/og.jpg` | 1200×630 | Shown by itself when the link is posted |
| `share/poster.png` | 1080×1350 | One picture that says it all |
| `share/00-title.png`, `01-…` | 1080×1350 | A card per tile. X takes four in a post |
| `share/carousel.pdf` | 4:5 pages | LinkedIn: add it as a document and it becomes a carousel |

`"share": {"og": [1], "poster": [1, 5, 6, 9], "dark": true}` picks the tiles by their place on the board. What you pick gets smaller to fit, and if it still does not, `share` says which tile is missing. For `og` take one wide tile or two flat ones, or one tall one, which then stands beside the title. Look at each before they post it.

## 4. The post

Only if they want one. Write it in their voice, from their words in the interview, and never post it for them.

- Open with the most surprising number or the turning point, not with "Excited to share my 2026 Wrapped".
- Then the story behind one tile. One. The page has the rest.
- **X:** short, the best four cards or the poster. Links in a post can cost reach, so many put the address in a reply.
- **LinkedIn:** the carousel, a first line that works before "see more", and what they learned if they learned something.
- Two versions to choose from, no hashtags unless they use them.
