#!/usr/bin/env python3
"""Render an extracted Saal project folder to one PDF (and optional PNGs).

  preview.py <project_dir> <out.pdf> [--png <dir>] [--only-filled]

Pages are ordered cover first, then each sub-project's pages by file name.
Photo links (../images/x.jpg) are rewritten in a temporary copy because
librsvg refuses files outside the SVG's folder. Approximate: ignores
auto-enhance, colour filters, borders/masks and production marks; text boxes
show their cached PNG. Needs rsvg-convert and pdfunite.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

XL = "{http://www.w3.org/1999/xlink}href"


def page_order(root: Path):
    proj = ET.parse(root / "project.xml").getroot()
    subs = [p.get("uid") for p in proj if p.get("uid")] or ["."]
    pages = []
    for uid in subs:
        svgs = sorted((root / uid).glob("*.svg"), key=lambda p: (len(p.stem), p.stem))
        cover = any('pageType="cover"' in s.read_text(encoding="utf-8")[:2000] for s in svgs)
        pages.append((0 if cover else 1, svgs))
    return [s for _, svgs in sorted(pages, key=lambda t: t[0]) for s in svgs]


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    root, out = Path(a[0]), Path(a[1])
    png_dir = Path(a[a.index("--png") + 1]) if "--png" in a else None
    only_filled = "--only-filled" in a
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        pdfs = []
        for i, svg in enumerate(page_order(root)):
            text = svg.read_text(encoding="utf-8")
            if only_filled and "<image" not in text:
                continue
            for href in set(re.findall(r'xlink:href="([^"]+)"', text)):
                src = (svg.parent / href).resolve()
                if src.is_file():
                    dst = tmp / src.name
                    if not dst.exists():
                        shutil.copyfile(src, dst)
                    text = text.replace(f'xlink:href="{href}"', f'xlink:href="{src.name}"')
            name = f"{i:03d}_{svg.parent.name[:8]}_{svg.stem}"
            (tmp / f"{name}.svg").write_text(text, encoding="utf-8")
            subprocess.run(["rsvg-convert", "-f", "pdf", "-o", tmp / f"{name}.pdf", tmp / f"{name}.svg"], check=True)
            pdfs.append(tmp / f"{name}.pdf")
            if png_dir:
                png_dir.mkdir(parents=True, exist_ok=True)
                subprocess.run(["rsvg-convert", "-w", "1200", "-o", png_dir / f"{name}.png", tmp / f"{name}.svg"],
                               check=True)
        if len(pdfs) == 1:
            shutil.copyfile(pdfs[0], out)
        else:
            subprocess.run(["pdfunite", *pdfs, out], check=True)
    print(f"{len(pdfs)} pages -> {out}")


if __name__ == "__main__":
    main()
