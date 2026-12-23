# Where the numbers are

Quickest way first. Prefer what they can do in a minute on their phone to an export that arrives next week. Menus move: when one is not where this says, search for the current steps instead of sending them in circles.

**The rule for screenshots:** printed values are exact. Values read off a line or a bar are `"exact": false`, rounded to what the scale can carry. For a `climb`, a dozen points off the line are enough.

| Service | A minute | Everything | Turns into |
|---|---|---|---|
| **GitHub** | `github.py <name>`, no login | same | `calendar` |
| **Spotify** | Wrapped screenshots: minutes, top artist, top % | Account → Privacy → Download your data. "Account data" comes in days and covers a year, "Extended streaming history" takes up to a month. `count.py …json --date ts` (or `endTime`) `--by artist --sum minutes` | `crowd`, `record`, `list`, `clock` |
| **Apple Music** | Replay (replay.music.apple.com) | privacy.apple.com | `record`, `list` |
| **Last.fm** | The yearly report on their profile | | `list`, `clock` |
| **Strava** | Year in Sport, or Training Log | Settings → My Account → Download or Delete Your Account → request the archive. `activities.csv`: `--date "Activity Date" --by "Activity Type" [--sum Distance]` | `blocks`, `bars`, `before_after` |
| **Apple Health** | Fitness or Health screenshots | Health app → their picture → Export All Health Data. `health.py export.zip` | `blocks`, `days`, `bars` |
| **WHOOP, Oura, Garmin, Fitbit** | The year in review or trends in the app | Data export in the account settings, then `count.py` | `years`, `blocks`, `climb` |
| **Goodreads, StoryGraph** | The year in books | Goodreads: My Books → Import and export. `--date "Date Read"`. Titles, authors and pages are in the same file | `shelf`, `stacks` |
| **Letterboxd** | The year page | Settings → Data → Export. `diary.csv`: `--date "Watched Date"` | `things`, `list` |
| **Netflix** | | Account → viewing activity → Download all. `--date Date` | `days`, `list` |
| **Duolingo** | The Year in Review | | `streak` |
| **LinkedIn** | Analytics on their own profile: impressions, past 365 days | Export on the same page | `climb`, `list` |
| **X** | Follower count now and in an old screenshot; views of the best posts | X Premium analytics | `things` with `from`, `list` |
| **YouTube, Instagram, TikTok, Substack, beehiiv** | The dashboard, set to this year | Its CSV export, then `count.py` | `climb`, `things`, `list` |
| **App Store, Stripe, RevenueCat, Polar** | The dashboard, set to this year | CSV | `versus`, `climb` |
| **Chess.com, Lichess, Steam** | The yearly recap | | `climb`, `blocks` |
| **Calendar, photos, notes** | Count with them: trips, dinners, flights, concerts | An `.ics` or a list of dates | `stamps`, `days`, `things` |
| **Memory** | "About how many?" | | anything, with `"exact": false` |

You may have connections to some of these already (a calendar, a mailbox, an analytics tool). Ask before you use one, and take only the counts you need. Booking confirmations and receipts are a good way to find flights, nights and concerts, if they say yes.

Do not ask for passwords or cookies, and do not log in for them.

## `count.py` in practice

Run it with only the file first: it prints the columns and three rows. Then name the date column. If it says a date can be read two ways, ask them or look for a day over 12. Read its notes: they say what it left out and how it read an unclear number. Then check the total against something they know. When it is off, the usual reasons are time zones, duplicates, miles for kilometres, or rows that are not what they seem (podcasts among the music, a 30-second skip that counts as a play): `--where COLUMN=TEXT` keeps only some rows.

## Making numbers more interesting

- **Per what?** 412 km is a number. London to Edinburgh is a picture. Check the distance before you say it.
- **When?** The best month, the first time, the longest gap.
- **Next to what?** Hours and money, books and films, last year and this one.
- **Who?** People make a board warm. Ask before a name goes on it.
