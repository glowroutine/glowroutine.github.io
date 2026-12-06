"""Sister-site card (CozySmallSpace <-> GlowRoutine), inserted just above the footer of every page.

Called by tools/build_header.py (which the Build header Action runs on every push), so new and
rebuilt pages get it automatically. The block sits between <!-- sister-site --> markers and is
replaced on every run. The translation builders strip it before translating.
Same file in both repos; the site is picked from the repo folder (CNAME).
"""
import html, os, re

BLOCK_RE = re.compile(r'\n?<!-- sister-site -->.*?<!-- /sister-site -->\n?', re.S)
LANGS = ['de', 'fr', 'es', 'it', 'nl', 'pl', 'sv']

GLOW = 'https://glowroutinebeauty.com'
COZY = 'https://cozysmallspace.org'

# Card shown on CozySmallSpace pages, pointing to GlowRoutine
TO_GLOW = {
 'kicker': {'en': 'Our sister site', 'de': 'Unsere Schwesterseite', 'fr': 'Notre site partenaire', 'es': 'Nuestro sitio hermano', 'it': 'Il nostro sito gemello', 'nl': 'Onze zustersite', 'pl': 'Nasza siostrzana strona', 'sv': 'Vår systersajt'},
 'title': {'en': 'GlowRoutine: beauty tech & self-care, honestly compared',
           'de': 'GlowRoutine: Beauty-Tech & Selfcare, ehrlich verglichen',
           'fr': 'GlowRoutine : beauté tech et bien-être, comparés honnêtement',
           'es': 'GlowRoutine: belleza tech y autocuidado, comparados con honestidad',
           'it': 'GlowRoutine: beauty tech e self-care, confrontati con onestà',
           'nl': 'GlowRoutine: beautytech & selfcare, eerlijk vergeleken',
           'pl': 'GlowRoutine: beauty tech i self-care, uczciwie porównane',
           'sv': 'GlowRoutine: skönhetsteknik & egenvård, ärligt jämfört'},
 'desc': {'en': 'LED masks, premium hair tools, gel nail lamps and at-home spa picks, researched the same honest way as our home finds.',
          'de': 'LED-Masken, Premium-Haartools, Nagellampen und Spa für zu Hause, genauso ehrlich recherchiert wie unsere Wohnideen.',
          'fr': 'Masques LED, appareils coiffants premium, lampes à ongles et spa maison, sélectionnés avec la même honnêteté que nos trouvailles déco.',
          'es': 'Mascarillas LED, herramientas de peinado premium, lámparas de uñas y spa en casa, investigados con la misma honestidad que nuestras ideas para el hogar.',
          'it': 'Maschere LED, strumenti per capelli premium, lampade per unghie e spa in casa, scelti con la stessa onestà delle nostre idee per la casa.',
          'nl': 'LED-maskers, premium haartools, nagellampen en spa voor thuis, net zo eerlijk onderzocht als onze woonvondsten.',
          'pl': 'Maski LED, profesjonalne urządzenia do włosów, lampy do paznokci i domowe spa, wybrane równie uczciwie jak nasze produkty do domu.',
          'sv': 'LED-masker, premiumhårverktyg, nagellampor och spa hemma, lika ärligt researchade som våra hemfynd.'},
 'cta': {'en': 'Visit GlowRoutine', 'de': 'Zu GlowRoutine', 'fr': 'Découvrir GlowRoutine', 'es': 'Visitar GlowRoutine', 'it': 'Visita GlowRoutine', 'nl': 'Naar GlowRoutine', 'pl': 'Odwiedź GlowRoutine', 'sv': 'Besök GlowRoutine'},
 'gift_title': {'en': "Shopping for her? Beauty gifts she'll actually use",
                'de': 'Geschenk für sie? Beauty-Geschenke, die sie wirklich nutzt',
                'fr': 'Un cadeau pour elle ? Des cadeaux beauté qu\'elle utilisera vraiment'},
 'gift_desc': {'en': 'Our sister site GlowRoutine has a gift guide with LED masks, silk pillowcases, premium hair tools and spa sets, in three price tiers.',
               'de': 'Auf unserer Schwesterseite GlowRoutine findest du einen Geschenkratgeber mit LED-Masken, Seidenkissen, Premium-Haartools und Spa-Sets in drei Preisklassen (auf Englisch).',
               'fr': 'Notre site partenaire GlowRoutine propose un guide cadeaux avec masques LED, taies en soie, appareils coiffants premium et coffrets spa, en trois gammes de prix (en anglais).'},
 'gift_cta': {'en': 'See the beauty gift guide', 'de': 'Zum Beauty-Geschenkratgeber', 'fr': 'Voir le guide cadeaux beauté'},
 'img': '/sister-glow.jpg',
 'alt': {'en': 'Woman doing her skincare routine by a sunny window', 'de': 'Frau bei ihrer Hautpflege an einem sonnigen Fenster', 'fr': 'Femme faisant sa routine de soin près d\'une fenêtre ensoleillée', 'es': 'Mujer haciendo su rutina de cuidado junto a una ventana soleada', 'it': 'Donna che fa la skincare vicino a una finestra soleggiata', 'nl': 'Vrouw die haar huidverzorging doet bij een zonnig raam', 'pl': 'Kobieta pielęgnująca skórę przy słonecznym oknie', 'sv': 'Kvinna som gör sin hudvård vid ett soligt fönster'},
 'base': GLOW,
}

# Card shown on GlowRoutine pages, pointing to CozySmallSpace
TO_COZY = {
 'kicker': TO_GLOW['kicker'],
 'title': {'en': 'CozySmallSpace: smart, cozy picks for small homes',
           'de': 'CozySmallSpace: clevere, gemütliche Ideen für kleine Wohnungen',
           'fr': 'CozySmallSpace : des choix malins et cosy pour les petits espaces',
           'es': 'CozySmallSpace: ideas acogedoras e inteligentes para casas pequeñas',
           'it': 'CozySmallSpace: idee furbe e accoglienti per case piccole',
           'nl': 'CozySmallSpace: slimme, gezellige keuzes voor kleine woningen',
           'pl': 'CozySmallSpace: sprytne i przytulne pomysły do małych mieszkań',
           'sv': 'CozySmallSpace: smarta, mysiga val för små hem'},
 'desc': {'en': 'Storage, furniture, lighting and cozy upgrades for apartments and small rooms, researched the same honest way as our beauty picks.',
          'de': 'Stauraum, Möbel, Licht und gemütliche Upgrades für Wohnungen und kleine Räume, genauso ehrlich recherchiert wie unsere Beauty-Tipps.',
          'fr': 'Rangement, meubles, éclairage et petites touches cosy pour appartements et petites pièces, sélectionnés avec la même honnêteté que nos choix beauté.',
          'es': 'Almacenaje, muebles, iluminación y mejoras acogedoras para pisos y habitaciones pequeñas, investigados con la misma honestidad que nuestras recomendaciones de belleza.',
          'it': 'Contenitori, mobili, luci e tocchi accoglienti per appartamenti e stanze piccole, scelti con la stessa onestà dei nostri consigli beauty.',
          'nl': 'Opbergen, meubels, verlichting en gezellige upgrades voor appartementen en kleine kamers, net zo eerlijk onderzocht als onze beautykeuzes.',
          'pl': 'Przechowywanie, meble, oświetlenie i przytulne dodatki do mieszkań i małych pokoi, wybrane równie uczciwie jak nasze produkty beauty.',
          'sv': 'Förvaring, möbler, belysning och mysiga uppgraderingar för lägenheter och små rum, lika ärligt researchade som våra skönhetsval.'},
 'cta': {'en': 'Visit CozySmallSpace', 'de': 'Zu CozySmallSpace', 'fr': 'Découvrir CozySmallSpace', 'es': 'Visitar CozySmallSpace', 'it': 'Visita CozySmallSpace', 'nl': 'Naar CozySmallSpace', 'pl': 'Odwiedź CozySmallSpace', 'sv': 'Besök CozySmallSpace'},
 'gift_title': {'en': 'Need a gift for the home too?'},
 'gift_desc': {'en': 'Our sister site CozySmallSpace has cozy home and housewarming gift ideas for renters and small apartments, in three price tiers.'},
 'gift_cta': {'en': 'See the home gift guide'},
 'img': '/sister-cozy.jpg',
 'alt': {'en': 'Warm bedroom corner with a glowing rattan lamp', 'de': 'Gemütliche Schlafzimmerecke mit leuchtender Rattanlampe', 'fr': 'Coin chambre chaleureux avec une lampe en rotin allumée', 'es': 'Rincón de dormitorio acogedor con una lámpara de ratán encendida', 'it': 'Angolo camera accogliente con una lampada in rattan accesa', 'nl': 'Warme slaapkamerhoek met een brandende rotan lamp', 'pl': 'Przytulny kącik sypialni ze świecącą rattanową lampą', 'sv': 'Mysigt sovrumshörn med en tänd rottinglampa'},
 'base': COZY,
}

# Gift guide pairs: page here -> matching gift guide on the sister site
GIFTS_COZY = {  # on Cozy
 'gifts-for-renters-small-apartments': 'beauty-self-care-gifts-for-her',
 'housewarming-gifts-small-apartments': 'beauty-self-care-gifts-for-her',
 'valentines-day-gifts-cozy-home': 'valentines-day-beauty-gifts-for-her',
 'de/geschenke-fuer-mieter-kleine-wohnung': 'beauty-self-care-gifts-for-her',
 'de/geschenke-zum-einzug': 'beauty-self-care-gifts-for-her',
 'de/valentinstag-geschenke-gemuetlich': 'valentines-day-beauty-gifts-for-her',
 'fr/idees-cadeaux-petit-appartement': 'beauty-self-care-gifts-for-her',
 'fr/cadeaux-pendaison-cremaillere': 'beauty-self-care-gifts-for-her',
 'fr/cadeaux-saint-valentin-cocooning': 'valentines-day-beauty-gifts-for-her',
}
GIFTS_GLOW = {  # on Glow
 'beauty-self-care-gifts-for-her': 'housewarming-gifts-small-apartments',
 'birthday-gifts-for-her-beauty': 'gifts-for-renters-small-apartments',
 'valentines-day-beauty-gifts-for-her': 'valentines-day-gifts-cozy-home',
}

STYLE = '''<style>
.sister-card{max-width:1180px;margin:56px auto 48px;padding:0 24px}
.sister-card a.sc-in{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);align-items:center;gap:0;background:%(bg)s;border:1px solid %(line)s;border-radius:22px;overflow:hidden;text-decoration:none;color:inherit;box-shadow:0 14px 40px -24px rgba(40,30,30,.35);transition:transform .2s ease,box-shadow .2s ease}
.sister-card a.sc-in:hover{transform:translateY(-3px);box-shadow:0 22px 48px -24px rgba(40,30,30,.45)}
.sister-card img{display:block;width:100%%;height:100%%;min-height:240px;max-height:320px;object-fit:cover}
.sister-card .sc-txt{padding:32px 40px}
.sister-card .sc-kick{font-size:12px;letter-spacing:.16em;text-transform:uppercase;font-weight:700;color:%(accent)s;margin:0 0 10px}
.sister-card .sc-title{font-family:%(font)s;font-size:clamp(24px,2.4vw,32px);line-height:1.15;margin:0 0 12px;color:%(ink)s;font-weight:600}
.sister-card .sc-desc{font-size:16px;line-height:1.6;margin:0 0 20px;color:%(muted)s}
.sister-card .sc-cta{display:inline-block;background:%(accent)s;color:#fff;font-weight:600;font-size:15px;padding:12px 22px;border-radius:999px}
@media (max-width:760px){.sister-card a.sc-in{grid-template-columns:1fr}.sister-card img{min-height:0;max-height:220px}.sister-card .sc-txt{padding:24px 22px}}
</style>'''

THEME = {
 'glow': {'bg': '#f6efe7', 'line': '#e8e1d8', 'accent': '#a85a39', 'ink': '#2b2620', 'muted': '#5e554d', 'font': '"Cormorant Garamond",Georgia,serif'},   # card on Glow (Cozy colors, Glow font)
 'cozy': {'bg': '#fdf0f3', 'line': '#f0d9e0', 'accent': '#b14e6c', 'ink': '#2b2126', 'muted': '#5e4f55', 'font': '"Fraunces",Georgia,serif'},  # card on Cozy (Glow colors, Cozy font)
}

def site():
    here = os.getcwd()
    cname = open('CNAME').read().strip() if os.path.exists('CNAME') else ''
    if 'glow' in cname or 'glow' in here.lower():
        return 'glow'
    return 'cozy'

def pick(d, lang):
    return d.get(lang) or d['en']

def card(path, lang):
    me = site()
    cfg = TO_COZY if me == 'glow' else TO_GLOW
    gifts = GIFTS_GLOW if me == 'glow' else GIFTS_COZY
    key = path[:-5] if path.endswith('.html') else path
    gift = gifts.get(key)
    if gift and lang in cfg['gift_title']:
        href = f"{cfg['base']}/{gift}.html"
        title, desc, cta = (pick(cfg['gift_title'], lang), pick(cfg['gift_desc'], lang), pick(cfg['gift_cta'], lang))
    else:
        href = cfg['base'] + ('/' if lang == 'en' else f'/{lang}/')
        title, desc, cta = pick(cfg['title'], lang), pick(cfg['desc'], lang), pick(cfg['cta'], lang)
    e = lambda s: html.escape(s, quote=True)
    return ('<!-- sister-site -->\n' + STYLE % THEME[me] + '\n'
            f'<aside class="sister-card" aria-label="{e(pick(cfg["kicker"], lang))}">'
            f'<a class="sc-in" href="{href}">'
            f'<img src="{cfg["img"]}" alt="{e(pick(cfg["alt"], lang))}" loading="lazy" decoding="async" width="800" height="600">'
            f'<div class="sc-txt"><p class="sc-kick">{e(pick(cfg["kicker"], lang))}</p>'
            f'<p class="sc-title">{e(title)}</p><p class="sc-desc">{e(desc)}</p>'
            f'<span class="sc-cta">{e(cta)} →</span></div></a></aside>\n<!-- /sister-site -->\n')

FOOTER_RE = re.compile(r'<footer class="site-footer')

def apply(s, lang, path):
    """Return page source with the sister card placed right before the site footer."""
    s = BLOCK_RE.sub('\n', s)
    m = FOOTER_RE.search(s)
    if not m:
        return s
    return s[:m.start()] + card(path, lang) + s[m.start():]

def strip(s):
    return BLOCK_RE.sub('\n', s)
