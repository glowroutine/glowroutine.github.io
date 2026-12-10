"""Gift guides hub + "All gift guides" strip (same file in both repos; site picked like sister_card).

Called by tools/build_header.py on every run:
  build_hubs(NAV)          writes the hub page(s) (/gift-guides.html, + translated hubs where
                           translated gift guides exist) from the gift guides listed in nav.json
                           group "gifts". Cards take each guide's <h1>, meta description and og:image.
  apply(s, lang, path, NAV, TR)
                           puts the "All gift guides" chip strip under the byline of every gift
                           guide and under the gift banner of every homepage, and points the
                           footer gift link to the hub.
A new gift guide only needs to be added to nav.json (group "gifts") and it shows up everywhere.
"""
import html, json, os, re
import sister_card

HUB = {
 'cozy': {'en': 'gift-guides', 'de': 'de/geschenkideen', 'fr': 'fr/idees-cadeaux'},
 'glow': {'en': 'gift-guides'},
}
BASE = {'cozy': 'https://cozysmallspace.org', 'glow': 'https://glowroutinebeauty.com'}
ACCENT = {'cozy': ('#a85a39', '#f6efe7', '#e8e1d8', '"Fraunces",Georgia,serif'),
          'glow': ('#b14e6c', '#fdf0f3', '#f0d9e0', '"Cormorant Garamond",Georgia,serif')}

TXT = {
 'all': {'en': 'All gift guides', 'de': 'Alle Geschenkideen', 'fr': 'Tous nos guides cadeaux', 'es': 'Todas las guías de regalos',
         'it': 'Tutte le guide regalo', 'nl': 'Alle cadeaugidsen', 'pl': 'Wszystkie poradniki prezentowe', 'sv': 'Alla presentguider'},
 'see_all': {'en': 'See all', 'de': 'Alle ansehen', 'fr': 'Tout voir', 'es': 'Ver todas', 'it': 'Vedi tutte',
             'nl': 'Bekijk alle', 'pl': 'Zobacz wszystkie', 'sv': 'Se alla'},
 'cta': {'en': 'See the gifts', 'de': 'Zu den Geschenken', 'fr': 'Voir les cadeaux'},
 'home': {'en': 'Home', 'de': 'Startseite', 'fr': 'Accueil'},
}
HUB_TXT = {
 'cozy': {
  'en': {'crumb': 'Gift Guides', 'h1': 'Gift Guides for Cozy Small Homes',
         'title': 'Gift Guides: Cozy Gift Ideas for Every Occasion — CozySmallSpace',
         'desc': 'All our gift guides in one place: holiday gifts for renters, housewarming gifts for a new apartment and Valentine\'s Day gifts for a cozy night in, from under $50 to big wow gifts.',
         'intro': 'Every gift guide we have written, in one place. Each one is sorted into three price ranges, from thoughtful gifts under $50 to big "wow" gifts, and every pick works in a small apartment.'},
  'de': {'crumb': 'Geschenkideen', 'h1': 'Geschenkideen für gemütliche kleine Wohnungen',
         'title': 'Geschenkideen: Gemütliche Geschenke für jeden Anlass — CozySmallSpace',
         'desc': 'Alle unsere Geschenkratgeber an einem Ort: Weihnachtsgeschenke für Mieter, Geschenke zum Einzug und Valentinstagsgeschenke für einen gemütlichen Abend, von unter 50 $ bis zu großen Geschenken.',
         'intro': 'Alle unsere Geschenkratgeber an einem Ort. Jeder ist in drei Preisklassen sortiert, von kleinen Aufmerksamkeiten unter 50 $ bis zu großen Wow-Geschenken, und alles passt in eine kleine Wohnung.'},
  'fr': {'crumb': 'Idées cadeaux', 'h1': 'Idées cadeaux pour petits intérieurs cosy',
         'title': 'Idées cadeaux : des cadeaux cosy pour chaque occasion — CozySmallSpace',
         'desc': 'Tous nos guides cadeaux au même endroit : cadeaux de Noël pour locataires, cadeaux de crémaillère et cadeaux de Saint-Valentin cocooning, de moins de 50 $ aux grands cadeaux.',
         'intro': 'Tous nos guides cadeaux réunis au même endroit. Chacun est classé en trois gammes de prix, des petites attentions à moins de 50 $ aux grands cadeaux « waouh », et tout trouve sa place dans un petit appartement.'},
 },
 'glow': {
  'en': {'crumb': 'Gift Guides', 'h1': 'Beauty & Self-Care Gift Guides',
         'title': 'Beauty Gift Guides: Gift Ideas for Her for Every Occasion — GlowRoutine',
         'desc': 'All our beauty gift guides in one place: holiday beauty and self-care gifts, birthday gifts for her and Valentine\'s Day beauty gifts, from under $50 to luxury picks.',
         'intro': 'Every beauty gift guide we have written, in one place. Each one is sorted into three price ranges, from thoughtful gifts under $50 to luxury picks she would never buy for herself.'},
 },
}

def esc(s):
    return html.escape(s, quote=True)

def pick(d, lang):
    return d.get(lang) or d['en']

def gift_slugs(NAV):
    for g in NAV['groups']:
        if g['id'] == 'gifts':
            return [s for s in g['items'] if os.path.exists(s + '.html')]
    return []

def tr_map():
    """lang -> en slug -> '/lang/page.html' (built from hreflang="en" on translated pages)."""
    out = {}
    for L in sister_card.LANGS:
        if not os.path.isdir(L):
            continue
        for f in sorted(os.listdir(L)):
            if not f.endswith('.html'):
                continue
            s = open(f'{L}/{f}', encoding='utf-8').read()
            m = re.search(r'hreflang="en" href="https://[^/"]+/([^"]*?)(?:\.html)?"', s)
            if m and m.group(1) and not m.group(1).endswith('/'):
                out.setdefault(L, {})[m.group(1)] = f'/{L}/{f}'
    return out

def href(slug, lang, TR):
    if lang != 'en' and slug in TR.get(lang, {}):
        return TR[lang][slug]
    return f'/{slug}.html'

def hub_href(lang):
    hubs = HUB[sister_card.site()]
    return '/' + (hubs.get(lang) or hubs['en']) + '.html'

def all_gift_paths(NAV, TR):
    """Every page that counts as a gift page (for the nav highlight)."""
    me = sister_card.site()
    paths = {'/' + p + '.html' for p in HUB[me].values()}
    for slug in gift_slugs(NAV):
        paths.add(f'/{slug}.html')
        for L in TR:
            if slug in TR[L]:
                paths.add(TR[L][slug])
    return paths

# ---------- strip ----------
STRIP_RE = re.compile(r'\n?<!-- gift-guides -->.*?<!-- /gift-guides -->\n?', re.S)

def strip_html(lang, current, NAV, TR):
    me = sister_card.site()
    acc, bg, line, _ = ACCENT[me]
    label = lambda s: NAV['items'].get(s, {}).get(lang) or NAV['items'].get(s, {}).get('en') or s
    chips = []
    for slug in gift_slugs(NAV):
        h = href(slug, lang, TR)
        cur = ' aria-current="page"' if h == current else ''
        chips.append(f'<a href="{esc(h)}"{cur}>{esc(label(slug))}</a>')
    return ('<!-- gift-guides -->\n<style>'
            f'.gg-strip{{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:16px 0 20px;padding:12px 14px;background:{bg};border:1px solid {line};border-radius:14px;font-size:14.5px}}'
            f'.gg-strip .gg-lab{{font-weight:700;margin-right:4px;color:#2b2620}}'
            f'.gg-strip a{{display:inline-block;padding:6px 13px;border-radius:999px;border:1px solid {line};background:#fff;color:#2b2620;text-decoration:none;font-weight:600;line-height:1.3}}'
            f'.gg-strip a:hover{{border-color:{acc};color:{acc}}}'
            f'.gg-strip a[aria-current]{{background:{acc};border-color:{acc};color:#fff}}'
            f'.gg-strip a.gg-all{{background:none;border:0;color:{acc};padding:6px 4px;margin-left:auto}}'
            '</style>\n'
            f'<nav class="gg-strip" aria-label="{esc(pick(TXT["all"], lang))}"><span class="gg-lab">🎁 {esc(pick(TXT["all"], lang))}:</span>'
            + ''.join(chips) +
            f'<a class="gg-all" href="{esc(hub_href(lang))}">{esc(pick(TXT["see_all"], lang))} &#8594;</a></nav>\n<!-- /gift-guides -->\n')

BYLINE_RE = re.compile(r'(<div class="byline">.*?</div></div>\n?)', re.S)
ANCHOR_RES = [BYLINE_RE, re.compile(r'<main[^>]*>.*?<div class="meta">.*?</div>\n?', re.S), re.compile(r'<main[^>]*>.*?</h1>\n?', re.S)]
BANNER_RE = re.compile(r'(<a [^>]*class="gift-banner".*?</a>\n?)', re.S)

def apply(s, lang, path, NAV, TR):
    current = '/' + path
    s = STRIP_RE.sub('\n', s)
    gift_pages = all_gift_paths(NAV, TR)
    hubs = {'/' + p + '.html' for p in HUB[sister_card.site()].values()}
    block = None
    if current in gift_pages and current not in hubs:
        m = next((r.search(s) for r in ANCHOR_RES if r.search(s)), None)
        if m:
            block = strip_html(lang, current, NAV, TR)
            s = s[:m.end()] + block + s[m.end():]
    elif os.path.basename(path) == 'index.html':
        m = BANNER_RE.search(s)
        if m:
            block = strip_html(lang, current, NAV, TR)
            s = s[:m.end()] + block + s[m.end():]
    # footer: gift link -> hub
    fm = re.search(r'<footer class="site-footer', s)
    if fm:
        first = gift_slugs(NAV)[0] if gift_slugs(NAV) else None
        if first:
            foot = s[fm.start():]
            olds = {f'/{first}.html', href(first, lang, TR)}
            for old in olds:
                foot = re.sub(r'<li><a href="' + re.escape(old) + r'">[^<]*</a></li>',
                              f'<li><a href="{esc(hub_href(lang))}">{esc(pick(NAV["ui"]["gifts"], lang))}</a></li>', foot)
            s = s[:fm.start()] + foot
    return s

# ---------- hub pages ----------
def _meta(s, pattern):
    m = re.search(pattern, s, re.S)
    return html.unescape(m.group(1)).strip() if m else ''

def card_data(page):
    s = open(page.lstrip('/'), encoding='utf-8').read()
    h1 = re.sub(r'<[^>]+>', '', _meta(s, r'<h1[^>]*>(.*?)</h1>'))
    desc = _meta(s, r'<meta name="description" content="([^"]*)"')
    img = _meta(s, r'<meta property="og:image" content="([^"]*)"')
    alt = _meta(s, r'class="article-hero[^"]*"[^>]*alt="([^"]*)"') or _meta(s, r'<img[^>]*alt="([^"]*)"[^>]*class="article-hero')
    return h1, desc, img.replace('w=1200', 'w=900'), alt

HUB_STYLE = '''<style>
  .gh-grid{display:grid;gap:22px;margin:26px 0 10px}
  .gh-card{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,6fr);background:#fff;border:1px solid %(line)s;border-radius:18px;overflow:hidden;text-decoration:none;color:inherit;box-shadow:0 12px 34px -24px rgba(40,30,30,.4);transition:transform .2s ease,box-shadow .2s ease}
  .gh-card:hover{transform:translateY(-3px);box-shadow:0 20px 44px -24px rgba(40,30,30,.5)}
  .gh-card img{display:block;width:100%%;height:100%%;min-height:210px;object-fit:cover}
  .gh-txt{padding:22px 24px;display:flex;flex-direction:column;justify-content:center}
  .gh-txt h2{font-family:%(font)s;font-size:23px;line-height:1.22;margin:0 0 8px;color:#2b2620}
  .gh-txt p{font-size:15px;line-height:1.6;margin:0 0 14px;color:#5e554d}
  .gh-cta{align-self:flex-start;background:%(acc)s;color:#fff;font-weight:600;font-size:14.5px;padding:10px 18px;border-radius:999px}
  @media (max-width:640px){.gh-card{grid-template-columns:1fr}.gh-card img{min-height:0;aspect-ratio:16/9}}
</style>'''

LD_RE = re.compile(r'<script type="application/ld\+json"[^>]*>.*?</script>\n?', re.S)
MAIN_RE = re.compile(r'<main class="article-body">.*?</main>', re.S)
LS_RE = re.compile(r'<details class="lang-switch">.*?</details>', re.S)
LANG_NAMES = [('en', 'English'), ('de', 'Deutsch'), ('fr', 'Français'), ('es', 'Español'), ('it', 'Italiano'),
              ('nl', 'Nederlands'), ('pl', 'Polski'), ('sv', 'Svenska')]

def lang_switch(lang, hubs):
    links = []
    for L, name in LANG_NAMES:
        h = '/' + hubs[L] + '.html' if L in hubs else f'/{L}/'
        cur = ' aria-current="true"' if L == lang else ''
        links.append(f'<a href="{h}" hreflang="{L}" lang="{L}"{cur}>{name}<span>{L.upper()}</span></a>')
    return (f'<details class="lang-switch"><summary aria-label="Language">&#127760; {lang.upper()} &#9662;</summary>'
            f'<div class="lang-switch-menu">{"".join(links)}</div></details>')

def build_hubs(NAV):
    me = sister_card.site()
    base = BASE[me]
    hubs = HUB[me]
    TR = tr_map()
    slugs = gift_slugs(NAV)
    if not slugs:
        return
    acc, bg, line, font = ACCENT[me]
    alts = ''.join(f'<link rel="alternate" hreflang="{L}" href="{base}/{p}.html">\n' for L, p in hubs.items())
    alts += f'<link rel="alternate" hreflang="x-default" href="{base}/{hubs["en"]}.html">\n'
    for lang, hub in hubs.items():
        T = HUB_TXT[me][lang]
        template = href(slugs[0], lang, TR)
        if lang != 'en' and template.startswith('/' + slugs[0]):
            continue  # no translated guides in this language
        s = open(template.lstrip('/'), encoding='utf-8').read()
        url = f'{base}/{hub}.html'
        cards, items = [], []
        for i, slug in enumerate(slugs, 1):
            h = href(slug, lang, TR)
            h1, desc, img, alt = card_data(h)
            cards.append(f'<a class="gh-card" href="{esc(h)}"><img src="{esc(img)}" alt="{esc(alt)}" loading="{"eager" if i == 1 else "lazy"}" decoding="async" width="900" height="600">'
                         f'<div class="gh-txt"><h2>{esc(h1)}</h2><p>{esc(desc)}</p><span class="gh-cta">{esc(pick(TXT["cta"], lang))} &#8594;</span></div></a>')
            items.append({'@type': 'ListItem', 'position': i, 'url': base + h, 'name': h1})
        ld = {'@context': 'https://schema.org', '@graph': [
            {'@type': 'CollectionPage', 'name': T['h1'], 'description': T['desc'], 'url': url, 'inLanguage': lang,
             'mainEntity': {'@type': 'ItemList', 'itemListElement': items}},
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': pick(TXT['home'], lang), 'item': base + ('/' if lang == 'en' else f'/{lang}/')},
                {'@type': 'ListItem', 'position': 2, 'name': T['crumb'], 'item': url}]}]}
        byline = BYLINE_RE.search(s)
        home = '/' if lang == 'en' else f'/{lang}/'
        main = (f'<main class="article-body">\n'
                f'  <nav class="crumbs" aria-label="Breadcrumb"><a href="{home}">{esc(pick(TXT["home"], lang))}</a><span class="sep">›</span><span class="here">{esc(T["crumb"])}</span></nav>\n'
                f'  <h1>{esc(T["h1"])}</h1>\n'
                + ('  ' + byline.group(1).strip() + '\n' if byline else '') +
                f'  <p class="intro">{esc(T["intro"])}</p>\n'
                f'  <div class="gh-grid">\n    ' + '\n    '.join(cards) + '\n  </div>\n</main>')
        s = MAIN_RE.sub(lambda m: main, s, count=1)
        s = LD_RE.sub('', s)
        s = re.sub(r'<title>.*?</title>', lambda m: f'<title>{esc(T["title"])}</title>', s, count=1, flags=re.S)
        s = re.sub(r'<meta name="description" content="[^"]*">', lambda m: f'<meta name="description" content="{esc(T["desc"])}">', s, count=1)
        s = re.sub(r'<link rel="canonical" href="[^"]*">', lambda m: f'<link rel="canonical" href="{url}">', s, count=1)
        s = re.sub(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*">\n?', '', s)
        s = s.replace(f'<link rel="canonical" href="{url}">', f'<link rel="canonical" href="{url}">\n' + alts.rstrip('\n'), 1)
        s = re.sub(r'<meta property="og:type" content="[^"]*">', '<meta property="og:type" content="website">', s, count=1)
        s = re.sub(r'<meta property="og:title" content="[^"]*">', lambda m: f'<meta property="og:title" content="{esc(T["h1"])}">', s, count=1)
        s = re.sub(r'<meta property="og:description" content="[^"]*">', lambda m: f'<meta property="og:description" content="{esc(T["desc"])}">', s, count=1)
        s = re.sub(r'<meta property="og:url" content="[^"]*">', lambda m: f'<meta property="og:url" content="{url}">', s, count=1)
        first_img = card_data(href(slugs[0], lang, TR))[2].replace('w=900', 'w=1200')
        s = re.sub(r'<meta property="og:image" content="[^"]*">', lambda m: f'<meta property="og:image" content="{esc(first_img)}">', s, count=1)
        s = re.sub(r'<meta name="twitter:(title|description|image)" content="[^"]*">\n?', '', s)
        s = re.sub(r'\n?<style id="gh-style">.*?</style>', '', s, flags=re.S)
        s = s.replace('</head>', '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + '</script>\n'
                      + HUB_STYLE.replace('<style>', '<style id="gh-style">', 1) % {'line': line, 'font': font, 'acc': acc} + '\n</head>', 1)
        s = LS_RE.sub(lambda m: lang_switch(lang, hubs), s, count=1)
        os.makedirs(os.path.dirname(hub) or '.', exist_ok=True)
        old = open(hub + '.html', encoding='utf-8').read() if os.path.exists(hub + '.html') else None
        # keep hub stable: only rewrite when the generated main/head content changed
        if old is None or _core(old) != _core(s):
            open(hub + '.html', 'w', encoding='utf-8').write(s)

def _core(s):
    """Parts of a hub that build_hubs owns (header/footer/strip are rebuilt later anyway)."""
    m = MAIN_RE.search(s)
    head = s.split('</head>')[0]
    head = re.sub(r'(href="/?style\.css)\?v=\d+', r'\1', head)
    return (m.group(0) if m else '') + head
