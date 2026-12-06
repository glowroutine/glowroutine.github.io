#!/usr/bin/env python3
"""Renders TikTok-style Pinterest pins (1000x1500) from real Pexels photos.
1. Expands pins/new-pins-src.json (pexels id + hook + subtitle per pin) into
   pins/new-pins.json (title, description from the article meta description, link, board).
2. Renders every pin whose image is missing in pins/gen/. Photos come from
   images.pexels.com (free Pexels license).
Run by .github/workflows/pinterest-feed.yml before build_pin_feeds.py."""
import json, os, io, re, sys, time, html, urllib.request
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def expand():
    src = json.load(open(os.path.join(ROOT, "pins", "new-pins-src.json"), encoding="utf-8"))
    pins = []
    for n, (slug, rnd, pid, hook, sub) in enumerate(src["pins"], 1):
        board, topic = src["pages"][slug]
        try:
            t = open(os.path.join(ROOT, slug + ".html"), encoding="utf-8").read()
            m = re.search(r'name="description" content="([^"]*)', t)
            md = html.unescape(m.group(1)) if m else ""
        except OSError:
            md = ""
        pins.append({"image": f"n{n:03d}_{slug}-{rnd}.jpg", "pexels": pid, "hook": hook, "sub": sub,
                     "layout": "low" if n % 2 else "high",
                     "title": f"{topic}: {hook.rstrip('?.!')}"[:90] + src["brand_suffix"],
                     "description": f"{hook} {sub}. {md} {src['save_line']}"[:495],
                     "alt": f"{hook} {sub}", "link": f"{src['site']}/{slug}.html", "board": board})
    cfg = {"style": src["style"], "pins": pins}
    json.dump(cfg, open(os.path.join(ROOT, "pins", "new-pins.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return cfg

CFG = expand()
OUT = os.path.join(ROOT, "pins", "gen")
FONTS = os.path.join(ROOT, "pins", ".fonts")
W, H = 1000, 1500
ST = CFG["style"]
GF = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FONT_FILES = {"serif": "playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf",
              "semi": "poppins/Poppins-SemiBold.ttf",
              "reg": "poppins/Poppins-Regular.ttf"}
UA = {"User-Agent": "Mozilla/5.0 (pin renderer)"}

def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except Exception as e:
            err = e; time.sleep(2 + 3 * i)
    raise err

def font(kind, size):
    path = os.path.join(FONTS, os.path.basename(FONT_FILES[kind]).replace("%5B", "[").replace("%5D", "]"))
    if not os.path.exists(path):
        os.makedirs(FONTS, exist_ok=True)
        open(path, "wb").write(get(GF + FONT_FILES[kind]))
    f = ImageFont.truetype(path, size)
    if kind == "serif":
        try: f.set_variation_by_axes([700])
        except Exception: pass
    return f

def hexrgb(h): h = h.lstrip("#"); return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def wrap(draw, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def cover(img):
    img = img.convert("RGB"); s = max(W / img.width, H / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    x, y = (img.width - W) // 2, (img.height - H) // 2
    return img.crop((x, y, x + W, y + H))

def render(p, photo_bytes):
    img = cover(Image.open(io.BytesIO(photo_bytes)))
    top = p.get("layout", "low") == "high"
    # soft dark tint + gradient behind the text block (like the TikTok slides)
    tint = Image.new("L", (W, H), 0); g = ImageDraw.Draw(tint)
    for y in range(H):
        t = (1 - y / H) if top else (y / H)
        e = max(0.0, 1 - min(y, H - y) / 260)  # keep top pill / bottom button readable
        g.line([(0, y), (W, y)], fill=int(min(205, 60 + 120 * t ** 1.6 + 70 * e)))
    dark = Image.new("RGB", (W, H), (20, 16, 12))
    img = Image.composite(dark, img, tint)
    d = ImageDraw.Draw(img)
    accent, cream, ink = hexrgb(ST["accent"]), hexrgb(ST["cream"]), hexrgb(ST["ink"])
    # brand pill
    fb = font("semi", 30); lab = ST["brand"]
    tw = d.textlength(lab, font=fb)
    by = 90
    d.rounded_rectangle([64, by, 64 + tw + 56, by + 64], radius=32, fill=accent)
    d.text((64 + 28, by + 32), lab, font=fb, fill=(255, 255, 255), anchor="lm")
    # hook + subtitle
    size = 104
    while True:
        fh = font("serif", size); lines = wrap(d, p["hook"], fh, W - 140)
        if len(lines) <= 3 or size <= 72: break
        size -= 8
    fs = font("reg", 44); slines = wrap(d, p["sub"], fs, W - 140)
    lh, slh = int(size * 1.12), 58
    block = len(lines) * lh + 50 + len(slines) * slh
    y0 = 230 if top else H - 290 - block
    y = y0
    bottom = y
    for ln in lines:
        d.text((70 + 3, y + 3), ln, font=fh, fill=(0, 0, 0))
        d.text((70, y), ln, font=fh, fill=(255, 255, 255))
        bottom = d.textbbox((70, y), ln, font=fh)[3]; y += lh
    y = bottom + 22
    d.rectangle([72, y, 72 + 120, y + 8], fill=accent); y += 36
    for ln in slines:
        d.text((70, y), ln, font=fs, fill=cream); y += slh
    # call to action pill
    fc = font("semi", 34); cta = ST["cta"]
    cw = d.textlength(cta, font=fc)
    cy = H - 190
    d.rounded_rectangle([64, cy, 64 + cw + 100, cy + 84], radius=42, fill=(250, 248, 245))
    d.text((64 + 36, cy + 42), cta, font=fc, fill=ink, anchor="lm")
    d.text((64 + cw + 56, cy + 40), "›", font=font("semi", 44), fill=accent, anchor="lm")
    return img

def photo_url(pid):
    return f"https://images.pexels.com/photos/{pid}/pexels-photo-{pid}.jpeg?auto=compress&cs=tinysrgb&w=1400"

def main():
    os.makedirs(OUT, exist_ok=True)
    done = fail = 0
    limit = int(os.environ.get("RENDER_LIMIT", "400"))
    for p in CFG["pins"]:
        dst = os.path.join(OUT, p["image"])
        if os.path.exists(dst): continue
        if done >= limit: break
        try:
            img = render(p, get(photo_url(p["pexels"])))
            img.save(dst, "JPEG", quality=86, optimize=True, progressive=True); done += 1
        except Exception as e:
            fail += 1; print("FAILED", p["image"], p["pexels"], e, file=sys.stderr)
    print(f"rendered {done}, failed {fail}")

if __name__ == "__main__":
    if len(sys.argv) == 4:  # local preview: render_pins.py <photo.jpg> <pin-index> <out.jpg>
        p = CFG["pins"][int(sys.argv[2])]
        render(p, open(sys.argv[1], "rb").read()).save(sys.argv[3], quality=86)
    else:
        main()
