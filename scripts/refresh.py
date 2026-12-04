# Usage: python3 refresh.py   (run from scripts/; needs existing_urls.txt, one URL per line)
# Writes new item props to new/<id>.json, meta props to new/meta.json,
# and prints "<id> <collection>" manifest lines. Archive-only: never removes anything.
import json, os, re, html, hashlib, shutil, sys
from datetime import datetime, timezone
import fetch_feeds as ff

COLL = {"Cybersecurity": "cyber", "AI": "ai", "Cryptography": "crypto"}
def norm(u): return u.split("?")[0].rstrip("/").lower()
existing = set(norm(l.strip()) for l in open("existing_urls.txt") if l.strip())
def summ(s):
    s = html.unescape(s or "").strip()
    s = re.sub(r"\s*\[\.\.\.\]\s*$", "", s)
    if len(s) > 240:
        s = s[:240]; s = s[:s.rfind(" ")].rstrip(" ,;:") + "..."
    return s
now = datetime.now(timezone.utc).isoformat()
shutil.rmtree("new", ignore_errors=True); os.makedirs("new")
manifest = []; seen = set()
for section, feeds in ff.FEEDS.items():
    coll = COLL[section]; items = []
    for source, url in feeds:
        try: items += ff.parse_feed(ff.fetch(url), source, per_feed=10)
        except Exception as e: print("ERR", source, e, flush=True, file=sys.stderr)
    for it in items:
        k = norm(it["url"])
        if k in existing or k in seen: continue
        seen.add(k)
        nid = f"{coll}-{hashlib.sha1(k.encode()).hexdigest()[:10]}"
        json.dump({"title": html.unescape(it["title"]), "url": it["url"], "source": it["source"],
                   "date": it["date"] or "", "added": now, "summary": summ(it["summary"])},
                  open(f"new/{nid}.json", "w"), ensure_ascii=False)
        manifest.append(f"{nid} {coll}")
json.dump({"updated": now}, open("new/meta.json", "w"))
print("\n".join(manifest)); print("NEW_COUNT", len(manifest), file=sys.stderr)
