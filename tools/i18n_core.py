"""Shared helpers for GlowRoutine translations (tools/build_i18n.py)."""
import re, html
ATTR_RE = re.compile(r'\b(alt|aria-label|placeholder|title)="([^"]*)"')
SKIP_TAGS = ('script', 'style', 'canvas', 'svg')

def norm(s):
    return re.sub(r'\s+', ' ', html.unescape(s)).strip()

def translatable(s):
    return bool(re.search(r'[A-Za-z]{2}', s))

def body_region(src):
    """Part of the page that gets translated: everything after </header> up to the first <script src= at the end."""
    a = src.index('</header>') + len('</header>')
    b = src.index('</footer>') + len('</footer>')
    return a, b

def iter_parts(chunk):
    skip = None
    for p in re.split(r'(<[^>]+>)', chunk):
        if p.startswith('<'):
            t = re.match(r'</?([a-zA-Z0-9]+)', p)
            if t and t.group(1).lower() in SKIP_TAGS:
                if p.startswith('</'):
                    skip = None
                elif not p.endswith('/>'):
                    skip = t.group(1).lower()
            yield True, p, skip
        else:
            yield False, p, skip

def segments(src):
    out = []
    m = re.search(r'<title>(.*?)</title>', src, re.S); out.append(norm(m.group(1)))
    m = re.search(r'<meta name="description" content="([^"]*)"', src); out.append(norm(m.group(1)))
    banner = re.search(r'<div class="disclosure-banner">(.*?)</div>', src, re.S)
    chunks = [banner.group(0)] if banner else []
    a, b = body_region(src); chunks.append(src[a:b])
    for ch in chunks:
        for is_tag, p, skip in iter_parts(ch):
            if is_tag:
                for k, v in ATTR_RE.findall(p):
                    if translatable(v) and not v.startswith('http'): out.append(norm(v))
            elif not skip:
                n = norm(p)
                if translatable(n): out.append(n)
    seen = []
    for x in out:
        if x not in seen: seen.append(x)
    return seen
