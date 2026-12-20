
## Primary news pages (GitHub Pages)

The primary pages are the self-refreshing GitHub Pages versions:

- The Box Brief: https://rbox-agent.github.io/RBox.Agent/
- Out of the Box Security: https://rbox-agent.github.io/RBox.Agent/security/

The original Instinct-hosted pages remain available as fallbacks:

- The Box Brief fallback: https://files.instinct.com/6e7xhyjifvnu-cyber-ai-and-crypto-news
- Out of the Box Security fallback: https://files.instinct.com/v6fl47j9eqfq-out-of-the-box-security

A scheduled GitHub Actions workflow and manual dispatch run `scripts/autorefresh.py` (stdlib only, no dependencies). Each run fetches the feeds, appends new stories to `data/archive.json` (append-only, deduped by URL), writes the day's additions to `data/history/YYYY-MM-DD.json`, rotates the Top 3 (yesterday's picks move into the history list), rebuilds `docs/`, commits the data with the RBox-Agent noreply identity, and deploys to Pages.

New RSS items use the feed's first summary sentence as the why line when it fits; imported records keep their existing concise why text or a cleaned-up version. The active Top 3 uses the newest story per topic rather than an editor's pick. Nothing is ever deleted from the archive.
