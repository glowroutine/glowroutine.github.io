"""Robotul Amazon pentru pagina /admin (ruleaza din GitHub Actions la 15 minute).

1. Afla ce produs (ASIN) e in spatele fiecarui link amzn.to de pe site (citeste
   doar redirect-ul scurtatorului, nu deschide Amazon) si il salveaza in
   amzn-map.json, ca /admin sa poata deschide pagina exacta a produsului.
2. Citeste mesajele trimise din /admin pe ntfy.sh (topic privat, ultimele 12 ore),
   verifica PIN-ul si:
   - "set": Albert a lipit linkul produsului corect -> linkul vechi (cautare,
     amzn.to sau produs disparut) devine
     amazon.com/dp/ASIN?tag=TAG, pe toate paginile .html (cu traduceri).
NOK nu mai pune o cautare: o lista de produse = link stricat. NOK doar marcheaza
produsul in /admin, iar Albert lipeste acolo linkul produsului corect.
Repetarea e sigura: un link deja inlocuit nu mai e gasit.
"""
import hashlib, html, json, os, pathlib, re, subprocess, sys, urllib.error, urllib.parse, urllib.request

TOPIC = os.environ["NOK_TOPIC"]
PIN_SHA = os.environ["NOK_PIN_SHA256"]
SITE = os.environ["SITE_HOST"]
TAG = os.environ["SITE_TAG"]
MAP = pathlib.Path("amzn-map.json")
ASIN_RE = re.compile(r"/(?:dp|gp/product|gp/aw/d|ASIN)/([A-Z0-9]{10})(?:[/?&#]|$)")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


opener = urllib.request.build_opener(NoRedirect)


def resolve_short(path):
    """amzn.to/XXXX -> ASIN (doar headerul Location al scurtatorului)."""
    url = "https://amzn.to" + path
    loc = ""
    for method in ("HEAD", "GET"):
        try:
            r = opener.open(urllib.request.Request(url, method=method, headers={"User-Agent": "Mozilla/5.0"}), timeout=20)
            loc = r.headers.get("Location", "")
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location", "")
        except Exception as e:
            print("Nu pot citi", url, e)
        if loc:
            break
    m = ASIN_RE.search(urllib.parse.unquote(loc))
    return m.group(1) if m else ""


files = [f for f in pathlib.Path(".").rglob("*.html")
         if not any(p.startswith(".") for p in f.parts) and f.name != "admin.html"]
HREF = re.compile(r'href="([^"]+)"')


def target_of(url):
    """Ce produs/cautare reprezinta un link Amazon: ('dp',ASIN) / ('short',path) / ('s',cuvinte)."""
    url = html.unescape(url)
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return None
    hostn = u.hostname or ""
    if hostn == "amzn.to":
        return ("short", u.path)
    if not re.search(r"(^|\.)amazon\.[a-z.]+$", hostn):
        return None
    m = ASIN_RE.search(u.path + "/")
    if m:
        return ("dp", m.group(1))
    if u.path.rstrip("/") == "/s":
        k = urllib.parse.parse_qs(u.query).get("k", [""])[0]
        return ("s", " ".join(k.lower().split()))
    return None


# ---------- 1. harta amzn.to -> ASIN ----------
amap = json.loads(MAP.read_text()) if MAP.exists() else {}
shorts = set()
for f in files:
    for h in HREF.findall(f.read_text(encoding="utf-8")):
        t = target_of(h)
        if t and t[0] == "short":
            shorts.add(t[1])
new_map = 0
for p in sorted(shorts):
    if not amap.get(p):
        a = resolve_short(p)
        if a:
            amap[p] = a
            new_map += 1
print(f"amzn.to: {len(shorts)} linkuri, {new_map} rezolvate acum, {sum(1 for p in shorts if amap.get(p))} cunoscute")
changed = set()
if new_map:
    MAP.write_text(json.dumps(dict(sorted(amap.items())), indent=1) + "\n")
    changed.add(str(MAP))

# ---------- 2. mesajele din /admin ----------
req = urllib.request.Request(f"https://ntfy.sh/{TOPIC}/json?poll=1&since=12h",
                             headers={"User-Agent": "nok-fix-action"})
raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")

items = []
for line in raw.splitlines():
    try:
        ev = json.loads(line)
        msg = json.loads(ev.get("message", ""))
    except Exception:
        continue
    if not isinstance(msg, dict) or msg.get("site") != SITE:
        continue
    if hashlib.sha256(str(msg.get("pin", "")).encode()).hexdigest() != PIN_SHA:
        print("Ignor un mesaj cu PIN gresit")
        continue
    href = str(msg.get("raw") or msg.get("href") or "")
    name = str(msg.get("name", "")).strip()[:120]
    old = target_of(href)
    if not old:
        continue
    action = msg.get("action", "nok")
    if action == "set":
        newasin = str(msg.get("newAsin", ""))
        if not re.fullmatch(r"[A-Z0-9]{10}", newasin):
            nl = target_of(str(msg.get("newLink", "")))
            if nl and nl[0] == "dp":
                newasin = nl[1]
            elif nl and nl[0] == "short":
                newasin = amap.get(nl[1]) or resolve_short(nl[1])
        if not re.fullmatch(r"[A-Z0-9]{10}", newasin):
            print("Nu gasesc produsul in linkul lipit pentru", name)
            continue
        newurl = f"https://www.amazon.com/dp/{newasin}?tag={TAG}"
        items.append((old, newurl, f"{name} -> {newasin}"))

print(f"{len(items)} mesaje valide pentru {SITE}")
done = []
for old, newurl, label in items:
    new_attr = 'href="' + html.escape(newurl, quote=True) + '"'
    hit = False
    for f in files:
        t = f.read_text(encoding="utf-8")
        t2 = HREF.sub(lambda m: new_attr if target_of(m.group(1)) == old and html.unescape(m.group(1)) != newurl else m.group(0), t)
        if t2 != t:
            f.write_text(t2, encoding="utf-8")
            changed.add(str(f))
            hit = True
    if hit:
        done.append(label)

if not changed:
    print("Nimic de schimbat")
    sys.exit(0)

subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=True)
subprocess.run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], check=True)
subprocess.run(["git", "add", *sorted(changed)], check=True)
msg = "Admin robot: " + ("; ".join(done) if done else f"amzn.to map +{new_map}")
# Corpul commit-ului: cate o linie "REPLACED: nume -> ASIN" (pagina /admin le citeste pentru "Istoric inlocuiri")
body = "\n".join("REPLACED: " + d for d in done) or "amzn.to map"
subprocess.run(["git", "commit", "-m", msg[:200], "-m", body], check=True)
for _ in range(3):
    subprocess.run(["git", "pull", "--rebase", "-q"], check=False)
    if subprocess.run(["git", "push"]).returncode == 0:
        print("Gata:", done, sorted(changed))
        sys.exit(0)
sys.exit(1)
