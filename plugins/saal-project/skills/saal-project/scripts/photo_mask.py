#!/usr/bin/env python3
"""Swap real photos in an extracted Saal project for grey placeholders, and back.

Lets an AI assistant edit project.xml / page SVGs without ever being able to
read the real photos: every raster image in the tree is moved to a VAULT
folder (keep it outside the folder the assistant works in) and replaced by a
mid-grey image of the same pixel size and format.

  photo_mask.py mask    <project_dir> <vault_dir>
  photo_mask.py restore <project_dir> <vault_dir>

restore puts an original back only where the placeholder is still untouched;
files the assistant deleted or replaced stay as they are. Output is counts
only, never file names or image data.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

from PIL import Image

EXT = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".gif", ".webp",
       ".heic", ".heif", ".jxr", ".nef", ".cr2", ".arw", ".dng"}
MANIFEST = "manifest.json"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def placeholder(src: Path, dst: Path):
    try:
        with Image.open(src) as im:
            size = im.size
    except Exception:
        size = (1000, 1000)  # unreadable format: size unknown
    fmt = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG"}.get(dst.suffix.lower())
    img = Image.new("RGB", size, (128, 128, 128))
    if fmt:
        img.save(dst, fmt)
    else:
        img.save(dst.with_suffix(".tmp.png"), "PNG")
        dst.with_suffix(".tmp.png").replace(dst)


def mask(root: Path, vault: Path):
    vault.mkdir(parents=True, exist_ok=True)
    if (vault / MANIFEST).exists():
        sys.exit("vault already holds a manifest; restore first or use a new vault")
    entries = []
    for i, f in enumerate(sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in EXT)):
        stored = vault / f"{i:06d}{f.suffix}"
        shutil.move(str(f), stored)
        placeholder(stored, f)
        entries.append({"rel": str(f.relative_to(root)), "stored": stored.name, "ph": sha(f)})
    (vault / MANIFEST).write_text(json.dumps(entries))
    print(f"masked {len(entries)} images")


def restore(root: Path, vault: Path):
    entries = json.loads((vault / MANIFEST).read_text())
    done = kept = 0
    for e in entries:
        f = root / e["rel"]
        if f.exists() and sha(f) == e["ph"]:
            shutil.copy2(vault / e["stored"], f)
            done += 1
        else:
            kept += 1
    print(f"restored {done} images, left {kept} changed/removed ones alone")
    print("vault kept; delete it yourself once the result is checked")


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in ("mask", "restore"):
        sys.exit(__doc__)
    {"mask": mask, "restore": restore}[sys.argv[1]](Path(sys.argv[2]), Path(sys.argv[3]))
