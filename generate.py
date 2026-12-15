#!/usr/bin/env python3
"""
Animated "contribution squares" GitHub profile generator.

Usage:
    pip install pillow
    python generate.py                 # uses config.json
    python generate.py --photo me.jpg  # pixelate your own photo

Outputs dark + light versions of every SVG in ./assets and writes README.md.
If no photo is given, it tries https://github.com/<username>.png.
"""
import argparse, io, json, math, random, urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"

PALETTES = {
    "green": {"light": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"], "light_accent": "#1a7f37",
              "dark": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"], "dark_accent": "#3fb950"},
    "pink":  {"light": ["#ebedf0", "#ffd3e6", "#ff9cc8", "#f2559a", "#c2185b"], "light_accent": "#d6337a",
              "dark": ["#161b22", "#4d1631", "#8e1f56", "#e0457f", "#ff85bd"], "dark_accent": "#ff6fae"},
}
THEMES = {
    "light": {
        "levels": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
        "text": "#1f2328", "muted": "#656d76", "border": "#d0d7de",
        "card": "#ffffff", "accent": "#1a7f37",
    },
    "dark": {
        "levels": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
        "text": "#e6edf3", "muted": "#9198a1", "border": "#30363d",
        "card": "#0d1117", "accent": "#3fb950",
    },
}
W = 860  # width of every SVG (fits the GitHub README column)
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"

# ---------- 7-row pixel font (same height as a contribution graph) ----------
FONT = {
 "A":[".###.","#...#","#...#","#####","#...#","#...#","#...#"],
 "B":["####.","#...#","#...#","####.","#...#","#...#","####."],
 "C":[".###.","#...#","#....","#....","#....","#...#",".###."],
 "D":["####.","#...#","#...#","#...#","#...#","#...#","####."],
 "E":["#####","#....","#....","####.","#....","#....","#####"],
 "F":["#####","#....","#....","####.","#....","#....","#...."],
 "G":[".###.","#...#","#....","#.###","#...#","#...#",".####"],
 "H":["#...#","#...#","#...#","#####","#...#","#...#","#...#"],
 "I":["###",".#.",".#.",".#.",".#.",".#.","###"],
 "J":["..###","...#.","...#.","...#.","#..#.","#..#.",".##.."],
 "K":["#...#","#..#.","#.#..","##...","#.#..","#..#.","#...#"],
 "L":["#....","#....","#....","#....","#....","#....","#####"],
 "M":["#...#","##.##","#.#.#","#.#.#","#...#","#...#","#...#"],
 "N":["#...#","#...#","##..#","#.#.#","#..##","#...#","#...#"],
 "O":[".###.","#...#","#...#","#...#","#...#","#...#",".###."],
 "P":["####.","#...#","#...#","####.","#....","#....","#...."],
 "Q":[".###.","#...#","#...#","#...#","#.#.#","#..#.",".##.#"],
 "R":["####.","#...#","#...#","####.","#.#..","#..#.","#...#"],
 "S":[".####","#....","#....",".###.","....#","....#","####."],
 "T":["#####","..#..","..#..","..#..","..#..","..#..","..#.."],
 "U":["#...#","#...#","#...#","#...#","#...#","#...#",".###."],
 "V":["#...#","#...#","#...#","#...#","#...#",".#.#.","..#.."],
 "W":["#...#","#...#","#...#","#.#.#","#.#.#","#.#.#",".#.#."],
 "X":["#...#","#...#",".#.#.","..#..",".#.#.","#...#","#...#"],
 "Y":["#...#","#...#",".#.#.","..#..","..#..","..#..","..#.."],
 "Z":["#####","....#","...#.","..#..",".#...","#....","#####"],
 "0":[".###.","#...#","#..##","#.#.#","##..#","#...#",".###."],
 "1":["..#..",".##..","..#..","..#..","..#..","..#..",".###."],
 "2":[".###.","#...#","....#","...#.","..#..",".#...","#####"],
 "3":["#####","...#.","..#..","...#.","....#","#...#",".###."],
 "4":["...#.","..##.",".#.#.","#..#.","#####","...#.","...#."],
 "5":["#####","#....","####.","....#","....#","#...#",".###."],
 "6":["..##.",".#...","#....","####.","#...#","#...#",".###."],
 "7":["#####","....#","...#.","..#..",".#...",".#...",".#..."],
 "8":[".###.","#...#","#...#",".###.","#...#","#...#",".###."],
 "9":[".###.","#...#","#...#",".####","....#","...#.",".##.."],
 " ":["..","..","..","..","..","..",".."],
 "-":["...","...","...","###","...","...","..."],
 ".":[".",".",".",".",".",".","#"],
 "!":["#","#","#","#","#",".","#"],
}

def text_pixels(text):
    """Return list of (col,row) lit cells and total width in cells."""
    cells, x = [], 0
    for ch in text.upper():
        glyph = FONT.get(ch, FONT[" "])
        for r, row in enumerate(glyph):
            for c, v in enumerate(row):
                if v == "#":
                    cells.append((x + c, r))
        x += len(glyph[0]) + 1
    return cells, max(x - 1, 0)

POP_CSS = """
.p{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .45s cubic-bezier(.2,.9,.3,1.4) forwards}
@keyframes pop{0%{opacity:0;transform:scale(.2)}100%{opacity:1;transform:scale(1)}}
.f{opacity:0;animation:fade .6s ease-out forwards}
@keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.glow{animation:glow 3.2s ease-in-out infinite}
@keyframes glow{0%,100%{opacity:1}50%{opacity:.55}}
"""

def svg(w, h, body, css=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}"><style>{POP_CSS}{css}</style>{body}</svg>')

# ---------------------------------------------------------------- header
def header(cfg, t):
    lv = t["levels"]
    cells, tw = text_pixels(cfg["name"])
    cols = max(53, tw + 6)
    step = 15.5; size = 12
    gx0 = 40
    grid_w = cols * step
    scale = min(1, (W - gx0 - 10) / grid_w)
    step *= scale; size *= scale
    gy0 = 46
    off = (cols - tw) // 2
    lit = {(c + off, r) for c, r in cells}
    rnd = random.Random(7)
    out = []
    total = rnd.randint(900, 1800)
    out.append(f'<text x="{gx0}" y="22" fill="{t["text"]}" font-family="{SANS}" font-size="14" class="f">'
               f'{total:,} contributions in the last year</text>')
    months = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
    for i in range(12):
        x = gx0 + i * (cols * step / 12)
        out.append(f'<text x="{x:.1f}" y="{gy0-8}" fill="{t["muted"]}" font-family="{SANS}" font-size="11">{months[i]}</text>')
    for r, d in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        out.append(f'<text x="4" y="{gy0 + r*step + size-2:.1f}" fill="{t["muted"]}" font-family="{SANS}" font-size="11">{d}</text>')
    for c in range(cols):
        for r in range(7):
            x, y = gx0 + c * step, gy0 + r * step
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="2" fill="{lv[0]}"/>')
            if (c, r) in lit:
                level = 4 if rnd.random() > .25 else 3
                delay = 0.4 + (c - off) * 0.07 + r * 0.02 + rnd.random() * 0.05
                out.append(f'<rect class="p" style="animation-delay:{delay:.2f}s" x="{x:.1f}" y="{y:.1f}" '
                           f'width="{size:.1f}" height="{size:.1f}" rx="2" fill="{lv[level]}"/>')
            elif rnd.random() < 0.13:
                level = 1 if rnd.random() < .8 else 2
                delay = rnd.random() * 0.8
                out.append(f'<rect class="p" style="animation-delay:{delay:.2f}s" x="{x:.1f}" y="{y:.1f}" '
                           f'width="{size:.1f}" height="{size:.1f}" rx="2" fill="{lv[level]}"/>')
    gy1 = gy0 + 7 * step
    end = 0.4 + tw * 0.07 + 0.4
    # legend
    lx = gx0 + cols * step - 5 * step - 70
    out.append(f'<text x="{lx}" y="{gy1+18:.1f}" fill="{t["muted"]}" font-family="{SANS}" font-size="11">Less</text>')
    for i in range(5):
        out.append(f'<rect x="{lx+30+i*step:.1f}" y="{gy1+8:.1f}" width="{size:.1f}" height="{size:.1f}" rx="2" fill="{lv[i]}"/>')
    out.append(f'<text x="{lx+34+5*step:.1f}" y="{gy1+18:.1f}" fill="{t["muted"]}" font-family="{SANS}" font-size="11">More</text>')
    out.append(f'<text x="{W/2}" y="{gy1+50:.1f}" text-anchor="middle" fill="{t["text"]}" font-family="{MONO}" '
               f'font-size="15" class="f" style="animation-delay:{end:.2f}s">{escape(cfg["tagline"])}</text>')
    return svg(W, int(gy1 + 66), "".join(out))

# ---------------------------------------------------------------- avatar → pixels
def load_photo(cfg, photo_arg):
    from PIL import Image, ImageOps
    src = photo_arg or cfg.get("photo")
    data = None
    if src:
        data = Path(src).read_bytes()
    elif cfg.get("username") and "YOUR_" not in cfg["username"]:
        try:
            data = urllib.request.urlopen(f"https://github.com/{cfg['username']}.png?size=200", timeout=10).read()
        except Exception as e:
            print("  ! could not download GitHub avatar:", e)
    if data is None:
        print("  ! no photo found: using a placeholder (pass --photo me.jpg)")
        img = Image.new("L", (200, 200), 0)
        px = img.load()
        for y in range(200):
            for x in range(200):  # simple head-and-shoulders silhouette
                head = ((x-100)/42)**2 + ((y-78)/50)**2 < 1
                body = ((x-100)/80)**2 + ((y-215)/75)**2 < 1
                px[x, y] = 220 if (head or body) else 40
        return img
    img = Image.open(io.BytesIO(data)).convert("L")
    img = ImageOps.fit(img, (200, 200))
    return ImageOps.autocontrast(img, cutoff=2)

def avatar_group(img, t, x0, y0, n=26, size=7.2, gap=1.6, start=0.3):
    lv = t["levels"]
    small = img.resize((n, n))
    px = small.load()
    dark = t is THEMES["dark"]
    cells = []
    for y in range(n):
        for x in range(n):
            if math.hypot(x - n/2 + .5, y - n/2 + .5) > n/2:
                continue
            v = px[x, y] / 255
            lvl = round((v if dark else 1 - v) * 4)
            cells.append((x, y, lvl))
    rnd = random.Random(3)
    rnd.shuffle(cells)
    out = []
    for i, (x, y, lvl) in enumerate(cells):
        delay = start + i / len(cells) * 2.2
        out.append(f'<rect class="p" style="animation-delay:{delay:.2f}s" x="{x0+x*(size+gap):.1f}" '
                   f'y="{y0+y*(size+gap):.1f}" width="{size}" height="{size}" rx="1.5" fill="{lv[lvl]}"/>')
    return "".join(out), n * (size + gap)

# ---------------------------------------------------------------- card frame that builds itself
def card_frame(t, x, y, w, h, start=0.0, dur=1.2, step=10):
    """Rounded border + a ring of small squares that light up around it."""
    lv = t["levels"]
    out = [f'<rect class="f" style="animation-delay:{start:.2f}s" x="{x}" y="{y}" width="{w}" height="{h}" '
           f'rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>']
    pts = []
    for i in range(int(w // step)): pts.append((x + i*step + 4, y + 5))
    for i in range(int(h // step)): pts.append((x + w - 9, y + i*step + 4))
    for i in range(int(w // step)): pts.append((x + w - i*step - 9, y + h - 9))
    for i in range(int(h // step)): pts.append((x + 5, y + h - i*step - 9))
    pts = pts[::3]
    for i, (px, py) in enumerate(pts):
        d = start + i / len(pts) * dur
        lvl = 1 + (i % 4)
        out.append(f'<rect class="p" style="animation-delay:{d:.2f}s" x="{px:.1f}" y="{py:.1f}" width="4" height="4" '
                   f'rx="1" fill="{lv[lvl]}" opacity=".9"/>')
    return "".join(out)

def section_title(t, text, x, y, delay):
    lv = t["levels"]
    sq = "".join(f'<rect class="p" style="animation-delay:{delay+i*.08:.2f}s" x="{x+i*12}" y="{y-11}" '
                 f'width="10" height="10" rx="2" fill="{lv[i+2]}"/>' for i in range(3))
    return sq + (f'<text class="f" style="animation-delay:{delay+.25:.2f}s" x="{x+44}" y="{y}" fill="{t["text"]}" '
                 f'font-family="{SANS}" font-size="20" font-weight="600">{escape(text)}</text>')

def wrap(text, max_chars):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        if len(cur) + len(w_) + 1 > max_chars and cur:
            lines.append(cur); cur = w_
        else:
            cur = (cur + " " + w_).strip()
    if cur: lines.append(cur)
    return lines

# ---------------------------------------------------------------- about (photo + terminal)
def about(cfg, t, img):
    h = 290
    out = [card_frame(t, 1, 1, W - 2, h - 2)]
    av, aw = avatar_group(img, t, 34, 40, start=0.6)
    out.append(av)
    tx = 34 + aw + 36
    out.append(f'<text class="f" style="animation-delay:.8s" x="{tx}" y="62" fill="{t["accent"]}" '
               f'font-family="{MONO}" font-size="15">$ {escape(cfg["about"]["title"])}</text>')
    for i, line in enumerate(cfg["about"]["lines"]):
        d = 1.4 + i * 0.45
        y = 100 + i * 34
        out.append(f'<rect class="p" style="animation-delay:{d:.2f}s" x="{tx}" y="{y-11}" width="10" height="10" '
                   f'rx="2" fill="{t["levels"][4 - i % 3]}"/>')
        out.append(f'<text class="f" style="animation-delay:{d+.1:.2f}s" x="{tx+20}" y="{y}" fill="{t["text"]}" '
                   f'font-family="{MONO}" font-size="14.5">{escape(line)}</text>')
    cy = 100 + len(cfg["about"]["lines"]) * 34
    out.append(f'<rect class="f glow" style="animation-delay:{1.4+len(cfg["about"]["lines"])*.45:.2f}s" '
               f'x="{tx}" y="{cy-13}" width="9" height="16" fill="{t["accent"]}"/>')
    return svg(W, h, "".join(out))

# ---------------------------------------------------------------- stack tiles
def stack(cfg, t):
    items = cfg["stack"]["items"]
    per_row = 4
    rows = math.ceil(len(items) / per_row)
    tw, th, gap = 186, 50, 16
    h = 86 + rows * (th + gap) + 14
    out = [card_frame(t, 1, 1, W - 2, h - 2), section_title(t, cfg["stack"]["title"], 32, 50, .5)]
    x0 = (W - (per_row * tw + (per_row - 1) * gap)) / 2
    for i, name in enumerate(items):
        r, c = divmod(i, per_row)
        x, y = x0 + c * (tw + gap), 76 + r * (th + gap)
        d = 1.0 + i * 0.12
        out.append(f'<g class="f" style="animation-delay:{d:.2f}s">'
                   f'<rect x="{x:.1f}" y="{y}" width="{tw}" height="{th}" rx="8" fill="{t["levels"][0]}" stroke="{t["border"]}"/>'
                   f'<text x="{x+46:.1f}" y="{y+31}" fill="{t["text"]}" font-family="{SANS}" font-size="15" font-weight="500">{escape(name)}</text></g>')
        for k in range(4):  # 2x2 mini contribution icon
            kx, ky = x + 14 + (k % 2) * 11, y + 14 + (k // 2) * 11
            out.append(f'<rect class="p" style="animation-delay:{d+.15+k*.06:.2f}s" x="{kx:.1f}" y="{ky}" width="9" '
                       f'height="9" rx="2" fill="{t["levels"][1 + (i + k) % 4]}"/>')
    return svg(W, h, "".join(out))

# ---------------------------------------------------------------- projects
def projects(cfg, t):
    items = cfg["projects"]["items"]
    cw, gap = (W - 64 - 20) / 2, 20
    ch = 150
    rows = math.ceil(len(items) / 2)
    h = 80 + rows * (ch + gap) + 12
    out = [card_frame(t, 1, 1, W - 2, h - 2), section_title(t, cfg["projects"]["title"], 32, 50, .5)]
    for i, p in enumerate(items):
        r, c = divmod(i, 2)
        x, y = 32 + c * (cw + gap), 74 + r * (ch + gap)
        d = 1.0 + i * 0.5
        out.append(card_frame(t, round(x), y, round(cw), ch, start=d, dur=.8, step=8))
        out.append(f'<text class="f" style="animation-delay:{d+.5:.2f}s" x="{x+24:.1f}" y="{y+38}" fill="{t["accent"]}" '
                   f'font-family="{SANS}" font-size="17" font-weight="600">{escape(p["name"])}</text>')
        for j, line in enumerate(wrap(p["desc"], 50)[:3]):
            out.append(f'<text class="f" style="animation-delay:{d+.65+j*.1:.2f}s" x="{x+24:.1f}" y="{y+64+j*20}" '
                       f'fill="{t["muted"]}" font-family="{SANS}" font-size="13.5">{escape(line)}</text>')
        tx = x + 24
        for k, tag in enumerate(p.get("tags", [])):
            tw_ = len(tag) * 7.2 + 20
            out.append(f'<g class="f" style="animation-delay:{d+.9+k*.1:.2f}s"><rect x="{tx:.1f}" y="{y+ch-38}" width="{tw_:.1f}" '
                       f'height="22" rx="11" fill="{t["levels"][1]}"/><text x="{tx+tw_/2:.1f}" y="{y+ch-23}" '
                       f'text-anchor="middle" fill="{t["text"]}" font-family="{SANS}" font-size="12">{escape(tag)}</text></g>')
            tx += tw_ + 8
    return svg(W, h, "".join(out))

# ---------------------------------------------------------------- footer wave
def footer(cfg, t):
    cols, step, size = 54, 15.6, 12
    out = []
    x0 = (W - cols * step) / 2
    for c in range(cols):
        hgt = int(3 + 3 * math.sin(c / 3.2))  # little wave of squares
        for r in range(7):
            y = 10 + r * step
            lvl = 0
            if 6 - r < hgt:
                lvl = min(4, 1 + (hgt - (6 - r)))
            out.append(f'<rect x="{x0+c*step:.1f}" y="{y}" width="{size}" height="{size}" rx="2" fill="{t["levels"][0]}"/>')
            if lvl:
                out.append(f'<rect class="p" style="animation-delay:{.2+c*.04+(6-r)*.05:.2f}s" x="{x0+c*step:.1f}" y="{y}" '
                           f'width="{size}" height="{size}" rx="2" fill="{t["levels"][lvl]}"/>')
    out.append(f'<text class="f" style="animation-delay:2.6s" x="{W/2}" y="{10+7*step+30}" text-anchor="middle" '
               f'fill="{t["muted"]}" font-family="{MONO}" font-size="13">thanks for visiting  ·  keep committing</text>')
    return svg(W, int(10 + 7 * step + 44), "".join(out))

# ---------------------------------------------------------------- README
def readme(cfg):
    def pic(name, alt):
        return (f'<picture>\n  <source media="(prefers-color-scheme: dark)" srcset="./assets/{name}-dark.svg">\n'
                f'  <source media="(prefers-color-scheme: light)" srcset="./assets/{name}-light.svg">\n'
                f'  <img alt="{alt}" src="./assets/{name}-light.svg" width="100%">\n</picture>\n')
    links = " · ".join(f'<a href="{l["url"]}">{escape(l["label"])}</a>' for l in cfg["contact"]["links"])
    return ('<div align="center">\n\n'
            + pic("header", cfg["name"]) + "\n"
            + pic("about", "About me") + "\n"
            + pic("stack", "Tech stack") + "\n"
            + pic("projects", "Projects") + "\n"
            + (("<p>" + " · ".join(f'<a href="{p["url"]}">{escape(p["name"])}</a>' for p in cfg["projects"]["items"] if p.get("url")) + "</p>\n\n") if any(p.get("url") for p in cfg["projects"]["items"]) else "")
            + f'<h3>{escape(cfg["contact"]["title"])}</h3>\n<p>{links}</p>\n\n'
            + pic("footer", "footer")
            + "\n</div>\n")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=ROOT / "config.json")
    ap.add_argument("--photo", default=None)
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8"))
    pal = PALETTES[cfg.get("color", "green")]
    for tn in ("light", "dark"):
        THEMES[tn]["levels"] = pal[tn]
        THEMES[tn]["accent"] = pal[tn + "_accent"]
    ASSETS.mkdir(exist_ok=True)
    img = load_photo(cfg, a.photo)
    for tname, t in THEMES.items():
        for name, fn in (("header", lambda: header(cfg, t)), ("about", lambda: about(cfg, t, img)),
                         ("stack", lambda: stack(cfg, t)), ("projects", lambda: projects(cfg, t)),
                         ("footer", lambda: footer(cfg, t))):
            (ASSETS / f"{name}-{tname}.svg").write_text(fn(), encoding="utf-8")
    (ROOT / "README.md").write_text(readme(cfg), encoding="utf-8")
    print("Done: README.md + assets/*.svg")

if __name__ == "__main__":
    main()
