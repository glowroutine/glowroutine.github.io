#!/usr/bin/env python3
"""Builds one Pinterest RSS feed per board from pins/pins-queue.json.
Releases ONE new pin per day starting at "start"; after the list ends it
cycles again with a new tracking tag so every pin link stays unique.
Run daily by .github/workflows/pinterest-feed.yml."""
import json, re, datetime as dt, os
from email.utils import format_datetime
from xml.sax.saxutils import escape as E

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Q = json.load(open(os.path.join(ROOT, "pins", "pins-queue.json"), encoding="utf-8"))
SITE, START = Q["site"], dt.date.fromisoformat(Q["start"])
CYCLE = Q["cycle"]
for _p in CYCLE:
    _p.setdefault("link", SITE + "/" + re.sub(r"^\d+_[a-z]+-", "", _p["image"]).rsplit("-", 1)[0] + ".html")
BYIMG = {p["image"]: p for p in CYCLE}
FIRST = [BYIMG[x] if isinstance(x, str) else x for x in Q["first"]]
KEEP = 30
SEEDS_FILE = os.path.join(ROOT, "pins", "seeds.json")
SEEDS = json.load(open(SEEDS_FILE, encoding="utf-8")) if os.path.exists(SEEDS_FILE) else []

def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def item(k):
    if k < len(FIRST): p, tag = FIRST[k], ""
    else:
        j = k - len(FIRST); p, tag = CYCLE[j % len(CYCLE)], f"-r{j // len(CYCLE) + 1}"
    return p, tag

today = dt.datetime.now(dt.timezone.utc).date()
n = (today - START).days
boards = {p["board"] for p in FIRST + CYCLE}
items = {b: [] for b in boards}
# one permanent starter item per board (Pinterest refuses to connect an empty feed)
for s in SEEDS:
    when = dt.datetime.fromisoformat(s["date"] + "T06:00:00+00:00")
    items.setdefault(s["board"], []).append((when, s, s["link"]))
for k in range(0, n + 1):
    p, tag = item(k)
    code = p["image"].rsplit(".", 1)[0] + tag
    link = f'{p["link"]}?utm_source=pinterest&utm_medium=rss&utm_content={code}'
    when = dt.datetime.combine(START + dt.timedelta(days=k), dt.time(6, 0), dt.timezone.utc)
    items[p["board"]].append((when, p, link))

os.makedirs(os.path.join(ROOT, "pins", "feeds"), exist_ok=True)
for b, its in items.items():
    its = sorted(its, key=lambda t: t[0], reverse=True)[:KEEP]
    out = [f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/">\n<channel>\n'
           f'<title>{E(b)}</title>\n<link>{SITE}/</link>\n<description>{E(b)} pins</description>\n<language>en-us</language>\n']
    for when, p, link in its:
        img = p["image"] if p["image"].startswith("http") else f'{SITE}/pins/{p["image"]}'
        img = E(img)
        out.append(f'<item>\n<title>{E(p["title"])}</title>\n<link>{E(link)}</link>\n<guid isPermaLink="false">{E(link)}</guid>\n'
                   f'<pubDate>{format_datetime(when)}</pubDate>\n<description>{E(p["description"])}</description>\n'
                   f'<enclosure url="{img}" type="image/jpeg" length="0"/>\n<media:content url="{img}" medium="image" type="image/jpeg"/>\n</item>\n')
    out.append('</channel>\n</rss>\n')
    open(os.path.join(ROOT, "pins", "feeds", slug(b) + ".xml"), "w", encoding="utf-8").write("".join(out))
print("published up to index", n, "->", {b: len(v) for b, v in items.items()})
