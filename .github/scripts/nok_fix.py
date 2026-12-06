"""Repara automat un produs Amazon marcat NOK din pagina /admin.

Ruleaza din GitHub Actions cand se deschide un issue cu titlul "NOK: ...".
Inlocuieste linkul produsului (pe toate paginile .html) cu un link de cautare
amazon.com cu tag-ul site-ului, apoi comenteaza si inchide issue-ul.
"""
import html, json, os, pathlib, re, subprocess, sys, urllib.parse

ALLOWED = {a.strip().lower() for a in os.environ.get("NOK_ALLOWED", "").split(",") if a.strip()}
TAG = os.environ["SITE_TAG"]
ev = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8"))
issue = ev["issue"]
num = issue["number"]
author = issue["user"]["login"].lower()
title = issue.get("title") or ""
body = issue.get("body") or ""


def gh(*args):
    subprocess.run(["gh", *args], check=False)


if not title.upper().startswith("NOK"):
    sys.exit(0)
if author not in ALLOWED:
    print(f"Ignor issue-ul #{num}: autorul {author} nu e pe lista permisa")
    sys.exit(0)

fields = {}
for line in body.splitlines():
    m = re.match(r"^\s*(href|name|asin|pages)\s*:\s*(.+?)\s*$", line, re.I)
    if m:
        fields[m.group(1).lower()] = m.group(2)

href = fields.get("href", "")
name = fields.get("name", "").strip()
if not href.startswith(("https://amzn.to/", "https://www.amazon.", "https://amazon.")) or not name:
    gh("issue", "comment", str(num), "--body", "Nu am găsit `href:` și `name:` valide în issue, așa că nu am schimbat nimic.")
    sys.exit(0)

new = "https://www.amazon.com/s?k=" + urllib.parse.quote_plus(name) + "&tag=" + TAG
variants = {href, html.escape(href, quote=True), href.replace("&", "&amp;")}
asin = fields.get("asin", "")
pat_asin = None
if re.fullmatch(r"[A-Z0-9]{10}", asin or ""):
    # orice link amazon catre acelasi produs (ex. /dp/ASIN?tag=...)
    pat_asin = re.compile(r'href="(https://(?:www\.)?amazon\.[a-z.]+/(?:[^"]*/)?(?:dp|gp/product)/' + asin + r'[^"]*)"')

changed = []
for f in pathlib.Path(".").rglob("*.html"):
    if any(p.startswith(".") for p in f.parts) or f.name == "admin.html":
        continue
    t = f.read_text(encoding="utf-8")
    o = t
    for v in variants:
        t = t.replace(f'href="{v}"', f'href="{html.escape(new, quote=True)}"')
    if pat_asin:
        t = pat_asin.sub(f'href="{html.escape(new, quote=True)}"', t)
    if t != o:
        f.write_text(t, encoding="utf-8")
        changed.append(str(f))

if not changed:
    gh("issue", "comment", str(num), "--body", f"Nu am găsit linkul `{href}` în nicio pagină (poate a fost deja înlocuit). Las issue-ul deschis.")
    sys.exit(0)

subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=True)
subprocess.run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], check=True)
subprocess.run(["git", "add", *changed], check=True)
subprocess.run(["git", "commit", "-m", f"NOK fix #{num}: replace '{name}' with Amazon search link"], check=True)
for _ in range(3):
    subprocess.run(["git", "pull", "--rebase", "-q"], check=False)
    if subprocess.run(["git", "push"]).returncode == 0:
        break
else:
    gh("issue", "comment", str(num), "--body", "Nu am reușit să public modificarea (push eșuat). Încearcă din nou mai târziu.")
    sys.exit(1)

msg = (f"Reparat automat ✅\n\nProdusul **{name}** a fost înlocuit cu o căutare pe Amazon (cu tag-ul tău) pe:\n"
       + "\n".join(f"- `{c}`" for c in changed)
       + f"\n\nLink nou: {new}\nPublicat pe site în ~1 minut.")
gh("issue", "close", str(num), "--comment", msg)
