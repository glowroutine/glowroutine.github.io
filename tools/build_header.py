#!/usr/bin/env python3
"""Build the site header (logo, main links, "Shop by room" mega menu, mobile drawer)
on every page from one list: /nav.json.

Run from the repo root:  python3 tools/build_header.py
The "Build header" GitHub Action runs it on every push to main that touches .html/nav.json.

- An item is shown only when its English page (/<slug>.html) exists.
- On translated pages (/de/, /fr/ ...) an item links to the translated page when one exists
  (found through that page's <link rel="alternate" hreflang="en" ...>), otherwise to the
  English page with a small EN mark.
- Labels come from nav.json items.<slug>.<lang>, falling back to English.
"""
import glob, html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sister_card
import gift_hub

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
NAV = json.load(open('nav.json', encoding='utf-8'))
LANGS = NAV['languages']
UI = NAV['ui']
gift_hub.build_hubs(NAV)
SKIP = {'admin.html', 'google82cf9b3036b46b17.html'}
CSS_VER = '20'
JS_TAG = '<script src="/header.js?v=1" defer></script>'

ICONS = {
 'perfume': '<rect x="5" y="10" width="14" height="11" rx="3"/><path d="M9.5 10V7h5v3M10.5 7V4h3v3"/><path d="M8.5 15.5h7"/><path d="M17 4.5h.01M20 3h.01M20 6h.01"/>',
 'sparkle': '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
 'hair': '<path d="M7 21c-1.5-3-2-6-1-9 1.2-3.6 4-6 7-6s5 2 5.5 5"/><path d="M11 21c-.8-2.5-.7-5 .5-7.2C12.8 11.5 15 10.5 17 11"/><path d="M15 21c0-2 .6-3.6 2-4.8"/>',
 'mirror': '<ellipse cx="12" cy="9" rx="6" ry="7"/><path d="M12 16v5M8.5 21h7"/><path d="M9.5 6.5c.8-1 1.8-1.5 3-1.5"/>',
 'nail': '<path d="M8 21V11a4 4 0 0 1 8 0v10"/><path d="M8 13h8"/><path d="M10 7.5V4a2 2 0 0 1 4 0v3.5"/>',
 'bath': '<path d="M4 12h16v3a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4z"/><path d="M6 12V5.5a2 2 0 0 1 3.7-1"/><path d="M7 19l-1 2M17 19l1 2"/>',
 'body': '<circle cx="12" cy="4.5" r="2"/><path d="M8 21l1.5-7L7 10l5-2 5 2-2.5 4L16 21"/>',
 'gift': '<rect x="3" y="8" width="18" height="4" rx="1"/><path d="M5 12v9h14v-9M12 8v13"/><path d="M12 8S10.5 3.5 8 4.3 8.5 8 12 8zM12 8s1.5-4.5 4-3.7S15.5 8 12 8z"/>',
 'search': '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
 'heart': '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21l7.8-7.5 1-1.1a5.5 5.5 0 0 0 0-7.8z"/>',
 'menu': '<path d="M4 7h16M4 12h16M4 17h16"/>',
 'close': '<path d="M6 6l12 12M18 6 6 18"/>',
 'quiz': '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
 'book': '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
 'chev': '<path d="m6 9 6 6 6-6"/>',
}

def svg(name, cls='hdr-svg'):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')

def esc(s):
    return html.escape(s, quote=True)

def t(key, lang):
    d = UI[key]
    return d.get(lang) or d['en']

# translated page map: lang -> en slug -> path
TR = {}
for L in LANGS[1:]:
    for f in glob.glob(f'{L}/*.html'):
        s = open(f, encoding='utf-8').read()
        m = re.search(r'hreflang="en" href="https://glowroutinebeauty\.com/([^"]*?)(?:\.html)?"', s)
        if m and m.group(1) and not m.group(1).endswith('/'):
            TR.setdefault(L, {})[m.group(1)] = '/' + f
GIFT_PAGES = gift_hub.all_gift_paths(NAV, TR)
EN_EXISTS = {f[:-5] for f in os.listdir('.') if f.endswith('.html')}

def link(slug, lang):
    """(href, is_english_fallback)"""
    if lang != 'en' and slug in TR.get(lang, {}):
        return TR[lang][slug], False
    return f'/{slug}.html', lang != 'en'

def label(slug, lang):
    it = NAV['items'].get(slug, {})
    return it.get(lang) or it.get('en') or slug

def en_mark(fallback):
    return ' <span class="en-mark" title="English">EN</span>' if fallback else ''

def build(lang, lang_switch, current):
    home = '/' if lang == 'en' else f'/{lang}/'
    gift_href, gift_fb = link(gift_hub.HUB[sister_card.site()]['en'], lang)
    gift_cur = ' aria-current="page"' if current in GIFT_PAGES else ''
    groups_html = []
    for g in NAV['groups']:
        lis = []
        for slug in g['items']:
            if slug not in EN_EXISTS:
                continue
            href, fb = link(slug, lang)
            cur = ' aria-current="page"' if href == current else ''
            lis.append(f'<li><a href="{esc(href)}"{cur}>{esc(label(slug, lang))}{en_mark(fb)}</a></li>')
        if not lis:
            continue
        gl = g['label'].get(lang) or g['label']['en']
        groups_html.append(
            f'<section class="hdr-group" data-group="{g["id"]}">'
            f'<button type="button" class="hdr-group-head" aria-expanded="false">'
            f'<span class="hdr-ico">{svg(g["icon"])}</span><span class="hdr-group-name">{esc(gl)}</span>'
            f'<span class="hdr-n">{len(lis)}</span>{svg("chev", "hdr-chev")}</button>'
            f'<ul class="hdr-list">{"".join(lis)}</ul></section>')
    planner, _ = link('routine-matcher', lang)  # translated matcher page when one exists
    tips = '/tips-and-guides.html'
    saved = '/favorites.html'
    def cur(h):
        return ' aria-current="page"' if h == current else ''
    return f'''<header class="site-header hdr" data-lang="{lang}">
  <div class="container hdr-bar">
    <a href="{home}" class="logo hdr-logo"><span class="hdr-mark">{svg("sparkle")}</span>GlowRoutine</a>
    <nav class="hdr-nav" aria-label="Main">
      <button type="button" class="hdr-link hdr-mega-btn" aria-expanded="false" aria-controls="hdr-mega">{esc(t("rooms", lang))}{svg("chev", "hdr-chev")}</button>
      <a class="hdr-link" href="{esc(gift_href)}"{gift_cur}>{esc(t("gifts", lang))}</a>
      <a class="hdr-link" href="{planner}"{cur(planner)}>{esc(t("planner", lang))}</a>
      <a class="hdr-link" href="{tips}"{cur(tips)}>{esc(t("tips", lang))}</a>
    </nav>
    <div class="hdr-actions">
      <button type="button" class="hdr-icon hdr-search-btn" aria-label="{esc(t("search", lang))}">{svg("search")}</button>
      <a class="hdr-icon hdr-saved" href="{saved}" aria-label="{esc(t("saved", lang))}" title="{esc(t("saved", lang))}">{svg("heart")}<span class="hdr-count" hidden></span></a>
      {lang_switch}
      <button type="button" class="hdr-icon hdr-burger" aria-label="{esc(t("menu", lang))}" aria-expanded="false" aria-controls="hdr-mega" data-close="{esc(t("close", lang))}">{svg("menu")}</button>
    </div>
  </div>
  <div class="hdr-mega" id="hdr-mega" hidden>
    <div class="container hdr-mega-inner">
      <div class="hdr-searchrow">{svg("search")}<input type="search" class="hdr-search" placeholder="{esc(t("search", lang))}" aria-label="{esc(t("search", lang))}" autocomplete="off"></div>
      <div class="hdr-groups">{"".join(groups_html)}</div>
      <p class="hdr-none" hidden>{esc(t("none", lang))}</p>
      <aside class="hdr-promo">
        <img src="/glow-hero-2.jpg" alt="" loading="lazy" decoding="async" width="320" height="200">
        <b>{esc(t("promo_t", lang))}</b>
        <span>{esc(t("promo_d", lang))}</span>
        <a href="{planner}">{esc(t("promo_cta", lang))}</a>
      </aside>
      <div class="hdr-mlinks">
        <a href="{esc(gift_href)}">{svg("gift")}{esc(t("gifts", lang))}</a>
        <a href="{planner}">{svg("quiz")}{esc(t("planner", lang))}</a>
        <a href="{tips}">{svg("book")}{esc(t("tips", lang))}</a>
        <a href="{saved}">{svg("heart")}{esc(t("saved", lang))}</a>
      </div>
    </div>
  </div>
</header>'''

HDR_RE = re.compile(r'<header class="site-header[^"]*"[^>]*>.*?</header>', re.S)
LS_RE = re.compile(r'<details class="lang-switch">.*?</details>', re.S)

NAMES = [('en', 'English'), ('de', 'Deutsch'), ('fr', 'Français'), ('es', 'Español'),
         ('it', 'Italiano'), ('nl', 'Nederlands'), ('pl', 'Polski'), ('sv', 'Svenska')]
SITE = 'https://glowroutinebeauty.com'

def lang_switch_html(s, f, cur):
    """🌐 selector: each language links to this page's hreflang alternate, else to that language's homepage."""
    alts = {l: (u.replace(SITE, '') or '/') for l, u in re.findall(r'<link rel="alternate" hreflang="([a-z]{2})" href="([^"]+)"', s)}
    self_path = '/' if f == 'index.html' else '/' + (f[:-len('index.html')] if f.endswith('/index.html') else f)
    alts.setdefault(cur, self_path)
    items = []
    for l, name in NAMES:
        href = alts.get(l) or ('/' if l == 'en' else f'/{l}/')
        ca = ' aria-current="true"' if l == cur else ''
        items.append(f'<a href="{href}" hreflang="{l}" lang="{l}"{ca}>{name}<span>{l.upper()}</span></a>')
    return ('<details class="lang-switch"><summary aria-label="Language">&#127760; '
            f'{cur.upper()} &#9662;</summary><div class="lang-switch-menu">' + ''.join(items) + '</div></details>')

def main():
    files = [f for f in glob.glob('*.html') if f not in SKIP]
    for L in LANGS[1:]:
        files += glob.glob(f'{L}/*.html')
    changed = 0
    for f in sorted(files):
        s = open(f, encoding='utf-8').read()
        m = HDR_RE.search(s)
        if not m:
            continue
        lang = f.split('/')[0] if '/' in f else 'en'
        lang_switch = lang_switch_html(s, f, lang)
        current = '/' + f
        new = s[:m.start()] + build(lang, lang_switch, current) + s[m.end():]
        new = re.sub(r'(href="/?style\.css)\?v=\d+', rf'\1?v={CSS_VER}', new)
        new = sister_card.apply(new, lang, f)
        new = gift_hub.apply(new, lang, f, NAV, TR)
        if 'src="/header.js' not in new:
            new = new.replace('</body>', JS_TAG + '\n</body>', 1)
        if new != s:
            open(f, 'w', encoding='utf-8').write(new)
            changed += 1
    print(f'header: {changed} files updated, {len(files)} checked')

if __name__ == '__main__':
    main()
