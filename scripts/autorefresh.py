#!/usr/bin/env python3
"""Daily self-refresh for the RBox.Agent news sites.

Fetches the public RSS/Atom feeds, appends new stories to data/archive.json
(append-only, deduped by normalized URL), writes a dated daily-history file,
rotates the Top 3 (yesterday's picks move into tophist), and renders the two
static pages (The Box Brief and Out of the Box Security) into docs/ for
GitHub Pages.

Stdlib only. Safe to re-run: nothing is ever deleted.
"""
import hashlib, html, json, os, re, shutil, sys, time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")

try:
    from zoneinfo import ZoneInfo
    PT = ZoneInfo("America/Los_Angeles")
except Exception:
    PT = timezone(timedelta(hours=-8))

FEEDS = {
    "Cybersecurity": [
        ("The Hacker News", "https://feeds.feedburner.com/TheHackersNews"),
        ("The Record", "https://therecord.media/feed"),
        ("BleepingComputer", "https://www.bleepingcomputer.com/feed/"),
        ("SecurityWeek", "https://www.securityweek.com/feed/"),
        ("Schneier on Security", "https://www.schneier.com/feed/"),
    ],
    "AI": [
        ("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
        ("Ars Technica AI", "https://arstechnica.com/ai/feed/"),
        ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
        ("MIT Technology Review AI", "https://www.technologyreview.com/topic/artificial-intelligence/feed/"),
        ("OpenAI News", "https://openai.com/news/rss.xml"),
    ],
    "Cryptography": [
        ("Schneier on Security", "https://www.schneier.com/feed/"),
        ("Cryptography Engineering", "https://blog.cryptographyengineering.com/feed/"),
        ("IACR ePrint", "https://eprint.iacr.org/rss/rss.xml"),
    ],
}
COLL = {"Cybersecurity": "cyber", "AI": "ai", "Cryptography": "crypto"}
TOPIC = {"cyber": "Cybersecurity", "ai": "AI", "crypto": "Cryptography"}
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
      "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"}

def clean(t):
    if not t: return ""
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"&nbsp;?", " ", t)
    return re.sub(r"\s+", " ", t).strip()

def parse_dt(s):
    if not s: return None
    s = s.strip()
    try: return parsedate_to_datetime(s).isoformat()
    except Exception: pass
    try: return datetime.fromisoformat(s.replace("Z", "+00:00")).isoformat()
    except Exception: pass
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s[:10] if fmt == "%Y-%m-%d" else s[:19], fmt).replace(tzinfo=timezone.utc).isoformat()
        except Exception: pass
    return None

def fetch(url, tries=2):
    last = None
    for i in range(tries):
        try:
            req = Request(url, headers=UA)
            with urlopen(req, timeout=25) as r:
                return r.read()
        except Exception as e:
            last = e
            if i + 1 < tries: time.sleep(5)
    raise last

ATOM = "{http://www.w3.org/2005/Atom}"

def parse_feed(content, source, per_feed=10):
    root = ET.fromstring(content)
    items = []
    for it in root.iter("item"):
        title = clean(it.findtext("title"))
        link = it.findtext("link") or ""
        desc = clean(it.findtext("description"))[:220]
        dt = parse_dt(it.findtext("pubDate") or it.findtext("date") or it.findtext("{http://purl.org/dc/elements/1.1/}date"))
        if title and link:
            items.append({"title": title, "url": link.strip(), "summary": desc, "date": dt, "source": source})
    ns = {"a": "http://www.w3.org/2005/Atom"}
    for entry in root.iter(ATOM + "entry"):
        title = clean(entry.findtext("a:title", namespaces=ns))
        link = ""
        for l in entry.findall("a:link", ns):
            if l.get("rel") in (None, "alternate"):
                link = l.get("href", ""); break
        if not link:
            l = entry.find("a:link", ns)
            link = l.get("href", "") if l is not None else ""
        desc = clean(entry.findtext("a:summary", namespaces=ns) or entry.findtext("a:content", namespaces=ns))[:220]
        dt = parse_dt(entry.findtext("a:published", namespaces=ns) or entry.findtext("a:updated", namespaces=ns))
        if title and link:
            items.append({"title": title, "url": link.strip(), "summary": desc, "date": dt, "source": source})
    return items[:per_feed]

def norm(u): return u.split("?")[0].rstrip("/").lower()

def summ(s):
    s = html.unescape(s or "").strip()
    s = re.sub(r"\s*\[\.\.\.\]\s*$", "", s)
    if len(s) > 240:
        s = s[:240]; s = s[:s.rfind(" ")].rstrip(" ,;:") + "..."
    return s

def auto_why(summary):
    """Mechanical why line: the lead sentence of the feed summary, ~110 chars.
    Returns (why, rest) where rest is the remainder of the summary, so the
    page never shows the same sentence twice."""
    s = (summary or "").strip()
    if not s: return "", ""
    m = re.split(r"(?<=[.!?])\s+", s, maxsplit=1)
    w, rest = m[0].strip(), (m[1].strip() if len(m) > 1 else "")
    if len(w) > 110:
        return "", s  # lead sentence too long to lead with; show summary only
    return w, rest

def load_archive():
    path = os.path.join(DATA, "archive.json")
    if os.path.exists(path):
        with open(path) as f: return json.load(f)
    # Bootstrap from the Dec 3 snapshot in this repo.
    snap = os.path.join(DATA, "snapshot.json")
    arch = {"items": {}, "order": {"cyber": [], "ai": [], "crypto": []}, "top": [], "tophist": [], "meta": {}}
    if os.path.exists(snap):
        with open(snap) as f: nodes = json.load(f)["nodes"]
        for coll in ("cyber", "ai", "crypto", "top", "tophist"):
            node = nodes.get(coll)
            if not node: continue
            for cid in node.get("children", []):
                child = nodes.get(cid)
                if not child: continue
                props = dict(child.get("props", {}))
                if coll in ("cyber", "ai", "crypto"):
                    arch["items"][cid] = props
                    arch["order"][coll].append(cid)
                else:
                    props["id"] = cid
                    arch[coll].append(props)
        meta = nodes.get("meta-updated", {}).get("props", {})
        arch["meta"]["updated"] = meta.get("updated", "")
    return arch

def save_archive(arch):
    tmp = os.path.join(DATA, "archive.json.tmp")
    with open(tmp, "w") as f:
        json.dump(arch, f, ensure_ascii=False, indent=1, sort_keys=False)
    os.replace(tmp, os.path.join(DATA, "archive.json"))

def main():
    now = datetime.now(timezone.utc)
    today_pt = now.astimezone(PT).strftime("%Y-%m-%d")
    arch = load_archive()
    existing = {norm(p["url"]) for p in arch["items"].values() if p.get("url")}

    new_items = []
    for section, feeds in FEEDS.items():
        coll = COLL[section]
        for source, url in feeds:
            try:
                items = parse_feed(fetch(url), source)
                print(f"OK  {source}: {len(items)}", file=sys.stderr)
            except Exception as e:
                print(f"ERR {source}: {e}", file=sys.stderr)
                continue
            for it in items:
                k = norm(it["url"])
                if not k or k in existing: continue
                existing.add(k)
                nid = f"{coll}-{hashlib.sha1(k.encode()).hexdigest()[:10]}"
                props = {"title": html.unescape(it["title"]), "url": it["url"], "source": it["source"],
                         "date": it["date"] or "", "added": now.isoformat(), "summary": summ(it["summary"])}
                w, rest = auto_why(props["summary"])
                props["why"] = w
                if rest: props["summary"] = rest
                arch["items"][nid] = props
                arch["order"][coll].append(nid)
                new_items.append({"id": nid, "collection": coll, "props": props})

    # Daily history file: which stories arrived today (append-only log).
    if new_items:
        os.makedirs(os.path.join(DATA, "history"), exist_ok=True)
        hpath = os.path.join(DATA, "history", f"{today_pt}.json")
        hist = {"date": today_pt, "added": []}
        if os.path.exists(hpath):
            with open(hpath) as f: hist = json.load(f)
        have = {h["id"] for h in hist["added"]}
        hist["added"] += [n for n in new_items if n["id"] not in have]
        with open(hpath, "w") as f:
            json.dump(hist, f, ensure_ascii=False, indent=1)

    # Top 3 rotation: archive yesterday's picks, pick today's (newest per topic).
    picked_today = arch["top"] and arch["top"][0].get("picked") == today_pt
    if arch["top"] and not picked_today:
        have = {t["id"] for t in arch["tophist"]}
        for rank, t in enumerate(arch["top"], 1):
            hid = f"th-{t.get('picked', today_pt)}-{rank}"
            if hid in have: continue
            rec = dict(t); rec["rank"] = rank; rec["id"] = hid
            arch["tophist"].append(rec)
    if not picked_today:
        newtop = []
        for coll in ("cyber", "ai", "crypto"):
            cands = [arch["items"][i] for i in arch["order"][coll] if i in arch["items"]]
            cands.sort(key=lambda p: p.get("date") or p.get("added") or "", reverse=True)
            if not cands: continue
            p = cands[0]
            nid = next(i for i in arch["order"][coll] if arch["items"][i] is p)
            newtop.append({"ref": nid, "topic": TOPIC[coll], "title": p["title"], "url": p["url"],
                           "source": p["source"], "date": p.get("date", ""), "why": p.get("why", ""),
                           "picked": today_pt, "id": f"top-{len(newtop)+1}"})
        if newtop:
            arch["top"] = newtop
    arch["meta"]["updated"] = now.isoformat()
    save_archive(arch)

    # Render the static site.
    if os.path.exists(DOCS): shutil.rmtree(DOCS)
    os.makedirs(os.path.join(DOCS, "security"))
    def emit(coll):
        out = []
        for i in arch["order"][coll]:
            if i in arch["items"]:
                out.append(dict(arch["items"][i], id=i))
        return out
    news = {"cyber": emit("cyber"), "ai": emit("ai"), "crypto": emit("crypto"),
            "top": arch["top"], "tophist": arch["tophist"]}
    # Out of the Box Security carries security and cryptography only (no AI feed).
    security = dict(news, ai=[], securityOnly=True,
                    top=[t for t in news["top"] if t.get("topic") != "AI"],
                    tophist=[t for t in news["tophist"] if t.get("topic") != "AI"])
    total = sum(len(news[c]) for c in ("cyber", "ai", "crypto"))
    sec_total = sum(len(security[c]) for c in ("cyber", "crypto"))
    stamp = now.astimezone(PT).strftime("%Y-%m-%d %H:%M PT")
    for sub in ("", "security"):
        tgt = os.path.join(DOCS, sub) if sub else DOCS
        with open(os.path.join(tgt, "news.js"), "w") as f:
            f.write("window.NEWS=" + json.dumps(security if sub else news, ensure_ascii=False) + ";\n")
    assets = os.path.join(ROOT, "assets")
    shutil.copy(os.path.join(assets, "app.js"), os.path.join(DOCS, "app.js"))
    shutil.copy(os.path.join(assets, "boxbrief.css"), os.path.join(DOCS, "style.css"))
    shutil.copy(os.path.join(assets, "header.jpg"), os.path.join(DOCS, "header.jpg"))
    shutil.copy(os.path.join(assets, "app.js"), os.path.join(DOCS, "security", "app.js"))
    shutil.copy(os.path.join(assets, "security.css"), os.path.join(DOCS, "security", "style.css"))
    shutil.copy(os.path.join(assets, "header.jpg"), os.path.join(DOCS, "security", "header.jpg"))

    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>{title}</title><meta name="description" content="{desc}">'
            '<link rel="stylesheet" href="style.css"></head><body><div class="wrap">\n'
            '<h1>{title}</h1><p class="intro">{desc}</p><p class="fact">{total} stories</p>'
            '<p class="sitelink">Also: <a href="{other_href}">{other}</a></p>\n'
            '<img class="art" src="header.jpg" alt="Illustration of a lattice grid, a shield and circuit traces">'
            '<p class="cap">Illustrative artwork.</p>\n'
            '<div id="app"></div><p class="closing">Last updated {stamp} - refreshed daily by automation. '
            'MIT licensed, free to use, just credit RickintheBox.</p></div>'
            '<script src="news.js"></script><script src="app.js"></script></body></html>')
    with open(os.path.join(DOCS, "index.html"), "w") as f:
        f.write(page.format(title="The Box Brief",
                            desc="A daily cybersecurity, AI and crypto digest. Every story comes with the why.",
                            total=total, stamp=stamp,
                            other_href="security/index.html", other="Out of the Box Security"))
    with open(os.path.join(DOCS, "security", "index.html"), "w") as f:
        f.write(page.format(title="Out of the Box Security",
                            desc="What changed in security and cryptography today. Every story comes with the why.",
                            total=sec_total, stamp=stamp,
                            other_href="../index.html", other="The Box Brief"))

    print(f"NEW {len(new_items)} stories, archive total {total}, top picked {arch['top'][0]['picked'] if arch['top'] else 'none'}")

if __name__ == "__main__":
    main()
