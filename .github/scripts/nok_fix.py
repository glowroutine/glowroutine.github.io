"""Repara automat produsele Amazon marcate NOK din pagina /admin.

Butonul NOK trimite un mesaj pe ntfy.sh (topic privat). Acest script ruleaza
din GitHub Actions in fiecare ora, citeste mesajele din ultimele 12 ore pentru
site-ul lui, verifica PIN-ul si inlocuieste linkul produsului (pe toate paginile
.html, cu tot cu traduceri) cu o cautare amazon.com cu tag-ul site-ului.
Repetarea e sigura: un link deja inlocuit nu mai e gasit.
"""
import hashlib, html, json, os, pathlib, re, subprocess, sys, urllib.parse, urllib.request

TOPIC = os.environ["NOK_TOPIC"]
PIN_SHA = os.environ["NOK_PIN_SHA256"]
SITE = os.environ["SITE_HOST"]
TAG = os.environ["SITE_TAG"]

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
    href, name = str(msg.get("href", "")), str(msg.get("name", "")).strip()[:120]
    if not name or not re.match(r"^https://(amzn\.to/|(www\.)?amazon\.[a-z.]+/)", href):
        continue
    items.append((href, name, str(msg.get("asin", ""))))

print(f"{len(items)} mesaje NOK valide pentru {SITE}")
files = [f for f in pathlib.Path(".").rglob("*.html")
         if not any(p.startswith(".") for p in f.parts) and f.name != "admin.html"]
changed, fixed = set(), []
for href, name, asin in items:
    new = html.escape("https://www.amazon.com/s?k=" + urllib.parse.quote_plus(name) + "&tag=" + TAG, quote=True)
    variants = {href, html.escape(href, quote=True), href.replace("&", "&amp;")}
    pat = None
    if re.fullmatch(r"[A-Z0-9]{10}", asin):
        pat = re.compile(r'href="https://(?:www\.)?amazon\.[a-z.]+/(?:[^"]*/)?(?:dp|gp/product)/' + asin + r'[^"]*"')
    hit = False
    for f in files:
        t = f.read_text(encoding="utf-8")
        o = t
        for v in variants:
            t = t.replace(f'href="{v}"', f'href="{new}"')
        if pat:
            t = pat.sub(f'href="{new}"', t)
        if t != o:
            f.write_text(t, encoding="utf-8")
            changed.add(str(f))
            hit = True
    if hit:
        fixed.append(name)

if not changed:
    print("Nimic de schimbat")
    sys.exit(0)

subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=True)
subprocess.run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], check=True)
subprocess.run(["git", "add", *sorted(changed)], check=True)
subprocess.run(["git", "commit", "-m", "NOK fix: " + "; ".join(fixed)[:200]], check=True)
for _ in range(3):
    subprocess.run(["git", "pull", "--rebase", "-q"], check=False)
    if subprocess.run(["git", "push"]).returncode == 0:
        print("Reparat:", fixed, "in", sorted(changed))
        sys.exit(0)
sys.exit(1)
