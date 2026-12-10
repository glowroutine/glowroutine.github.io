#!/usr/bin/env python3
"""Speed optimizer for this static site (safe to run again and again).

What it does, without changing how the site looks:
  * makes small WebP copies of every local photo used on a page (in /webp/),
    and lets the browser pick the right size (srcset) for phone or desktop;
  * photos lower on the page load only when you scroll to them (lazy);
  * CSS background photos (cards, thumbnails) load lazily and in WebP;
  * Google Fonts no longer block the first paint;
  * pages are prepared in the background when a visitor hovers / starts
    tapping a link (Speculation Rules), so page changes feel instant.

Run from the repo root:  python tools/optimize_perf.py
"""
import os
import re
import json
import hashlib
import sys
from urllib.parse import urlsplit

from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT_DIR = "webp"
WIDTHS = [480, 800, 1200]
QUALITY = 78
SKIP_DIRS = {".git", ".github", "tools", "node_modules", OUT_DIR}
SITE_HOSTS = {"cozysmallspace.org", "www.cozysmallspace.org",
              "glowroutinebeauty.com", "www.glowroutinebeauty.com",
              "cozysmallspace.github.io", "glowroutine.github.io"}
IMG_EXT = (".jpg", ".jpeg", ".png")
SIZES_DEFAULT = "(max-width: 900px) 100vw, 760px"
SIZES_SMALL = "(max-width: 600px) 100vw, 400px"

_variant_cache = {}
MANIFEST = os.path.join(ROOT, OUT_DIR, "manifest.json")
try:
    with open(MANIFEST) as _f:
        manifest = json.load(_f)
except Exception:
    manifest = {}
stats = {"webp_new": 0, "img": 0, "lazy": 0, "bg": 0, "font": 0, "nav": 0, "pages": 0}


def repo_path(src, page_rel_dir):
    """Map an <img src> to a file path relative to the repo root, or None."""
    src = src.replace("&amp;", "&")
    parts = urlsplit(src)
    if parts.scheme in ("http", "https"):
        if parts.netloc.lower() not in SITE_HOSTS:
            return None
    elif parts.scheme or src.startswith("data:") or src.startswith("//"):
        return None
    path = parts.path
    if not path.lower().endswith(IMG_EXT):
        return None
    if path.startswith("/"):
        rel = path.lstrip("/")
    else:
        rel = os.path.normpath(os.path.join(page_rel_dir, path)).replace("\\", "/")
    if rel.startswith(".."):
        return None
    if not os.path.isfile(os.path.join(ROOT, rel)):
        return None
    return rel


def variants(rel):
    """Create (if needed) WebP copies and return [(url, width), ...]."""
    if rel in _variant_cache:
        return _variant_cache[rel]
    src_file = os.path.join(ROOT, rel)
    base = os.path.splitext(rel)[0]
    out = []
    with open(src_file, "rb") as _f:
        digest = hashlib.sha1(_f.read()).hexdigest()
    fresh = manifest.get(rel) != digest
    try:
        with Image.open(src_file) as im:
            ow, oh = im.size
            widths = [w for w in WIDTHS if w < ow] + [ow if ow <= 1600 else 1600]
            widths = sorted(set(widths))
            for w in widths:
                dest_rel = f"{OUT_DIR}/{base}-{w}.webp"
                dest = os.path.join(ROOT, dest_rel)
                if fresh or not os.path.isfile(dest):
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    img = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
                    if w != ow:
                        img = img.resize((w, round(oh * w / ow)), Image.LANCZOS)
                    img.save(dest, "WEBP", quality=QUALITY, method=6)
                    stats["webp_new"] += 1
                out.append(("/" + dest_rel, w))
        manifest[rel] = digest
    except Exception as e:  # unreadable image: leave the tag alone
        print("skip", rel, e, file=sys.stderr)
        out = []
    _variant_cache[rel] = out
    return out


def pexels_variants(src):
    if "images.pexels.com" not in src or "w=" not in src:
        return []
    return [(re.sub(r"([?&](?:amp;)?)w=\d+", lambda m: m.group(1) + f"w={w}", src), w)
            for w in (480, 800, 1200, 1600)]


def get_attr(tag, name):
    m = re.search(r'\s%s\s*=\s*"([^"]*)"' % re.escape(name), tag)
    return m.group(1) if m else None


def add_attr(tag, text):
    return re.sub(r"\s*/?>$", lambda m: " " + text + m.group(0).lstrip(), tag, count=1)


def fix_img(tag, page_dir):
    if re.search(r"\s(srcset|data-srcset)\s*=", tag):
        return tag
    lazy_slide = False
    src = get_attr(tag, "src")
    if src is None:
        src = get_attr(tag, "data-src")
        lazy_slide = src is not None
    if not src:
        return tag
    rel = repo_path(src, page_dir)
    vs = variants(rel) if rel else pexels_variants(src)
    new = tag
    if vs:
        srcset = ", ".join(f"{u} {w}w" for u, w in vs)
        width = get_attr(tag, "width")
        sizes = SIZES_SMALL if (width and width.isdigit() and int(width) <= 400) else SIZES_DEFAULT
        if get_attr(tag, "sizes"):
            sizes = None
        attr = ("data-srcset" if lazy_slide else "srcset") + f'="{srcset}"'
        if sizes:
            attr += (' data-sizes' if lazy_slide else ' sizes') + f'="{sizes}"'
        new = add_attr(new, attr)
        stats["img"] += 1
    cls = get_attr(tag, "class") or ""
    if (not re.search(r"\s(loading|fetchpriority)\s*=", tag) and "hero" not in cls
            and not lazy_slide):
        new = add_attr(new, 'loading="lazy"')
        stats["lazy"] += 1
    if not re.search(r"\sdecoding\s*=", new):
        new = add_attr(new, 'decoding="async"')
    return new


BG_RE = re.compile(r"""style="([^"]*?)background-image\s*:\s*url\((['"]?)([^'")]+)\2\)\s*;?([^"]*)\"""")


def fix_bg(m, page_dir):
    before, _, url, after = m.group(1), m.group(2), m.group(3), m.group(4)
    rel = repo_path(url, page_dir)
    vs = variants(rel) if rel else pexels_variants(url)
    if not vs:
        return m.group(0)
    stats["bg"] += 1
    rest = (before + after).strip().strip(";").strip()
    style = f' style="{rest}"' if rest else ""
    bgset = ", ".join(f"{u} {w}w" for u, w in vs)
    return f'data-bg="{url}" data-bgset="{bgset}"' + style


FONT_RE = re.compile(r'(?<!<noscript>)<link rel="stylesheet" href="(https://fonts\.googleapis\.com/css2\?[^"]+)">')
# repairs an earlier bug that nested the <noscript> fallback repeatedly
FONT_NEST_RE = re.compile(r'(?:<link rel="preload" as="style" href="(https://fonts\.googleapis\.com/css2\?[^"]+)" onload="[^"]*"><noscript>)+'
                          r'<link rel="stylesheet" href="\1"></noscript>(?:</noscript>)*')


def fix_fonts(html):
    html = FONT_NEST_RE.sub(lambda m: (f'<link rel="preload" as="style" href="{m.group(1)}" onload="this.onload=null;this.rel=\'stylesheet\'">'
                                       f'<noscript><link rel="stylesheet" href="{m.group(1)}"></noscript>'), html)
    def rep(m):
        stats["font"] += 1
        href = m.group(1)
        return (f'<link rel="preload" as="style" href="{href}" onload="this.onload=null;this.rel=\'stylesheet\'">'
                f'<noscript><link rel="stylesheet" href="{href}"></noscript>')
    return FONT_RE.sub(rep, html)


SLIDE_OLD = "if (s.dataset.src && !s.getAttribute('src')) s.src = s.dataset.src;"
SLIDE_NEW = ("if (s.dataset.src && !s.getAttribute('src')) { if (s.dataset.srcset) { s.sizes = s.dataset.sizes || ''; "
             "s.srcset = s.dataset.srcset; } s.src = s.dataset.src; }")

NAV_SNIPPET = """<script type="speculationrules" id="perf-spec">{"prerender":[{"where":{"and":[{"href_matches":"/*"},{"not":{"href_matches":"/admin*"}}]},"eagerness":"moderate"}],"prefetch":[{"where":{"and":[{"href_matches":"/*"},{"not":{"href_matches":"/admin*"}}]},"eagerness":"conservative"}]}</script>
<script id="perf-js">(function(){
var d=document,W=window;
function pick(el){var set=(el.getAttribute('data-bgset')||'').split(','),need=(el.offsetWidth||400)*(W.devicePixelRatio||1),best='',bw=0;
set.forEach(function(s){var p=s.trim().split(/\\s+/),w=parseInt(p[1],10);if(!p[0])return;if(!best||(bw<need&&w>bw)||(w>=need&&w<bw)){best=p[0];bw=w;}});return best;}
var webp=(function(){try{return d.createElement('canvas').toDataURL('image/webp').indexOf('data:image/webp')===0;}catch(e){return false;}})();
function load(el){if(el.__bg)return;el.__bg=1;var u=webp?pick(el):'';el.style.backgroundImage="url('"+(u||el.getAttribute('data-bg'))+"')";}
var els=[].slice.call(d.querySelectorAll('[data-bgset]'));
if('IntersectionObserver' in W){var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){load(e.target);io.unobserve(e.target);}});},{rootMargin:'600px 0px'});
els.forEach(function(el){io.observe(el);});
d.addEventListener('scroll',function(e){var t=e.target;if(t&&t.querySelectorAll)[].forEach.call(t.querySelectorAll('[data-bgset]'),load);},true);
}else{els.forEach(load);}
var spec=HTMLScriptElement.supports&&HTMLScriptElement.supports('speculationrules');
if(!spec){var done={};function pf(e){var a=e.target.closest&&e.target.closest('a[href]');if(!a||a.origin!==location.origin||a.pathname===location.pathname||/^\\/admin/.test(a.pathname)||done[a.href])return;done[a.href]=1;var l=d.createElement('link');l.rel='prefetch';l.href=a.href;d.head.appendChild(l);}
d.addEventListener('touchstart',pf,{passive:true,capture:true});d.addEventListener('mouseover',pf,{passive:true,capture:true});}
})();</script>
"""


def process(path):
    rel_file = os.path.relpath(path, ROOT).replace("\\", "/")
    page_dir = os.path.dirname(rel_file)
    with open(path, encoding="utf-8") as f:
        html = f.read()
    orig = html
    if "<body" not in html.lower():
        return
    html = re.sub(r"<img\b[^>]*>", lambda m: fix_img(m.group(0), page_dir), html)
    html = BG_RE.sub(lambda m: fix_bg(m, page_dir), html)
    html = fix_fonts(html)
    if SLIDE_OLD in html:
        html = html.replace(SLIDE_OLD, SLIDE_NEW)
    if 'id="perf-js"' not in html and "</body>" in html and not rel_file.startswith("admin"):
        html = html.replace("</body>", NAV_SNIPPET + "</body>", 1)
        stats["nav"] += 1
    if html != orig:
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        stats["pages"] += 1


def main():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            if fn.endswith(".html"):
                process(os.path.join(dirpath, fn))
    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    with open(MANIFEST, "w") as f:
        json.dump(manifest, f, indent=0, sort_keys=True)
    print("optimize_perf:", stats)


if __name__ == "__main__":
    main()
