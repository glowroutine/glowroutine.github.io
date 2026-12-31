#!/usr/bin/env python3
"""Builds one Pinterest RSS feed per board (pins/feeds/<board>.xml).
v3 (Dec 2026): several pins per day.
 - pins/new-pins.json: TikTok-style real-photo pins (images in pins/gen/,
   rendered by pins/render_pins.py).
 - pins/pins-queue.json: the older real-photo pins (images in pins/).
Every day the feed releases PER_DAY pins (see SCHEDULE). Fresh pins first;
when all are used it cycles through everything again with a -rN tag so every
pin link stays unique. Run daily by .github/workflows/pinterest-feed.yml."""
import json, re, datetime as dt, os
from email.utils import format_datetime
from xml.sax.saxutils import escape as E

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PINS = os.path.join(ROOT, "pins")
# (first day, pins per day). The Pinterest bulk CSV adds 1 more pin/day until 2026-12-30.
SCHEDULE = [("2026-12-06", 2), ("2026-12-31", 3)]
KEEP = 40  # newest items kept in each board feed

Q = json.load(open(os.path.join(PINS, "pins-queue.json"), encoding="utf-8"))
SITE = Q["site"]
OLD = Q["cycle"]
for _p in OLD:
    _p.setdefault("link", SITE + "/" + re.sub(r"^\d+_[a-z]+-", "", _p["image"]).rsplit("-", 1)[0] + ".html")
BYIMG = {p["image"]: p for p in OLD}
OLD_FIRST = [BYIMG[x] if isinstance(x, str) else x for x in Q["first"]]
NEW = json.load(open(os.path.join(PINS, "new-pins.json"), encoding="utf-8"))["pins"]
for _p in NEW:
    _p["image"] = "gen/" + _p["image"] if not _p["image"].startswith("gen/") else _p["image"]

# Seasonal / gift-guide pins: pulled out of the normal order and released as the
# first pin of the day (one per day) from their start date, never cycled again.
SEASONAL_PAGES = {  # page slug -> first day it may be released
    "gifts-for-renters-small-apartments": "2026-12-07", "beauty-self-care-gifts-for-her": "2026-12-07",
    "housewarming-gifts-small-apartments": "2026-12-07", "birthday-gifts-for-her-beauty": "2026-12-07",
    # perfume, pro makeup and pro hair categories: 19 pins, one per day before Valentine's
    "best-perfumes-for-women": "2027-01-01", "luxury-designer-perfumes": "2027-01-01", "perfume-gift-sets": "2027-01-01", "arabian-perfumes-for-women": "2027-01-01", "professional-makeup-products": "2027-01-01", "professional-makeup-brushes-train-cases": "2027-01-01", "professional-hair-styling-products": "2027-01-01", "hair-repair-bond-treatments": "2027-01-01",
    "valentines-day-gifts-cozy-home": "2027-01-20", "valentines-day-beauty-gifts-for-her": "2027-01-20",
}
def _page(p): return p["link"].rsplit("/", 1)[-1].split(".html")[0]
SEASONAL = [p for p in NEW if _page(p) in SEASONAL_PAGES]
NEW = [p for p in NEW if _page(p) not in SEASONAL_PAGES]

# fresh pins: new ones, with the never-published old ones spread in between
FRESH, step = [], max(1, len(NEW) // max(1, len(OLD_FIRST)))
oi = 0
for i, p in enumerate(NEW):
    FRESH.append(p)
    if (i + 1) % step == 0 and oi < len(OLD_FIRST):
        FRESH.append(OLD_FIRST[oi]); oi += 1
FRESH += OLD_FIRST[oi:]
if SEASONAL:  # days before the first seasonal start date stay exactly as they were
    _order = list(SEASONAL_PAGES)
    _queue = sorted(SEASONAL, key=lambda p: (SEASONAL_PAGES[_page(p)], _order.index(_page(p))))
    _base, _out, _day = list(FRESH), [], dt.date.fromisoformat(SCHEDULE[0][0])
    while _base or _queue:
        _n = [c for d, c in SCHEDULE if dt.date.fromisoformat(d) <= _day][-1]
        for _s in range(_n):
            _ready = [q for q in _queue if dt.date.fromisoformat(SEASONAL_PAGES[_page(q)]) <= _day]
            if _s == 0 and _ready:
                _out.append(_ready[0]); _queue.remove(_ready[0])
            elif _base:
                _out.append(_base.pop(0))
            elif _ready:
                _out.append(_ready[0]); _queue.remove(_ready[0])
        _day += dt.timedelta(days=1)
        if _day.year > 2030: break
    FRESH = _out
CYCLE = NEW + OLD
SEEDS_FILE = os.path.join(PINS, "seeds.json")
SEEDS = json.load(open(SEEDS_FILE, encoding="utf-8")) if os.path.exists(SEEDS_FILE) else []

def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def item(k):
    if k < len(FRESH): return FRESH[k], ""
    j = k - len(FRESH)
    return CYCLE[j % len(CYCLE)], f"-r{j // len(CYCLE) + 1}"

def slots(today):
    """yields (datetime, global index) for every pin released up to today"""
    k = 0
    phases = [(dt.date.fromisoformat(d), n) for d, n in SCHEDULE]
    day = phases[0][0]
    while day <= today:
        n = [c for d, c in phases if d <= day][-1]
        for s in range(n):
            yield dt.datetime.combine(day, dt.time(4, s), dt.timezone.utc), k
            k += 1
        day += dt.timedelta(days=1)

today = dt.datetime.now(dt.timezone.utc).date()
if os.environ.get("FEED_DATE"): today = dt.date.fromisoformat(os.environ["FEED_DATE"])
boards = {p["board"] for p in CYCLE}
items = {b: [] for b in boards}
for s in SEEDS:  # one permanent starter item per board (Pinterest refuses an empty feed)
    when = dt.datetime.fromisoformat(s["date"] + "T06:00:00+00:00")
    items.setdefault(s["board"], []).append((when, s, s["link"]))
released = skipped = 0
for when, k in slots(today):
    p, tag = item(k)
    if not p["image"].startswith("http") and not os.path.exists(os.path.join(PINS, p["image"])):
        skipped += 1; continue  # image failed to render: skip this slot
    code = p["image"].split("/")[-1].rsplit(".", 1)[0] + tag
    link = f'{p["link"]}?utm_source=pinterest&utm_medium=rss&utm_content={code}'
    items[p["board"]].append((when, p, link)); released += 1

os.makedirs(os.path.join(PINS, "feeds"), exist_ok=True)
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
    open(os.path.join(PINS, "feeds", slug(b) + ".xml"), "w", encoding="utf-8").write("".join(out))
print(f"{today}: released {released} pins (skipped {skipped}); fresh pool {len(FRESH)};",
      {b: len(v) for b, v in items.items()})
