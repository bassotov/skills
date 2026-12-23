# Where you are running

Written for a computer with a terminal. In a chat app or a cloud session three things differ: where the files go, what you can reach, and how the page gets to them. Find out before the interview, so nobody tells you about their year for ten minutes and then hears it cannot be built. Copy `$S/examples/theo` to a folder you can write to, run `python3 $S/scripts/build.py <the copy>`, and read what it says it could not get.

| | Their own computer | A chat app with a sandbox (Claude, ChatGPT) | A cloud session on a repository |
|---|---|---|---|
| `$W` | `~/Wrapped/<year>` | A folder of your own in the sandbox | A folder outside the repository |
| Their exports | A path is enough | They attach them. Large ones (Apple Health) often do not fit: screenshots, or their own computer | They attach them |
| Hand over | Open `site/index.html` | Give them `index.html` to download, and show it if you can show HTML | The same. Never commit or push their data |
| Afterwards | `$W` stays | It is wiped. Pack `$W` without `.cache` into a zip and tell them to keep it: next year starts from it | It is wiped. The same |

A preview or an artifact is fine while only they can see it. Making it public is publishing, and needs their yes.

## What cannot be reached

- **This skill itself:** you can read it on GitHub but not download it. Then work as in `chat.md`. If they want pictures of their own (`own.js`) or every share image, they can attach `https://github.com/bassotov/skills/releases/latest/download/wrapped.zip`: it builds without any network.
- **Google Fonts and jsDelivr:** the build then takes the same typefaces and logos from the npm registry by itself. If that is closed too, it says so, the page uses the system's letters, and `uncut` still works, because it comes with the skill. Tell them before they choose a look, and name the setting that opens the network if their app has one.
- **github.com, for their contributions:** a screenshot of the calendar on their profile.
- **Nothing at all:** the interview, the storyboard and the page still work.

## Without a browser

`shoot.py` looks for Chrome, Edge, Brave, Chromium and Playwright's Chromium. If it finds none:

1. **You have a browser tool:** open `site/index.html?still&check` at 1100, 390 and 320 px wide, light and dark. Whatever does not fit is listed in the element `#check`. For the images open the page at these sizes and take the window: `?card=og` 864×454, `?card=poster` 864×1080, `?card=title`, `?card=1`, `?card=2`… 432×540, at the largest scale you have.
2. **You can only show files:** send them the page and ask what they see on a computer and on a phone. Say plainly that you have not seen it yourself.
3. **Neither:** hand over the page, say that the share images are missing, and that `python3 shoot.py share` makes them on any computer with Chrome. Do not draw imitations of them.

Do not install a browser on their computer without asking.

## Without Python

On Windows it can be `py -3`. A Mac that never had it offers Apple's command line tools the first time `python3` or `git` runs: say what that window is before it appears, and that it takes a few minutes. If you cannot run code at all, `chat.md` is the way. Do not write a page by hand and call it this one.

## Without a question tool

Ask in one numbered message with lettered choices, and show how short an answer can be: "1 a c, 2 b, 3 a, 4 b".
