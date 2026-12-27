# saal-project — a Claude skill for Saal Designer projects (unofficial)

Lets [Claude](https://claude.ai) (Claude Code, Cowork or claude.ai) read, edit,
preview and **create** photo-book projects for **Saal Designer**, the desktop
app of the photo lab Saal Digital: the `.sswpr` / `.sswprm` files.

> **Unofficial.** Not made, endorsed or supported by Saal Digital. "Saal
> Digital" and "Saal Designer" are their trademarks, used here only to say
> which files this works with. Use at your own risk; always check a project in
> Saal Designer before ordering.

## What it can do

- **Ask "what product do you want?"** and build a blank project straight from
  Saal's public product catalog (category → size → page count → cover, paper,
  options). The result is identical to what the app creates.
- Unpack, edit and repack project files: page backgrounds, photo frames placed
  in millimetres, cropping.
- Render a **preview PDF** of the pages (layout-exact; colours approximate).
- Keep your photos private: a masking step swaps photos for grey placeholders
  before Claude looks at a project, and puts them back at the end. Claude
  works on the layout, you look at the photos.

Not yet: editable text boxes (captions can be drawn into images), calendars,
wall art, price/orderability checks. See `SKILL.md` → *Known issues*.

## Install

**Claude Code** (plugin marketplace):

```
/plugin marketplace add prochac/saal-project-skill
/plugin install saal-project@saal-project
```

**Manually** (Claude Code): copy `plugins/saal-project/skills/saal-project/`
to `~/.claude/skills/` (all projects) or `<project>/.claude/skills/`.

**claude.ai / Claude desktop**: zip the folder
`plugins/saal-project/skills/saal-project/` (the zip must contain the
`saal-project/` folder with `SKILL.md` inside) and upload it under
Settings → Capabilities → Skills.

Requirements: Python 3.10+ and Pillow. For previews also `rsvg-convert`
(librsvg) and `pdfunite` (poppler). Saal Designer itself runs on Windows and
macOS only.

## Example

> *"Make me a 28 × 28 photo book, 40 pages, matte paper, and put a cover photo
> on it."*

Claude runs the skill's scripts:

```
new_project.py categories
new_project.py products <categoryId>
new_project.py options  <productId>
new_project.py create   <productId> book.sswprm --pages 40 "Spready=fotografický papír matný"
```

Then you open `book.sswprm` in Saal Designer (project import).

## Shops and languages

The default catalog is Saal's Czech shop (`cs_CZ`). Other countries use other
shop keys: take the 32-character key from the `config` file in your Saal
Designer install folder and set `SAAL_SHOP=<key>`; set `SAAL_LOCALE` (e.g.
`de_DE`) for labels. Option labels on the command line are in that language.

## How it works

The file format and product logic were worked out by reverse engineering Saal
Designer 4.7 for interoperability (decompiled with JPEXS FFDec) and checked
against real exports and the real app. This repository contains **no code,
assets or data from Saal**: the catalog is downloaded at run time from the
same public URLs the app uses, and cached in `~/.cache/saal-project/`.
Details, with citations, are in `references/`.

## Contributing

Found something that works or breaks in the real app? Add a dated entry to the
*Learnt log* in `SKILL.md` and open a pull request. Never attach real
customer photos or projects containing them.

## License

MIT
