#!/usr/bin/env python3
"""Build GlowRoutine's translated pages (/de/, /fr/, ...) from the CURRENT English pages.

Run from the repo root:  python3 tools/build_i18n.py   (then python3 tools/build_header.py)
Translations live in tools/i18n/<lang>.json:
  {"locale": "de_DE", "slugs": {"<en-slug>": "<local-slug>", ...}, "home": "Startseite",
   "strings": {"<English text exactly as on the page>": "<translation>", ...}}
Every page listed in "slugs" (plus the homepage) is rebuilt. English text that has no translation
is kept in English and listed as MISSING so it can be added to the json.
Also: hreflang on English + translated pages, sitemap entries, Open Graph locale, FAQ/Article/Breadcrumb schema.
"""
import glob, html, json, os, re, sys, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sister_card
import gift_hub
from i18n_core import ATTR_RE, norm, translatable, iter_parts, body_region

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
SITE = 'https://glowroutinebeauty.com'
LANGS = {}
for p in sorted(glob.glob('tools/i18n/*.json')):
    L = os.path.basename(p)[:-5]
    LANGS[L] = json.load(open(p, encoding='utf-8'))
KEEP = {'GlowRoutine', 'GR', 'English', 'Deutsch', 'Español', 'Français', 'Italiano', 'Nederlands', 'Polski', 'Svenska', 'you@email.com'}
MISSING = {}

def pages_of(L):
    return ['index'] + [p for p in LANGS[L]['slugs'] if os.path.exists(p + '.html')]

def url_en(p): return f'{SITE}/' if p == 'index' else f'{SITE}/{p}.html'
def path_l(L, p): return f'/{L}/' if p == 'index' else f'/{L}/{LANGS[L]["slugs"][p]}.html'
def url_l(L, p): return SITE + path_l(L, p)

def hreflang_block(p):
    out = [f'<link rel="alternate" hreflang="en" href="{url_en(p)}">']
    for L in LANGS:
        if p in pages_of(L):
            out.append(f'<link rel="alternate" hreflang="{L}" href="{url_l(L, p)}">')
    out.append(f'<link rel="alternate" hreflang="x-default" href="{url_en(p)}">')
    return '\n'.join(out)

def tr(L, text):
    n = norm(text)
    d = LANGS[L]['strings']
    if n in d: return d[n]
    if n in KEEP or not translatable(n): return n
    MISSING.setdefault(L, []).append(n) if n not in MISSING.get(L, []) else None
    return n

def map_href(L, h):
    if h in ('/', 'index.html', '/index.html'): return f'/{L}/'
    m = re.match(r'^/?(index)\.html(#.*)?$', h)
    if m: return f'/{L}/' + (m.group(2) or '')
    m = re.match(r'^/?([a-z0-9-]+)\.html(#.*)?$', h)
    if not m: return h
    q, frag = m.group(1), m.group(2) or ''
    if q in LANGS[L]['slugs'] and os.path.exists(q + '.html'): return path_l(L, q) + frag
    return f'/{q}.html{frag}'

def translate_chunk(L, chunk):
    out = []
    for is_tag, p, skip in iter_parts(chunk):
        if is_tag:
            p = ATTR_RE.sub(lambda m: f'{m.group(1)}="{html.escape(tr(L, m.group(2)), quote=True)}"' if translatable(m.group(2)) and not m.group(2).startswith('http') else m.group(0), p)
            p = re.sub(r'href="([^"]+)"', lambda m: f'href="{map_href(L, m.group(1))}"', p)
            p = re.sub(r"url\('(?!/|https?:)([^']+)'\)", r"url('/\1')", p)
            p = re.sub(r'src="(?!/|https?:|data:)([^"]+)"', r'src="/\1"', p)
            out.append(p)
        elif skip or not translatable(norm(p)):
            out.append(p)
        else:
            lead = re.match(r'^\s*', p).group(0); trail = re.search(r'\s*$', p).group(0)
            out.append(lead + html.escape(tr(L, p), quote=False) + trail)
    return ''.join(out)

def js_i18n(L):
    s = LANGS[L]['strings']
    T = {k: s.get(k, k) for k in ['Compare', 'Clear', 'Compare picks']}
    T['Compare →'] = T['Compare'] + ' →'
    sel = s.get('selected', 'selected')
    bf = s.get('Best for:', 'Best for:')
    return ('<style>.fav-btn{display:none!important}.compare-table td:nth-child(3)::before{content:"' + bf + ' "!important}</style>\n'
            '<script>(function(){var T=' + json.dumps(T, ensure_ascii=False) + ',SEL=' + json.dumps(sel, ensure_ascii=False) + ';'
            'function fix(r){var w=document.createTreeWalker(r,NodeFilter.SHOW_TEXT,null),n;while((n=w.nextNode())){var t=n.nodeValue.trim();'
            'if(T[t])n.nodeValue=n.nodeValue.replace(t,T[t]);else if(/^\\d+ selected$/.test(t))n.nodeValue=t.replace("selected",SEL);}}'
            'var Q=".compare-check-wrap,.compare-bar,.compare-modal-overlay";function run(){document.querySelectorAll(Q).forEach(fix);}run();'
            'new MutationObserver(function(ms){ms.forEach(function(m){var e=m.target.nodeType===1?m.target:m.target.parentNode;if(e&&e.closest&&e.closest(Q))fix(e.closest(Q));'
            'm.addedNodes&&m.addedNodes.forEach(function(a){if(a.nodeType===1&&a.matches&&a.matches(Q))fix(a);});});}).observe(document.body,{childList:true,subtree:true,characterData:true});})();</script>')

def ld(obj, id_=None):
    i = f' id="{id_}"' if id_ else ''
    return f'<script type="application/ld+json"{i}>' + json.dumps(obj, ensure_ascii=False) + '</script>'

def build_page(L, p):
    cfg = LANGS[L]
    src = open(f'{p}.html', encoding='utf-8').read()
    src = sister_card.strip(src)  # card is added per language by build_header.py
    src = gift_hub.STRIP_RE.sub('\n', src)  # gift-guides strip is added by build_header.py
    head, body = src[:src.index('</head>')], src[src.index('</head>'):]
    title = tr(L, re.search(r'<title>(.*?)</title>', head, re.S).group(1))
    desc = tr(L, re.search(r'<meta name="description" content="([^"]*)"', head).group(1))
    head = head.replace('<html lang="en">', f'<html lang="{L}">')
    head = re.sub(r'<title>.*?</title>', lambda m: f'<title>{html.escape(title, quote=False)}</title>', head, flags=re.S)
    head = re.sub(r'<meta name="description" content="[^"]*">', lambda m: f'<meta name="description" content="{html.escape(desc)}">', head)
    head = re.sub(r'\n?<link rel="alternate" hreflang="[^"]*" href="[^"]*">', '', head)
    head = re.sub(r'<link rel="canonical" href="[^"]*">', lambda m: f'<link rel="canonical" href="{url_l(L, p)}">\n' + hreflang_block(p), head)
    head = re.sub(r'<meta property="og:title" content="[^"]*">', lambda m: f'<meta property="og:title" content="{html.escape(title)}">', head)
    head = re.sub(r'<meta property="og:description" content="[^"]*">', lambda m: f'<meta property="og:description" content="{html.escape(desc)}">', head)
    head = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url_l(L, p)}">', head)
    head = re.sub(r'<meta property="og:locale" content="[^"]*">', f'<meta property="og:locale" content="{cfg["locale"]}">', head)
    head = re.sub(r'href="(style\.css|header\.js|interactive\.js)', r'href="/\1', head)
    # structured data: rebuild from the translated page
    pub = re.search(r'"datePublished":\s*"([^"]+)"', head)
    pub = max('2026-12-06', pub.group(1)) if pub else '2026-12-06'
    head = re.sub(r'<script type="application/ld\+json"[^>]*>.*?</script>\s*', '', head, flags=re.S)
    a, b = body_region(body)
    banner = re.search(r'<div class="disclosure-banner">.*?</div>', body, re.S)
    if banner:
        body = body[:banner.start()] + translate_chunk(L, banner.group(0)) + body[banner.end():]
        a, b = body_region(body)
    body = body[:a] + translate_chunk(L, body[a:b]) + body[b:]
    body = re.sub(r'src="(?!/|https?:|data:)([^"]+\.js[^"]*)"', r'src="/\1"', body)
    body = body.replace('</body>', js_i18n(L) + '\n</body>', 1)
    extra = []
    if p == 'index':
        extra.append(ld([{"@context": "https://schema.org", "@type": "Organization", "name": "GlowRoutine", "url": f"{SITE}/", "logo": f"{SITE}/glow-hero-1.jpg"},
                         {"@context": "https://schema.org", "@type": "WebSite", "name": "GlowRoutine", "url": url_l(L, p), "inLanguage": L}]))
    else:
        h1 = html.unescape(re.sub('<[^>]+>', '', re.search(r'<h1>(.*?)</h1>', body, re.S).group(1)))
        img = f'{SITE}/{p}.jpg'
        extra.append(ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": cfg.get('home', 'Home'), "item": url_l(L, 'index')},
            {"@type": "ListItem", "position": 2, "name": h1, "item": url_l(L, p)}]}))
        qs = re.findall(r'<div class="faq-item">\s*<h3>(.*?)</h3>\s*<p>(.*?)</p>', body, re.S)
        if qs:
            extra.append(ld({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": html.unescape(re.sub('<[^>]+>', '', q)),
                 "acceptedAnswer": {"@type": "Answer", "text": html.unescape(re.sub('<[^>]+>', '', ans))}} for q, ans in qs]}))
        if p != 'routine-matcher': extra.append(ld({"@context": "https://schema.org", "@type": "Article", "headline": h1, "description": desc, "image": [img],
                         "datePublished": pub, "dateModified": pub, "inLanguage": L,
                         "author": {"@type": "Organization", "name": "GlowRoutine", "url": f"{SITE}/about.html"},
                         "publisher": {"@type": "Organization", "name": "GlowRoutine", "url": f"{SITE}/"}, "mainEntityOfPage": url_l(L, p)}))
    head = head.rstrip() + '\n' + '\n'.join(extra) + '\n'
    os.makedirs(L, exist_ok=True)
    out = f'{L}/index.html' if p == 'index' else f'{L}/{cfg["slugs"][p]}.html'
    open(out, 'w', encoding='utf-8').write(head + body)

def patch_english(p):
    f = f'{p}.html'; s = open(f, encoding='utf-8').read()
    s = re.sub(r'\n?<link rel="alternate" hreflang="[^"]*" href="[^"]*">', '', s)
    s = re.sub(r'(<link rel="canonical" href="[^"]*">)', lambda m: m.group(1) + '\n' + hreflang_block(p), s, count=1)
    open(f, 'w', encoding='utf-8').write(s)

TODAY = datetime.date.today().isoformat()

def main():
    for L in LANGS:
        for p in pages_of(L):
            build_page(L, p)
    for p in sorted({p for L in LANGS for p in pages_of(L)}):
        patch_english(p)
    sm = open('sitemap.xml', encoding='utf-8').read()
    add = ''
    for L in LANGS:
        for p in pages_of(L):
            u = url_l(L, p)
            if f'<loc>{u}</loc>' not in sm:
                add += f'  <url>\n    <loc>{u}</loc>\n    <lastmod>{TODAY}</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>0.7</priority>\n  </url>\n'
    open('sitemap.xml', 'w', encoding='utf-8').write(sm.replace('</urlset>', add + '</urlset>'))
    print('built', {L: len(pages_of(L)) for L in LANGS})
    for L, m in MISSING.items():
        print('MISSING', L, len(m))
        for x in m[:40]: print('   ', x[:100])

if __name__ == '__main__':
    main()
