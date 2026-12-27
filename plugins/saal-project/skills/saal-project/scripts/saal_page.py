#!/usr/bin/env python3
"""Edit Saal Designer page SVGs inside an extracted project folder.

Coordinates are millimetres from the page SVG's top-left corner (the SVG
viewBox is in 1/10 mm and includes bleed). Photos are cover-fitted and
centre-cropped into their frame, the way the designer does by default.

  saal_page.py info     <page.svg>
  saal_page.py bg       <page.svg> '#rrggbb'
  saal_page.py photo    <project_dir> <page.svg> <image.jpg> X Y W H

`photo` copies the image to <project_dir>/images/<md5>.jpg (the name is the
app's image ID: 32 lowercase hex chars) and adds a clip-path frame, matching
LayoutFrame.exportSVG of Saal Designer 4.7.
"""
import hashlib
import random
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

NS = {
    "": "http://www.w3.org/2000/svg",
    "xlink": "http://www.w3.org/1999/xlink",
    "ws": "http://www.saal-digital.de/photoProductOrderSoftware",
    "wsBorderStyle": "http://www.saal-digital.de/photoProductOrderSoftwareBorderStyle",
    "wsMaskStyle": "http://www.saal-digital.de/photoProductOrderSoftwareMaskStyle",
    "ImSo": "http://www.imagingsolutions.ch/ImSo",
}
for k, v in NS.items():
    ET.register_namespace(k, v)
SVG, WS, XL, IMSO = (f"{{{NS[k]}}}" for k in ("", "ws", "xlink", "ImSo"))
HEADER = ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" '
          '"http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">\n')


def uid() -> str:
    h = "%032X" % random.getrandbits(128)
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


def num(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def load(path):
    tree = ET.parse(path)
    root = tree.getroot()
    defs = root.find(SVG + "defs")
    if defs is None:
        defs = ET.Element(SVG + "defs")
        root.insert(0, defs)
    group = root.find(SVG + "g")
    if group is None:
        group = ET.SubElement(root, SVG + "g")
    return tree, root, defs, group


def save(tree, path):
    ET.indent(tree, "  ")
    body = ET.tostring(tree.getroot(), encoding="unicode")
    Path(path).write_text(HEADER + body, encoding="utf-8")


def info(path):
    _, root, _, group = load(path)
    vb = [float(v) for v in root.get("viewBox").split()]
    print(f"size {vb[2] / 10} x {vb[3] / 10} mm, pageType={root.get(WS + 'pageType', 'normal')}, "
          f"elements={len(group)}")


def set_bg(path, color):
    tree, root, _, group = load(path)
    rect = group.find(SVG + "rect")
    if rect is None:
        vb = root.get("viewBox").split()
        rect = ET.Element(SVG + "rect", x="0", y="0", width=vb[2], height=vb[3])
        group.insert(0, rect)
    rect.set("style", f"fill:{color.lower()}")
    save(tree, path)


def add_photo(project_dir, path, image, x, y, w, h):
    image = Path(image)
    image_id = hashlib.md5(image.read_bytes()).hexdigest()
    ext = image.suffix.lower().lstrip(".")
    dest = Path(project_dir) / "images" / f"{image_id}.{ext}"
    dest.parent.mkdir(exist_ok=True)
    shutil.copyfile(image, dest)
    with Image.open(image) as im:
        pw, ph = im.size

    x, y, w, h = (v * 10 for v in (x, y, w, h))  # mm -> 1/10 mm
    scale = max(w / pw, h / ph)  # cover fit
    iw, ih = pw * scale, ph * scale
    ix, iy = x + (w - iw) / 2, y + (h - ih) / 2

    tree, _, defs, group = load(path)
    frame_uid = uid()
    clip = ET.SubElement(defs, SVG + "clipPath", id=f"clip_{frame_uid}")
    ET.SubElement(clip, SVG + "rect", x=num(x), y=num(y), width=num(w), height=num(h))
    el = ET.SubElement(group, SVG + "image")
    for k, v in [
        (WS + "uid", frame_uid), (WS + "imageID", image_id), (WS + "imageUID", uid()),
        (WS + "imageWidth", str(pw)), (WS + "imageHeight", str(ph)),
        (WS + "unproportionalScaling", "0"),
        ("x", num(ix)), ("y", num(iy)), ("width", num(iw)), ("height", num(ih)),
        (WS + "initalContentScaleX", "1"), (WS + "initalContentScaleY", "1"),
        (XL + "href", f"../images/{image_id}.{ext}"),
        (WS + "enhance", "0"), (IMSO + "autoenhance", "0"),
        ("clip-path", f"url(#clip_{frame_uid})"),
    ]:
        el.set(k, v)
    save(tree, path)
    return image_id


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["info"] and len(a) == 2:
        info(a[1])
    elif a[:1] == ["bg"] and len(a) == 3:
        set_bg(a[1], a[2])
    elif a[:1] == ["photo"] and len(a) == 8:
        add_photo(a[1], a[2], a[3], *map(float, a[4:]))
    else:
        sys.exit(__doc__)
