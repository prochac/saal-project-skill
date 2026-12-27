#!/usr/bin/env python3
"""Diagnostic book: variants of one picture, each labelled A..J, to find what
makes Saal Designer tint images magenta.

  build_diag.py <project_dir> <scripts_dir> <source.jpg> <srgb.icc>
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

proj, scripts, src, icc = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]).read_bytes()
sys.path.insert(0, scripts)
import saal_page as sp  # noqa: E402

out = proj.parent / "diag_art"
out.mkdir(exist_ok=True)
FONT = ImageFont.truetype("/usr/share/fonts/noto/NotoSans-Bold.ttf", 220)
FONT_S = ImageFont.truetype("/usr/share/fonts/noto/NotoSans-Bold.ttf", 60)
base = Image.open(src).convert("RGB")


def tag(im, letter, note):
    im = im.copy()
    d = ImageDraw.Draw(im)
    w, h = im.size
    d.rectangle([w - 330, h - 330, w - 30, h - 30], fill=(0, 0, 0))
    d.text((w - 290, h - 330), letter, font=FONT, fill=(255, 255, 255))
    d.text((40, h - 100), note, font=FONT_S, fill=(0, 0, 0))
    return im


def no_caption(im):
    im = im.copy()
    w, h = im.size
    top = im.crop((0, int(h * .2), w, int(h * .2) + 2)).resize((w, int(h * .2)))
    im.paste(top, (0, 0))
    return im


def swatches(size):
    im = Image.new("RGB", size, (255, 255, 255))
    d = ImageDraw.Draw(im)
    cols = [(255, 255, 255), (128, 128, 128), (0, 0, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255),
            (255, 214, 165), (253, 255, 182), (255, 220, 168), (160, 196, 255), (189, 178, 255), (202, 255, 191)]
    w, h = size
    for i, c in enumerate(cols):
        x, y = (i % 3) * w // 3, (i // 3) * (h - 200) // 4
        d.rectangle([x, y, x + w // 3, y + (h - 200) // 4], fill=c)
    return im


variants = [  # (letter, note, image, save kwargs, ext)
    ("A", "kontrola: puvodni JPEG", base, dict(quality=90), "jpg"),
    ("B", "JPEG 4:4:4 q95", base, dict(quality=95, subsampling=0), "jpg"),
    ("C", "PNG", base, {}, "png"),
    ("D", "JPEG + sRGB ICC", base, dict(quality=90, icc_profile=icc), "jpg"),
    ("E", "JPEG progresivni", base, dict(quality=90, progressive=True), "jpg"),
    ("F", "rozmer nasobek 16", base.resize((1840, 1856)), dict(quality=90), "jpg"),
    ("G", "bez titulku", no_caption(base), dict(quality=90), "jpg"),
    ("H", "prevracene vzhuru nohama", base.transpose(Image.Transpose.FLIP_TOP_BOTTOM), dict(quality=90), "jpg"),
    ("I", "barevne vzorky", swatches(base.size), dict(quality=95, subsampling=0), "jpg"),
    ("J", "ztmavene o 10 %", base.point(lambda v: int(v * .9)), dict(quality=90), "jpg"),
]
files = []
for letter, note, im, kw, ext in variants:
    p = out / f"{letter}.{ext}"
    img = tag(im, letter, note)
    if ext == "png":
        img.save(p, "PNG")
    else:
        img.save(p, "JPEG", **kw)
    files.append((letter, p))

subs = [e.get("uid") for e in ET.parse(proj / "project.xml").getroot() if e.get("uid")]
svgs = {u: sorted((proj / u).glob("*.svg"), key=lambda q: (len(q.stem), q.stem)) for u in subs}
inner = next(v for v in svgs.values() if 'pageType="cover"' not in v[0].read_text(encoding="utf-8")[:3000])
vb = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', inner[0].read_text(encoding="utf-8")).group(1, 2)
SW, SH = float(vb[0]) / 10, float(vb[1]) / 10
pw, ph = SW / 2 - 40, SH - 40
slots = [(inner[i // 2], (20 if i % 2 == 0 else SW / 2 + 20)) for i in range(len(files))]
for (letter, p), (svg, x) in zip(files, slots):
    sp.add_photo(proj, svg, p, x, 20, pw, ph)
    print(letter, svg.name, "left" if x == 20 else "right")
