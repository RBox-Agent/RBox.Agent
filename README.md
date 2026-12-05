# RBox.Agent

open source 😎

A one-page news site that pulls public RSS feeds for cybersecurity, AI and cryptography, keeps every story in an archive, and shows each with a short "why it matters" line, a pinned "Top 3 today", and search and filters.

Live sites (same data, two looks):
- The Box Brief: https://files.instinct.com/6e7xhyjifvnu-cyber-ai-and-crypto-news
- Out of the Box Security: https://files.instinct.com/v6fl47j9eqfq-out-of-the-box-security

## What is in this repo

```
site/src/App.tsx         the page (React). Reads the live data and renders it.
site/src/style.css       style additions (this copy is The Box Brief theme)
site/src/main.tsx        entry point
site/src/photos/         header art
scripts/fetch_feeds.py   feed list and RSS/Atom parser
scripts/refresh.py       finds stories not in the archive yet, writes them as JSON
data/snapshot.json       a copy of the site data as of 2026-12-03 (nodes by id)
```

## Important limit

The page imports `@instinct/files` (FileCard, Group, Header, TextLink, useLiveItems and so on). That library belongs to the Instinct Files host, which also provides the data store and hosting. The site builds and runs there. It will not build as a plain Vite or Next.js project without replacing those imports and the data hook. The scripts and the data model work anywhere.

## Data model

The site reads these Collections (ordered lists of Items) live at page load:

| Collection | Contents |
| --- | --- |
| `cyber` | cybersecurity stories |
| `ai` | AI stories |
| `crypto` | cryptography stories (includes Schneier on Security) |
| `top` | the pinned Top 3, nodes `top-1`, `top-2`, `top-3` |
| `tophist` | past Top 3 picks (see below) |
| `meta` | one Item, `meta-updated`, with prop `updated` (ISO time of last refresh) |

### Story Item

Id scheme: `<collection>-<first 10 hex chars of sha1(normalized url)>`, for example `cyber-443d24a584`. The first seed stories use `<collection>-<n>` (for example `ai-1`). Normalized url: query string removed, trailing slash removed, lowercase. The id comes from the URL, so a story is never added twice.

| Prop | Meaning |
| --- | --- |
| `title` | headline |
| `url` | link to the original article |
| `source` | feed name, for example `BleepingComputer` |
| `date` | publish time from the feed (ISO), may be empty |
| `added` | when the refresh added it (ISO). Used for sorting if `date` is missing |
| `summary` | feed excerpt, cleaned, at most about 240 characters |
| `why` | one plain sentence on why it matters, about 110 characters or less, written per story |

### Top 3 Item

Props: `ref` (id of the story it points to), `topic` (`Cybersecurity`, `AI` or `Cryptography`), `title`, `url`, `source`, `date`, `why`, `picked` (YYYY-MM-DD).

### Top 3 history Item

Same props as a Top 3 Item plus `rank` (1 to 3). Id: `th-<picked date>-<rank>`, for example `th-2026-12-03-1`. Each morning, before the Top 3 is replaced, the current three are copied here.

### Page behavior

- Each section sorts newest first and shows 12 at a time, with a "Show older stories (N more)" button.
- Search matches title, source, summary and `why`. Every word must match.
- Filters: topic (All, Cyber, AI, Crypto), source, and date range (24 hours, 7 days, 30 days, any).
- Footer shows "Last updated" from `meta-updated`.

## Daily refresh and Top 3 routine

Runs every day at 8:00 am Pacific. Nothing is rebuilt, only data changes.

1. Export the URLs already in the archive to `scripts/existing_urls.txt`, one per line.
2. Run `python3 refresh.py` from `scripts/`. It fetches all feeds (up to 10 items per feed), skips anything already known, and writes one JSON file per new story into `scripts/new/`, plus `new/meta.json`. It prints a manifest of `<id> <collection>`. It never deletes anything.
3. Write a `why` line for each new story and add it to its JSON.
4. Add each new story to its Collection, one write at a time (parallel writes fail with "live data is busy"). Then update `meta-updated`.
5. Copy the current `top-1..3` into `tophist`, then pick the day's biggest stories (aim for variety across topics) and replace `top-1..3`.
6. If the site is ever republished, check that sharing is still "anyone with the link". Publishing can reset it to private. Data-only writes do not.

The same data goes to every site copy. On the Instinct host the writes use `tools file add-node` and `tools file update-node`.

## Feeds

Cybersecurity: The Hacker News, The Record, BleepingComputer, SecurityWeek, Schneier on Security.
AI: The Verge AI, Ars Technica AI, TechCrunch AI, MIT Technology Review AI, OpenAI News.
Cryptography: Schneier on Security, Cryptography Engineering, IACR ePrint.
The exact URLs are in `scripts/fetch_feeds.py`. Schneier's feed sometimes returns HTTP 429, so retry later. The Record's feed has only about 5 items, which is normal.

## Requirements for the scripts

Python 3 and `requests`.


## License

MIT. Free to use, just credit RickintheBox. See [LICENSE](LICENSE).
