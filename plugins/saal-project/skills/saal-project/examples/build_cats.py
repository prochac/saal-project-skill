#!/usr/bin/env python3
"""Build the 'cats' demo into an extracted Saal photo-book project folder.

  build_cats.py <project_dir> <skill_scripts_dir>

Works on any photo book made by new_project.py (or exported by the app):
sub-projects and page sizes are read from the project itself.
"""
import math
import re
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

proj = Path(sys.argv[1])
sys.path.insert(0, sys.argv[2])
import saal_page as sp  # noqa: E402

random.seed(7)
FONT_B = "/usr/share/fonts/noto/NotoSerif-Bold.ttf"
FONT_R = "/usr/share/fonts/noto/NotoSans-Regular.ttf"
DPI = 200
art = proj.parent / "cat_art"
art.mkdir(exist_ok=True)


def px(mm):
    return round(mm / 25.4 * DPI)


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def cat(d, cx, cy, s, fur, belly, eye, pose):
    """Draw a cartoon cat centred at (cx, cy) with size s."""
    dark = lerp(fur, (0, 0, 0), 0.45)
    if pose == "sleep":
        d.ellipse([cx - 1.6 * s, cy - 0.5 * s, cx + 1.6 * s, cy + 0.8 * s], fill=fur)
        d.arc([cx - 1.9 * s, cy - 0.2 * s, cx + 1.2 * s, cy + 1.2 * s], 200, 340, fill=fur, width=int(s * .35))
        hx, hy = cx - 1.0 * s, cy - 0.15 * s
    else:
        # tail
        t = [(cx + 0.9 * s + math.sin(i / 6) * .5 * s, cy + 0.9 * s - i * s * .08) for i in range(22)]
        d.line(t, fill=fur, width=int(s * .28), joint="curve")
        d.ellipse([cx - s, cy - .1 * s, cx + s, cy + 1.6 * s], fill=fur)
        d.ellipse([cx - .55 * s, cy + .3 * s, cx + .55 * s, cy + 1.5 * s], fill=belly)
        for fx in (-.5, .5):
            d.ellipse([cx + fx * s - .3 * s, cy + 1.35 * s, cx + fx * s + .3 * s, cy + 1.7 * s], fill=belly)
        hx, hy = cx, cy - .45 * s
    # ears
    for sgn in (-1, 1):
        d.polygon([(hx + sgn * .85 * s, hy - .2 * s), (hx + sgn * .75 * s, hy - 1.1 * s),
                   (hx + sgn * .2 * s, hy - .65 * s)], fill=fur)
        d.polygon([(hx + sgn * .72 * s, hy - .35 * s), (hx + sgn * .68 * s, hy - .85 * s),
                   (hx + sgn * .35 * s, hy - .6 * s)], fill=(240, 170, 170))
    d.ellipse([hx - s, hy - .8 * s, hx + s, hy + .75 * s], fill=fur)
    # stripes
    for i in (-1, 0, 1):
        d.line([(hx + i * .25 * s, hy - .8 * s), (hx + i * .2 * s, hy - .45 * s)], fill=dark, width=int(s * .09))
    d.ellipse([hx - .45 * s, hy + .05 * s, hx + .45 * s, hy + .65 * s], fill=belly)
    # eyes
    for sgn in (-1, 1):
        ex, ey = hx + sgn * .42 * s, hy - .1 * s
        if pose == "sleep":
            d.arc([ex - .2 * s, ey - .15 * s, ex + .2 * s, ey + .15 * s], 20, 160, fill=dark, width=int(s * .07))
        else:
            d.ellipse([ex - .2 * s, ey - .22 * s, ex + .2 * s, ey + .22 * s], fill=eye)
            pw = .05 * s if pose == "day" else .13 * s
            d.ellipse([ex - pw, ey - .19 * s, ex + pw, ey + .19 * s], fill=(20, 20, 20))
            d.ellipse([ex - .1 * s, ey - .14 * s, ex - .02 * s, ey - .06 * s], fill="white")
    # nose, mouth, whiskers
    d.polygon([(hx - .1 * s, hy + .2 * s), (hx + .1 * s, hy + .2 * s), (hx, hy + .32 * s)], fill=(220, 110, 120))
    d.arc([hx - .2 * s, hy + .25 * s, hx, hy + .45 * s], 0, 180, fill=dark, width=max(2, int(s * .03)))
    d.arc([hx, hy + .25 * s, hx + .2 * s, hy + .45 * s], 0, 180, fill=dark, width=max(2, int(s * .03)))
    for sgn in (-1, 1):
        for k in (-1, 0, 1):
            d.line([(hx + sgn * .3 * s, hy + .32 * s), (hx + sgn * 1.25 * s, hy + .25 * s + k * .14 * s)],
                   fill=(250, 250, 250), width=max(2, int(s * .02)))


def scene(name, w_mm, h_mm, sky, ground, fur, belly, eye, pose, prop, title, sub=None):
    W, H = px(w_mm), px(h_mm)
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for yy in range(H):
        d.line([(0, yy), (W, yy)], fill=lerp(hexrgb(sky[0]), hexrgb(sky[1]), yy / H))
    gy = int(H * .72)
    d.ellipse([-W * .3, gy, W * 1.3, H * 1.6], fill=hexrgb(ground))
    if prop == "sun":
        d.ellipse([W * .74, H * .24, W * .9, H * .24 + W * .16], fill=(255, 214, 102))
    elif prop == "moon":
        d.ellipse([W * .74, H * .24, W * .88, H * .24 + W * .14], fill=(245, 240, 210))
        for _ in range(40):
            sx, sy = random.random() * W, random.random() * H * .55
            d.ellipse([sx, sy, sx + 5, sy + 5], fill=(255, 255, 230))
    elif prop == "yarn":
        r = W * .09
        bx, by = W * .2, gy + r * .3
        d.ellipse([bx - r, by - r, bx + r, by + r], fill=(214, 76, 106))
        for k in range(5):
            d.arc([bx - r + k * 8, by - r + k * 10, bx + r - k * 6, by + r - k * 4], 200, 340,
                  fill=(240, 130, 150), width=6)
        d.line([(bx + r, by), (W * .45, gy + r * 1.2), (W * .6, gy + r * .8)], fill=(214, 76, 106), width=6)
    elif prop == "fish":
        fx, fy = W * .22, gy + H * .07
        d.ellipse([fx - W * .09, fy - H * .03, fx + W * .06, fy + H * .03], fill=(110, 160, 200))
        d.polygon([(fx + W * .05, fy), (fx + W * .11, fy - H * .04), (fx + W * .11, fy + H * .04)], fill=(110, 160, 200))
        d.line([(fx - W * .02, fy - H * .03), (fx - W * .02, fy + H * .03)], fill="white", width=4)
    s = min(W, H) * .17
    cat(d, W * .55, gy - s * .9 if pose != "sleep" else gy - s * .1, s,
        hexrgb(fur), hexrgb(belly), hexrgb(eye), pose)
    # caption band
    fs = int(H * .065)
    f = ImageFont.truetype(FONT_B, fs)
    tw = d.textlength(title, font=f)
    d.text(((W - tw) / 2, H * .06), title, font=f, fill=(255, 255, 255), stroke_width=max(2, fs // 18),
           stroke_fill=(60, 50, 70))
    if sub:
        f2 = ImageFont.truetype(FONT_R, int(fs * .45))
        tw = d.textlength(sub, font=f2)
        d.text(((W - tw) / 2, H * .06 + fs * 1.25), sub, font=f2, fill=(255, 255, 255),
               stroke_width=2, stroke_fill=(60, 50, 70))
    p = art / f"{name}.jpg"
    im.save(p, "JPEG", quality=90)
    return p


GINGER = ("#e8913a", "#fbe3c4", "#7cc46b")
GREY = ("#8c8f99", "#e6e6ea", "#e8c547")
BLACK = ("#3a3540", "#5a5360", "#9bd36b")
CREAM = ("#e9d2b0", "#fff6e8", "#6aa6e0")

import xml.etree.ElementTree as ET
subs = [e.get("uid") for e in ET.parse(proj / "project.xml").getroot() if e.get("uid")]
svgs = {u: sorted((proj / u).glob("*.svg"), key=lambda q: (len(q.stem), q.stem)) for u in subs}
is_cover = lambda u: 'pageType="cover"' in svgs[u][0].read_text(encoding="utf-8")[:3000]
cover = svgs[next(u for u in subs if is_cover(u))][0]
inner_pages = svgs[next(u for u in subs if not is_cover(u))]


def size_mm(svg):
    vb = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg.read_text(encoding="utf-8")).group(1, 2)
    return float(vb[0]) / 10, float(vb[1]) / 10


import new_project as npj  # noqa: E402
cover_uid = next(u for u in subs if is_cover(u))
cover_ok = not npj.project_restrictions(proj).get(cover_uid)

# --- cover: back | spine | front; keep 25 mm from the centre and 30 mm from edges ---
CW, CH = size_mm(cover)
if not cover_ok:
    print("cover is a material cover (no design possible): left empty")
else:
    sp.set_bg(cover, "#2f4858")
if cover_ok:
    fw, fh = CW / 2 - 55, CH - 80
    p = scene("cover", fw, fh, ("#86c5da", "#f6d7a7"), "#9ccf7a", *GINGER, "day", "sun",
              "Kočičí kniha", "demo projekt · Claude Code")
    sp.add_photo(proj, cover, p, CW / 2 + 25, 40, fw, fh)
    bw, bh = fw * .6, fh * .35
    p = scene("back", bw, bh, ("#1d2b53", "#4b3f72"), "#2e4a3f", *BLACK, "night", "moon", "Mňau!")
    sp.add_photo(proj, cover, p, CW / 4 - bw / 2, CH - 40 - bh, bw, bh)

# --- inner spreads: 20 mm from edges and gutter ---
SW, SH = size_mm(inner_pages[0])
pw, ph = SW / 2 - 40, SH - 40
L = (20, 20, pw, ph)
R = (SW / 2 + 20, 20, pw, ph)
pages = [
    ("#fbf3e4", [(R, ("#ffd6a5", "#fdffb6"), "#caffbf", CREAM, "day", "sun", "Ahoj, já jsem Micka", "a tohle je moje kniha")]),
    ("#eaf4f4", [(L, ("#a0c4ff", "#bdb2ff"), "#9bf6ff", GREY, "day", "yarn", "Ranní protahování"),
                 (R, ("#ffadad", "#ffd6a5"), "#caffbf", GINGER, "day", "yarn", "Lov na klubíčko")]),
    ("#f6eee3", [(L, ("#fdffb6", "#ffd6a5"), "#b5e48c", CREAM, "sleep", "sun", "Siesta na slunci"),
                 (R, ("#bde0fe", "#a2d2ff"), "#90be6d", GREY, "day", "fish", "Kdo snědl rybičku?")]),
    ("#22223b", [(L, ("#1d2b53", "#4b3f72"), "#2e4a3f", BLACK, "night", "moon", "Noční hlídka"),
                 (R, ("#14213d", "#3d348b"), "#1b4332", GINGER, "sleep", "moon", "Dobrou noc")]),
]
for svg, (bg, boxes) in zip(inner_pages, pages):
    sp.set_bg(svg, bg)
    for i, (box, sky, ground, colors, pose, prop, title, *sub) in enumerate(boxes):
        p = scene(f"p{svg.stem}_{i}", box[2], box[3], sky, ground, *colors, pose, prop, title, *(sub or [None]))
        sp.add_photo(proj, svg, p, *box)

print("images:", len(list((proj / "images").iterdir())))
