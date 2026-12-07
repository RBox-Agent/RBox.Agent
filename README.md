
## Self-refreshing static copies (GitHub Pages)

The same data also publishes as two plain static sites that refresh themselves with no one involved:

- The Box Brief: https://rbox-agent.github.io/RBox.Agent/
- Out of the Box Security: https://rbox-agent.github.io/RBox.Agent/security/

A scheduled GitHub Actions workflow (`.github/workflows/refresh.yml`, daily at 8:20 am Pacific, plus manual dispatch) runs `scripts/autorefresh.py` (stdlib only, no dependencies). Each run fetches the feeds, appends new stories to `data/archive.json` (append-only, deduped by URL), writes the day's additions to `data/history/YYYY-MM-DD.json`, rotates the Top 3 (yesterday's picks move into the history list), rebuilds `docs/`, commits the data with the RBox-Agent noreply identity, and deploys to Pages.

Two honest differences from the Instinct-hosted originals: the "why it matters" line on the static copies is derived mechanically from the feed summary (the originals have hand-written lines), and the daily Top 3 is the newest story per topic rather than an editor's pick. Nothing is ever deleted from the archive.
