---
name: saal-project
description: Read, edit, preview or generate Saal Digital photo-product project files (.sswpr / .sswprm from Saal Designer, the Adobe AIR desktop app for photo books, calendars, posters, wall art). Use when the user has a Saal Designer project to inspect, fix, restyle or build, wants a preview/PDF of one, or asks what the format is. Includes a privacy protocol so family photos never reach the model.
---

# Saal Designer projects (.sswpr / .sswprm)

Status: format derived from the decompiled Saal Designer 4.7, checked against a
real export and the real app (Dec 2026). Blank projects are generated from
Saal's public catalog: no template file needed. Claims marked (unverified)
still need a test in the real app; record results in "Learnt log".

## Starting a new project: ask "what product?"

```
S=<skill dir>/scripts
python -I $S/new_project.py categories                 # 1. pick a category
python -I $S/new_project.py products <categoryId>      # 2. pick a product (= size)
python -I $S/new_project.py options  <configuratorId>  # 3. show options + defaults
python -I $S/new_project.py create <configuratorId> work/proj \
       --pages 40 --name "Název" "Obálka=korek" "Spready=fotografický papír matný"
```
Ask the user step by step (category → product → page count → the options
they care about; the rest keep the app's defaults). `create` into a folder,
fill it (saal_page.py, examples/build_cats.py), then zip + pack (Workflow).
Give `create` a `.sswprm` path instead to get a blank file directly.
Limits: photo books only (cover + inner book); orderability (prices,
discontinued combinations) is not checked; the app can still refuse.

## Privacy protocol (do this first, every time)

Family photos must not be read by the model. Only what you read or what a
command prints leaves the machine.

1. Work on a **copy** of the project, never the user's only original.
2. Convert + extract (see Workflow), then immediately mask:
   `python -I scripts/photo_mask.py mask <extracted_dir> <vault_dir>`
   Run it **after** extracting (masking an empty dir writes an empty manifest;
   then use a new vault). Keep `<vault_dir>` outside the work folder; never
   list or open it.
3. Never `Read`/`cat`/`xxd`/`strings`/`exiftool` a user image, page-preview
   PNG or `thumbnail.png`.
4. Never open previews rendered from user photos; the human looks and reports.
   Previews of images *you* generated (demo art) are fine to look at.
5. When printing XML, prefer `grep`/`xmllint --xpath` for the parts you need.
   Expect personal data in it anyway: file names, captions, names, dates.
6. At the end: `photo_mask.py restore <extracted_dir> <vault_dir>`, re-zip,
   pack. Tell the user to delete the vault after checking the result.

A Claude Code deny rule like `Read(**/*.jpg)` is an extra guard only; it does
not cover Bash, so the mask is the real guard.

## Scripts (`scripts/`)

- `sswprm_zip.py unpack|pack|verify` — Saal file <-> plain ZIP (round-trips a
  real export byte-identically); `verify` checks every entry's CRC32 (the app
  does not, so a file damaged in transfer loads with broken images).
- `photo_mask.py mask|restore` — swap images for grey placeholders and back.
- `saal_page.py info|bg|photo` — page size, background colour, add a
  cover-fitted photo frame (mm coordinates; copies the image to
  `images/<md5>.jpg`).
- `preview.py <dir> <out.pdf> [--png dir] [--only-filled]` — render all
  pages (cover first) to one PDF via rsvg-convert + pdfunite.
- `catalog.py fetch|article|categories` — download/cache Saal's public catalog
  (`~/.cache/saal-project/`), decode attributes.
- `new_project.py categories|products|options|create` — product choice and
  blank-project generation (reproduces the app byte-for-byte, modulo uids).
- `examples/build_cats.py <proj_dir> <scripts_dir>` — demo: generated cat art
  on the cover and first 4 spreads of any photo book.
- `examples/build_diag.py <proj_dir> <scripts_dir> <source.jpg> <sRGB.icc>` —
  diagnostic book: one picture in 10 labelled variants (A–J), for the
  colour-tint issue below.
- `references/configurator.md`, `references/newproject.md` — detailed specs
  with citations into the decompiled code (configurator rules, project.xml and
  SVG generation, cover/spread geometry and safe zones in §4).

## File format

- A project file is a ZIP whose signatures start with **`SW`** instead of
  `PK`: local header `SW\x03\x04`, central dir `SW\x01\x02`, ZIP64 end
  record `SW\x06\x06`. The ZIP64 locator `PK\x06\x07` and (in ZIP64 files)
  the classic end record `PK\x05\x06` keep `PK`; a non-ZIP64 Saal file ends
  with `SW\x05\x06`. The app reads both prefixes. All entries are **stored**
  (no compression). Saal writes ZIP64 even for small files and its end
  records confuse `unzip` (warnings, but extraction succeeds).
- `.sswprm` = multi-project; even a single photo book exports as one, with a
  sub-project for the cover and one for the inner pages.
- Layout of a real photo-book export:
  ```
  project.xml
  thumbnail.png
  <coverUID>/0.svg  0.png            cover spread (ws:pageType="cover")
  <innerUID>/00.svg 02.svg ... 68.svg  one SVG per spread, named by first page
  <innerUID>/NN.png                  previews, only for some spreads
  images/<md5>.<ext>                 photos (absent when the project is empty)
  ```
- `project.xml`: root `<multiProject version uid>` with `name quantity
  creationDate lastSaveDate articleCategoryID categoryID topicID
  configuratorArticleID configuratorVersion`, then one `<project uid>` per
  part with `name ... articleID [childArticleID] backgroundColor rotated
  configuratorArticleID configuratorVersion [configuratorSelections] numPages`.
  Dates are Unix ms. Renaming = edit every `<name>`.
- **`articleID` must exist in Saal's catalog**, or loading fails with "Main
  article ID not found". `new_project.py` takes the IDs from the catalog.
- The SVG count must equal sum(pageCount / subPages) over sub-projects, or the
  project silently fails to load. Files are matched by `<uid>/` folder and
  sorted by name (zero-padded to the digits of pageCount: `00..68`).
- Example geometry (that photo book): cover 465.4 × 288 mm (back | spine |
  front; front = right half), inner spreads 426 × 276 mm, gutter at 213 mm.
  Bleed, spine, fold-over and barcode area are not in the project file but in
  the catalog: BLEED_PAGE, SPINE_WIDTH, FOLDOVER_*, BARCODE_* of the inner-book
  child article (1/10 mm; `catalog.py article <childId>`). See
  references/newproject.md §4 for the zone formulas.
- Page SVG: `viewBox` in **1/10 mm**; namespaces `ws:` =
  `http://www.saal-digital.de/photoProductOrderSoftware`, `ImSo:`,
  `wsBorderStyle:`, `wsMaskStyle:`. Children of `<defs>` and `<g>` are read as
  one flat list (`Layout.importSVG`).
  - Background: a `<rect>` with `style="fill:#rrggbb"` and no `ws:fillMode`.
  - Photo frame (what `saal_page.py photo` writes):
    ```xml
    <defs><clipPath id="clip_<UID>"><rect x y width height/></clipPath></defs>
    <image ws:uid="<UID>" ws:imageID="<md5>" ws:imageUID="<UID2>"
      ws:imageWidth="<px>" ws:imageHeight="<px>" ws:unproportionalScaling="0"
      x y width height  ws:initalContentScaleX="1" ws:initalContentScaleY="1"
      xlink:href="../images/<md5>.jpg" ws:enhance="0" ImSo:autoenhance="0"
      clip-path="url(#clip_<UID>)"/>
    ```
    The clip rect is the frame and the image box is the placed photo (crop =
    the overflow). UIDs look like `8-4-4-4-12` uppercase hex. An image ID must
    be 32 lowercase hex chars (`StringUtilSG.isValidImageID`), and the file in
    `images/` must be named `<imageID>.<ext>`: on import the app moves it into
    its shared library `projects/images/`.
  - Text: `<image xlink:href="<uid>.png">` = pre-rendered bitmap, real text in
    `ws:textData` (Adobe TLF markup). Not generated yet; for now, draw text
    into images instead. To add real text boxes, first get a skeleton with
    one text box made in the app and copy its structure.

## Workflow

```
S=<skill dir>/scripts
cp original.sswprm work/in.sswprm
python -I $S/sswprm_zip.py unpack work/in.sswprm work/in.zip
mkdir work/x && (cd work/x && unzip -q ../in.zip)     # warnings are normal
python -I $S/photo_mask.py mask work/x vault          # vault outside work/
# ... edit work/x (saal_page.py, project.xml) ...
python -I $S/photo_mask.py restore work/x vault
python -I -c "import sys,zipfile,pathlib as p;r=p.Path(sys.argv[1]);z=zipfile.ZipFile(sys.argv[2],'w')
[z.write(f,f.relative_to(r).as_posix()) for f in sorted(r.rglob('*'),key=lambda f:(f.name!='project.xml',str(f))) if f.is_file()]" work/x work/out.zip
python -I $S/sswprm_zip.py pack work/out.zip work/out.sswprm
python -I $S/preview.py work/x work/preview.pdf --only-filled
```

The user opens `out.sswprm` in Saal Designer (Windows/macOS only; Adobe AIR
has no Linux runtime) with the project import function. Page preview PNGs
and `thumbnail.png` stay stale until the app re-saves the project.

## Re-deriving facts from the app

1. DMG → `7z x` → `Install Saal Designer.pkg` (xar) → `7z x` →
   `Payload` → `gunzip | cpio -idm` → `SaalDesigner.app/Contents/Resources/`.
2. SWFs: `PhotoProductOrderSoftware.swf` (framework, `com/saalGroup/zip/ZipSG*.as`)
   and `com/saalGroup/modules/MainModule.swf` (designer).
3. Decompile with JPEXS FFDec (Java): `java -jar ffdec.jar -export script out <swf>`.
Key files: `ZipSG.as` (`alternativeSignature`), `MultiProjectDesktop.as`
(`saveInternal`, page load at `importSVG`), `Project.as`/`MultiProject.as`
(`get xml`), `ProjectLoader.as`, `MultiProjectImporter.as`,
`layout/Layout.as` (`importSVG`: element dispatch), `layout/LayoutFrame.as`
(photo frame export), `LayoutRectangle.as`, `LayoutImage.as`, `LayoutText.as`,
`components/ModifiableImageDesktop.as` (how image files are resolved).

## Known issues

- **Pink/magenta or washed-out tint on some photos** (seen in Saal Designer
  4.7 on Windows, and in its PDF export). From a horizontal line downwards
  the image is recoloured: R kept, G lower, B up — i.e. the Cb (blue-
  difference) channel drifts. Deterministic per image (same pictures break
  every time; transfer damage ruled out by SHA-256). Each break starts at a
  sharp colour edge.
  - The app never displays the original file: `FileManager.as` (~l.1960-2040)
    makes a preview with its bundled ImageMagick
    (`convert -define jpeg:size=WxH in -thumbnail WxH> -black-point-compensation
    -intent relative -profile assets/sRGB.icc -quality 85 out`, max 1800 px,
    250 px thumbnail), cached under the app storage folder `thumbnails/`, and
    loads that with AIR's decoder.
  - Lead (unconfirmed): in a Linux reproduction of that command, the previews
    of 2 of 3 broken images have a 16-bit code in the chroma AC Huffman table,
    no good image has one. Suspect AIR's decoder (or the Windows `convert.exe`).
  - Next steps (best done on Windows, where the app runs):
    1. Look at the cached previews (`%APPDATA%\SaalDesigner\Local Store\
       thumbnails\*\<imageID>.jpg`) of a broken and a good image: already
       tinted (ImageMagick) or fine (AIR display)? **Only open previews of
       images you generated; the folder also holds the user's photos.**
    2. Run the app's own `convert.exe` (in its install folder `native\windows\`)
       with the command above on the originals and compare.
    3. Open the diagnostic book (examples/build_diag.py) and note which of
       A–J are tinted.
    4. Workaround to try: pre-shrink images to ≤ 1800 px, or re-encode until
       the app-style preview has no 16-bit chroma codes.

## On Windows

The app runs there, so the whole loop (create → open → check) can happen on
one machine. Use `py -I` instead of `python -I`; install Pillow
(`py -m pip install pillow`). `preview.py` needs `rsvg-convert` and
`pdfunite` (e.g. MSYS2 packages `mingw-w64-x86_64-librsvg` and `poppler`);
everything else is pure Python. App data: `%APPDATA%\SaalDesigner\Local Store\`
(`cache/` catalog, `thumbnails/` image previews, `projects/` internal
projects). App folder: `C:\Program Files (x86)\SaalDesigner\` or similar
(`assets/sRGB.icc`, `native/windows/convert.exe`).

## Learnt log

Add dated entries when something is confirmed or disproved on a real file.

- 2026-12-27: format from the decompiled code, then checked on a real blank
  export (70-page "Fotokniha 21 x 28"). Signatures are `SW` (first guess `SK`
  was wrong); the end records keep `PK`. The converter round-trips the export
  byte-identically.
- 2026-12-27: **confirmed in the app**: backgrounds, photo frames
  (`images/<md5>.jpg` naming), non-ZIP64 stored ZIP all accepted.
- 2026-12-27: catalog: public, no login, base
  `https://photoservice.cloud/ArticleResources/DataStore/`, shop key = the
  app's `config` file (32 hex; the `language` file holds the locale). Children
  of a configurator come nested in its GetArticleDataById; the standalone
  `articles/` copies are stale (2018). Czech is index 15 in `|`-lists; newer
  data uses per-locale GUID dictionaries (GetDataLocalization).
- 2026-12-27: `new_project.py create` reproduces the app's blank project
  exactly (project.xml + 36 SVGs, ignoring uids/timestamps).
- 2026-12-28: **confirmed in the app**: a catalog-only project (28x28, 40
  pages, never exported by the app) opens with the right product.
  Material covers (cork, leatherette, fabric…: DESIGNER_RESTRICTION_LEVEL=1)
  ignore all design; now flagged "(bez potisku)" by `options`.
- 2026-12-28: the app's "Export PDF" is a preview, not print data, and has no
  DRM: pages rendered to JPEG at half print DPI, optional watermark
  (Settings.showWatermark, default text "Náhled"), joined by the bundled
  ImageMagick, written straight to the target path. Export to a local disk,
  then copy (an unplugged USB stick gave a broken file).
- 2026-12-28: colour-tint issue found, see Known issues (open).
