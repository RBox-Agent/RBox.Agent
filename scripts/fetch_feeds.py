import json, re, sys
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
import requests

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

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
      "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"}

def clean(t):
    if not t: return ""
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"&nbsp;?", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t

def parse_dt(s):
    if not s: return None
    s = s.strip()
    try:
        return parsedate_to_datetime(s).isoformat()
    except Exception:
        pass
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).isoformat()
    except Exception:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s[:10] if fmt=="%Y-%m-%d" else s[:19], fmt).replace(tzinfo=timezone.utc).isoformat()
        except Exception:
            pass
    return None

def fetch(url):
    r = requests.get(url, headers=UA, timeout=20)
    r.raise_for_status()
    return r.content

ATOM = "{http://www.w3.org/2005/Atom}"

def gettext(elem, path):
    if elem is None: return None
    return elem.findtext(path)

def parse_feed(content, source, per_feed=8):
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

def main():
    out = {}
    errors = []
    for section, feeds in FEEDS.items():
        seen = set()
        section_items = []
        for source, url in feeds:
            try:
                items = parse_feed(fetch(url), source)
                for it in items:
                    key = it["url"].split("?")[0].rstrip("/").lower()
                    if key in seen: continue
                    seen.add(key)
                    section_items.append(it)
                print(f"OK  {source}: {len(items)} items", file=sys.stderr)
            except Exception as e:
                errors.append(f"{source}: {e}")
                print(f"ERR {source}: {e}", file=sys.stderr)
        section_items.sort(key=lambda x: x["date"] or "", reverse=True)
        out[section] = section_items[:12]
    data = {"generated_at": datetime.now(timezone.utc).isoformat(), "sections": out}
    with open("items.json", "w") as f:
        json.dump(data, f, indent=1)
    print("---")
    for sec, items in out.items():
        print(f"{sec}: {len(items)} items")
        for it in items[:2]:
            print(f"  - [{it['source']}] {it['title'][:75]} ({it['date']})")
    if errors:
        print("FAILED:", errors)

if __name__ == "__main__":
    main()
