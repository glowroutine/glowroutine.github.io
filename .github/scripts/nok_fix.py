"""Robotul Amazon pentru pagina /admin (ruleaza din GitHub Actions la 15 minute).

1. Afla ce produs (ASIN) e in spatele fiecarui link amzn.to de pe site (citeste
   doar redirect-ul scurtatorului, nu deschide Amazon) si il salveaza in
   amzn-map.json, ca /admin sa poata deschide pagina exacta a produsului.
2. Citeste cererile din /admin: formularul Google "admin-relay" (cereri semnate
   cu cheia facuta din PIN-ul lui Albert; aici e doar cheia publica, deci nimeni
   altcineva nu poate trimite), issue-urile GitHub "[admin]" scrise de
   proprietar/colaboratori (si, daca mai merge, ntfy.sh cu PIN) si:
   - "set": Albert a lipit linkul produsului corect -> linkul vechi (cautare,
     amzn.to sau produs disparut) devine
     amazon.com/dp/ASIN?tag=TAG, pe toate paginile .html (cu traduceri).
NOK nu mai pune o cautare: o lista de produse = link stricat. NOK doar marcheaza
produsul in /admin, iar Albert lipeste acolo linkul produsului corect.
Repetarea e sigura: un link deja inlocuit nu mai e gasit.
"""
import base64, csv, hashlib, html, io, time, json, os, pathlib, re, subprocess, sys, urllib.error, urllib.parse, urllib.request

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


SHORT_HOSTS = ("amzn.to", "link.amazon", "a.co", "amzn.eu", "amzn.com")


def resolve_short(path):
    """Link scurt Amazon -> ASIN, doar din headerele Location ale scurtatorului.
    path = "/XXXX" pentru amzn.to (ca in amzn-map.json) sau "//link.amazon/XXXX" pentru alte scurtatoare."""
    url = ("https:" + path) if path.startswith("//") else ("https://amzn.to" + path)
    for _hop in range(4):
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
        if not loc:
            return ""
        loc = urllib.parse.urljoin(url, loc)
        m = ASIN_RE.search(urllib.parse.unquote(loc))
        if m:
            return m.group(1)
        # mai urmam redirect-ul doar daca duce tot la un scurtator, nu la Amazon
        if (urllib.parse.urlsplit(loc).hostname or "").lower() not in SHORT_HOSTS:
            return ""
        url = loc
    return ""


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
    if hostn in SHORT_HOSTS:
        return ("short", "//" + hostn + u.path)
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
# a) ntfy.sh (vechea cale; ntfy blocheaza acum trimiterile din pagini web, dar o pastram daca revine)
msgs = []   # (msg_dict, issue_number or None)
try:
    req = urllib.request.Request(f"https://ntfy.sh/{TOPIC}/json?poll=1&since=12h",
                                 headers={"User-Agent": "nok-fix-action"})
    for line in urllib.request.urlopen(req, timeout=30).read().decode("utf-8").splitlines():
        try:
            ev = json.loads(line)
            m = json.loads(ev.get("message", ""))
        except Exception:
            continue
        if not isinstance(m, dict) or m.get("site") != SITE:
            continue
        if hashlib.sha256(str(m.get("pin", "")).encode()).hexdigest() != PIN_SHA:
            print("Ignor un mesaj cu PIN gresit")
            continue
        msgs.append((m, None))
except Exception as e:
    print("ntfy indisponibil:", e)

# b) Formularul Google (calea principala, un singur click in /admin).
#    Fiecare cerere e semnata Ed25519 cu o cheie facuta din PIN in browser; aici e doar
#    cheia PUBLICA, deci cine nu stie PIN-ul nu poate face o cerere valida.
RELAY_CSV = "https://docs.google.com/spreadsheets/d/1yGvBRg8Mx0IssRMgL_2IeiPDJkaXxlL4a7b0jkX5Gbg/gviz/tq?tqx=out:csv&gid=837476861"
ADMIN_PUB = "14bc1c1e2f8b873a203df706442c36cbd08f81d19372337a9f50a3f764159153"
try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    pubkey = Ed25519PublicKey.from_public_bytes(bytes.fromhex(ADMIN_PUB))
    req = urllib.request.Request(RELAY_CSV, headers={"User-Agent": "nok-fix-action"})
    rows = list(csv.reader(io.StringIO(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))))
    nrel = 0
    for row in rows[1:]:
        try:
            env = json.loads(row[1])
            pubkey.verify(base64.b64decode(env["s"]), env["p"].encode("utf-8"))
            m = json.loads(env["p"])
        except Exception:
            continue   # nesemnat / semnatura gresita / alt format -> ignorat
        if not isinstance(m, dict) or m.get("site") != SITE:
            continue
        if time.time() * 1000 - float(m.get("ts", 0)) > 3 * 86400 * 1000:
            continue   # mai vechi de 3 zile
        msgs.append((m, None))
        nrel += 1
    print(f"formular: {nrel} cereri semnate pentru {SITE}")
except Exception as e:
    print("formularul indisponibil:", e)

# c) GitHub issues deschise din /admin („Salvează” deschide GitHub, Albert apasă Create).
#    Acceptam DOAR issue-uri scrise de proprietarul repo-ului sau de colaboratori (contul tau).
GH = os.environ.get("GH_TOKEN", "")
REPO = os.environ.get("GITHUB_REPOSITORY", "")
TRUSTED = {"OWNER", "COLLABORATOR", "MEMBER"}


def gh_api(path, method="GET", data=None):
    r = urllib.request.Request("https://api.github.com/repos/" + REPO + path, method=method,
                               data=json.dumps(data).encode() if data is not None else None,
                               headers={"Authorization": "Bearer " + GH, "Accept": "application/vnd.github+json",
                                        "User-Agent": "nok-fix-action"})
    return json.loads(urllib.request.urlopen(r, timeout=30).read().decode() or "null")


if GH and REPO:
    try:
        for iss in gh_api("/issues?state=open&per_page=50"):
            if "pull_request" in iss or not str(iss.get("title", "")).startswith("[admin]"):
                continue
            if iss.get("author_association") not in TRUSTED:
                print("Ignor issue #%s de la un cont strain" % iss["number"])
                continue
            mm = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", iss.get("body") or "", re.S)
            try:
                m = json.loads(mm.group(1)) if mm else None
            except Exception:
                m = None
            if not isinstance(m, dict):
                gh_api(f"/issues/{iss['number']}/comments", "POST", {"body": "Nu pot citi cererea (textul a fost modificat). Apasă din nou „Salvează” în /admin."})
                gh_api(f"/issues/{iss['number']}", "PATCH", {"state": "closed", "state_reason": "not_planned"})
                continue
            msgs.append((m, iss["number"]))
    except Exception as e:
        print("Nu pot citi issue-urile:", e)

items = []
for msg, issue_no in msgs:
    href = str(msg.get("raw") or msg.get("href") or "")
    name = str(msg.get("name", "")).strip()[:120]
    old = target_of(href)
    if not old:
        if issue_no:
            gh_api(f"/issues/{issue_no}/comments", "POST", {"body": "Nu găsesc produsul vechi pe site (poate a fost deja înlocuit)."})
            gh_api(f"/issues/{issue_no}", "PATCH", {"state": "closed", "state_reason": "not_planned"})
        continue
    if msg.get("action", "nok") == "set":
        newasin = str(msg.get("newAsin", ""))
        if not re.fullmatch(r"[A-Z0-9]{10}", newasin):
            nl = target_of(str(msg.get("newLink", "")))
            if nl and nl[0] == "dp":
                newasin = nl[1]
            elif nl and nl[0] == "short":
                newasin = amap.get(nl[1]) or resolve_short(nl[1])
        if not re.fullmatch(r"[A-Z0-9]{10}", newasin):
            print("Nu gasesc produsul in linkul lipit pentru", name)
            if issue_no:
                gh_api(f"/issues/{issue_no}/comments", "POST", {"body": "Nu văd produsul în linkul lipit. Deschide produsul pe amazon.com, copiază linkul din bara de adrese (cel cu /dp/) și salvează din nou."})
                gh_api(f"/issues/{issue_no}", "PATCH", {"state": "closed", "state_reason": "not_planned"})
            continue
        newurl = f"https://www.amazon.com/dp/{newasin}?tag={TAG}"
        items.append((old, newurl, f"{name} -> {newasin}", issue_no))

print(f"{len(items)} mesaje valide pentru {SITE}")
done = []
to_close = []
for old, newurl, label, issue_no in items:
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
    if issue_no:
        to_close.append((issue_no, label, hit))


def close_issues():
    for no, label, hit in to_close:
        try:
            gh_api(f"/issues/{no}/comments", "POST", {"body": ("Aplicat ✓ " if hit else "Era deja pe site ✓ ") + label})
            gh_api(f"/issues/{no}", "PATCH", {"state": "closed", "state_reason": "completed"})
        except Exception as e:
            print("Nu pot inchide issue", no, e)

if not changed:
    close_issues()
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
        close_issues()
        sys.exit(0)
sys.exit(1)
