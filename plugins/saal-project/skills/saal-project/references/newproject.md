# Saal Designer 4.7: how a new blank project is built and saved (spec for an offline generator)

Citations point into the decompiled Saal Designer 4.7 ActionScript, relative to
`com/saalGroup/` (see SKILL.md "Re-deriving facts" for how to decompile it yourself).
Ground truth = a blank 70-page "Fotokniha 21 x 28" exported by the app.
Implementation: `scripts/new_project.py` (`build()`).
**Result: the generator reproduces the ground truth exactly (36 SVGs + project.xml) once uids and timestamps are masked. See section 7.**

Short version: a blank project carries no binary state. It is `project.xml` plus one tiny SVG per layout (a white `<rect>`). Every value comes from the catalog article JSON or from constants in the app. A template file is not needed.

---

## 0. Creation flow (where things come from)

1. Article selection → `ProjectManagerDesktop.generateProject()` (ProjectManagerDesktop.as:309-497). For each `ProjectData` (one per configurator part, here cover and inner book) it calls `factory.makeProject(articleTreeNode)` (l.381), which returns a `ProjectDesktop`. It then sets `childArticle`, `configuratorArticleTreeNode`, `configuratorVersion`, `configuratorArticles` (the option selections), `isNewProject=true`, `detail`, `pageDesign` and `startDate`. `rotated=true` is set only if the article is `rotatable` and its orientation conflicts with `detail` (l.411-420). Calendars also get `calendarLanguage`/`holidayList` from Settings.
2. If there are 2 or more sub-projects, `factory.makeMultiProject(projects)` (l.464) is used, giving `MultiProjectDesktop`. It gets the configurator node, version, `quantity`, `articleCategoryID` (= `param3`, the shop category the user browsed from) and `designLineSet`. With 1 sub-project the plain `Project` is used directly (l.441-458), which gives a `.sswpr`/`.sswp`.
3. Constructors: `Project()` (Project.as:194-202) and `MultiProject()` (MultiProject.as:158-164) do `uid = manager.createUID()` and `creationDate = new Date()`. The `MultiProject.projects` setter (MultiProject.as:794-831) copies the multi's `quantity` and `name` into every child and **sorts the children by `designerSortIndex`** (l.817; attribute 1053; a missing value becomes 2147483647, ArticleDataConverted.as:6312-6315). Cover (2) therefore comes before the inner book (3).
4. `MultiProject.updateMappings()` (MultiProject.as:1629-1767): `articleMapping` gets one entry per layout (`pageCount/subPages` per project, l.1672-1679). A **Cover article is cloned and inherits** `pageWidth1, pageHeight1, foldoverLeftRight, foldoverTopBottom, spineWidth, spineFoldWidth, barcodeCoverLeft/Bottom, barcodeType, barcodeWidth/Height` from the following InnerBook article whenever its own value is ≤0 (l.1717-1767). This explains why the cover article 44131477 has no sizes of its own.
5. Name: when the user saves, ProjectNameWindow is pre-filled with resource `defaultProjectName` (ProjectManagerDesktop.as:225-246, 960-977). In cs_CZ that is **"Můj fotoprodukt"** (embedded bundle `ResourceManagerDesktop_Bundle_cs_CZ`). `project_unnamed` = "Nepojmenovaný projekt" is used only in the window title (ProjectManager.as:1220). A name that is not in any bundle was typed by the user. The name is free text, and the loader accepts an empty one.
6. Version string: `GlobalManager.fullVersion` = `"d" + version` (GlobalManager.as:270-277). `version` is the last word of the main window's default title, for example "… 4.7.386" (modules/MainModule.as:36-51). Hard-code `d4.7.386`. Nothing checks it on load (no `@version` read anywhere).

## 1. project.xml

Serialisers: `MultiProject.get xml` (MultiProject.as:1084-1217) and `Project.get xml` (Project.as:992-1236). The output is AS3 E4X `toXMLString()`: 2-space indent, **no XML declaration, no trailing newline**, UTF-8 (MultiProjectDesktop.as:974-982). For an export (`saveInternal_export`), `refreshed`, `accountID` and `key` are removed (l.977-979).

### 1a. `<multiProject>` (elements in this exact order, conditional ones in [])
| node | value / source |
|---|---|
| `@version` | `d4.7.386` |
| `@uid` | createUID (see 1c) |
| `name` | only if set |
| `quantity` | 1 |
| [`defaultFontSize`] | only if not NaN (not set for new) |
| `creationDate` | ms epoch of `new Date()` at construction |
| `lastSaveDate` | export: `DateUtil.time` (now). Otherwise lastSaveTime, falling back to creationTime |
| [`articleCategoryID`] | shop category the user came from (here 1b9d5f33… "Photo book", one of the configurator's `ArticleCategories`) |
| [`accountID`], [`key`] | online only, stripped on export |
| [`designLineSet`] | only if >0 |
| `categoryID`, `topicID` | design-browser category/topic. For a new project both are `UILayouts.CATEGORY_LAYOUTS_SIMPLE = 9ad91ddd-2087-841e-197e-f43744139f04` (UILayouts.as:116, set at l.1011). Calendars likely use `CATEGORY_CALENDAR 5b5a05e8-…` (l.114, not verified) |
| `configuratorArticleID` | configurator article id (b5dee056…) |
| `configuratorVersion` | configurator attr 1163 VERSION (=1), only if >0 |
| `project`* | children in sorted order |
| [`groups`] | image groups (none in a blank project) |

### 1b. `<project>` (Project.as:992-1236)
Order: `@version`, [`@projectVersion` if >0], `@uid`, [`name`], `quantity`, [`defaultFontSize`], `creationDate`, `lastSaveDate` (= creation time for children, because `_lastSaveDate` is null; on export it is now), `articleID` (= **articleTreeNode id**: the cover article itself, or the inner-book *parent/group* 211bd01e…), [`articleCategoryID`] (not set on children), [`accountID`], [`key`], [`designLineSet`], `categoryID`, `topicID` (same constant), [`refreshed`=1], [`childArticleID`] (inner book only: the page-count variant 9da80aeb…), [`individualWidth`/`individualHeight`/`individualSizeBaseArticleID`] (custom-size articles only), `backgroundColor` (`#ffffff`), `rotated` (`false`), [`sample`=1], `configuratorArticleID`, `configuratorVersion` (>0), [`configuratorSelections/configuratorSelection@articleNumber`] (only if the vector is non-empty; here inner only, 30109116 = option article 979a5a37… under the configurator, chosen in the configurator UI), `numPages` (= `pageCount` of the child article if set, else of the main article), then for calendars `calendarLanguage`, `holidayList`, [`customHolidays`], [`hiddenHolidays`], [`familyMembers`], then [`detail` if >0], [`groups`].

`numPages` values: cover = **2** (Cover type default, ArticleConverted.as:806-815), inner = PAGE_COUNT (1004) of the child = 70.

### 1c. UID format (GlobalManager.as:323-364)
`HHHHHHHH-HHHH-HHHH-HHHH-TTTTTTTTRRRR`. H/R are random uppercase hex; T = `uint32(time_ms)` as 8 uppercase hex. Ground truth: all three uids end in `B97E114E/D…`, and 1798408376654 & 0xFFFFFFFF = 0xB97E114E. The format is not validated on load: any unique string works, but keep the format.

## 2. Page SVG files

### 2a. Count and naming
* Number of layouts per sub-project = `pageCount / subPages` of the resolved article (child if present). Cover: 2/2 = **1**. Inner: 70/2 = **35**.
* Defaults (ArticleConverted.as:746-822): Photobook/InnerBook/Cover/PhotoBooklet `subPages=2` unless SUB_PAGES (1088) is set. Cover `pageCount=2`. Calendar `pageCount=13`. Commodity/Addon/Coupon `pageCount=0`. Base default `pageCount=1`, `subPages=1` (ArticleDataConverted.as:621, 783).
* File name = `zeroPad(page.number, article.pageCount)` (Page.as:1235-1240; save path MultiProjectDesktop.as:1232, 1319-1326). The pad width is the number of decimal digits of **pageCount** (StringUtilSG.as:1489-1496). Cover: pageCount 2 → width 1 → `0.svg`. Inner: pageCount 70 → width 2.
* `page.number` = first page index on that layout. It starts at 0. When the article is **not** InnerBook, the first layout adds 1 (single cover page). Every other step adds `subPages` (MultiProjectDesktop.as:1236-1244). InnerBook → 0,2,4,…,68. So **there is no single first or last page**: 35 full spreads. A single-article photo book (type Photobook) would give `0, 1, 3, 5, …`.
* Zip path: multi = `<subProjectUid>/<name>.svg`. Single project (.sswpr) = `<name>.svg` at the root (ProjectDesktop.as:1334-1341).

### 2b. Geometry (units: catalog values are **1/10 mm**. SVG user units = 1/10 mm)
* Layout size in the save fallback (MultiProjectDesktop.as:1103-1229; the normal path takes `printWidth/printHeight` from the Page, Page.as:1158-1159, which give the same values): local index 0 of a non-InnerBook article → PAGE_WIDTH_1/HEIGHT_1 (1013/1014). Index 2..5 → PAGE_WIDTH_3..6 (cascading fallbacks). Otherwise → PAGE_WIDTH_2/HEIGHT_2 (1015/1016), falling back to 1.
* Cover: 4654×2880 (inherited inner-child PAGE_WIDTH_1/HEIGHT_1). Inner: 4260×2760.
* Writer: `Layout.exportSVG` (layout/Layout.as:1632-1760) + `SVG` ctor (layout/SVG.as:22-34): `viewBox="0 0 W H"`, `width="{W/10}mm"`, `height="{H/10}mm"`, `preserveAspectRatio="none"`. Numbers use `XMLExport.toFixed` (utils/XMLExport.as:191-204): 6 decimals, trailing zeros and dot stripped.
* Header: `<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">\n` + E4X body (SVG.as:79-85). No trailing newline.
* Root attribute order as serialised: `version, viewBox, width, height, preserveAspectRatio, [ws:internalName], [ws:pageType], [ws:rotated=1], [ws:needsCheck=1], [ws:lastCheckTimestamp], [ws:backgroundSetByArticle=1], [ws:locked=1], [ws:categoryID], [ws:topicID]`, followed by namespace declarations `xmlns` (svg), `xmlns:xlink`, `xmlns:ws`=`http://www.saal-digital.de/photoProductOrderSoftware`, `xmlns:wsBorderStyle`=`…photoProductOrderSoftwareBorderStyle`, `xmlns:wsMaskStyle`=`…photoProductOrderSoftwareMaskStyle`, `xmlns:ImSo`=`http://www.imagingsolutions.ch/ImSo`.
* Children: [`<metadata>` with ws help lines], `<defs/>`, `<g>` with the background `<rect x="0" y="0" width=W height=H style="fill:#rrggbb"/>` (Layout.as:1715-1722), then [`<g id="production" display="none">`] built from attribute productionMarksP1/P2/P3 (Page.as:2644-2681, Layout.as:1709-1714; absent for this article, so absent in the ground truth).
* `ws:pageType` (Page.as:1480-1530): article `pageType` attr if set. InnerBook → "" (omitted). Restriction level 1 → `restricted`. Cover article, or page.number 0 → **`cover`**.
* `ws:lastCheckTimestamp`: `DateUtil.time` written when a page finishes loading in the editor (Page.as:4312) and passed through Page.components (l.1155). It appears only on pages the user actually opened (here only the cover). It is optional.

### 2c. PNG previews and thumbnail.png
* `thumbnail.png`: when the first article is a photobook/cover, it is rendered from page 0 at 400 px (MultiProjectDesktop.as:997-1011). Otherwise it is page 0's thumbnail (l.1294-1312). It is written first after project.xml.
* `<uid>/<name>.png`: written just before its SVG, only if the page has a valid cached thumbnail (l.1316-1320, 1250-1258). That is why only 00, 02, 44, 46 have PNGs.
* **Both are optional on load.** MultiProjectLoader stores thumbnail bytes only (MultiProjectLoader.as:103-106). `loadAsync_processFile` loads a PNG only if one with the same base name exists (MultiProjectDesktop.as:800-818).
* Zip entry order in the ground truth: `project.xml, thumbnail.png, <coverUid>/0.png, <coverUid>/0.svg, <innerUid>/00.png, 00.svg, …`. All entries are stored (method 0), with Saal "SW" signatures (see the skill's `sswprm_zip.py`).

### 2d. What is mandatory for a file to load (MultiProjectLoader.as, ProjectLoader.as, MultiProjectImporter.as)
1. A `project.xml` that parses (MultiProjectLoader.as:99-102; otherwise "project.xml not found", l.204-209).
2. At least one `<project>`/`<commodityProject>` child (l.144-150).
3. `configuratorArticleID` on the multi must resolve in the local catalog (l.270-279: "No configurator found").
4. Per sub-project (ProjectLoader.loadProjectXML, l.214-790): `articleID` (or `productID`) must resolve ("Main article ID not found", l.666-671). If `childArticleID` is missing or unknown, a child of `articleID` is picked whose `pageCount == numPages`, else the nearest one (l.731-765). That is the only use of `numPages`. If `articleID == configuratorArticleID` and a child is present, the ids are swapped (l.457-462).
5. **Total number of zip entries whose path contains ".svg" must equal Σ pageCount/subPages over the sub-projects** (ProjectLoader.as:788, MultiProjectLoader.as:113, 316-326). On a mismatch the loader calls `projectLoaded()` with no project, so **nothing opens and no error is shown**. Extra or stray SVGs also break it.
6. SVGs are assigned to a sub-project by the path prefix `<uid>/` and sorted with `name.localeCompare` (MultiProjectDesktop.as:140-155, 700-735). **Zero-padding therefore matters for ordering.** Missing layouts are padded with blank ones of the previous size (l.735-748), but step 5 normally prevents that.
7. On import (`.sswprm`), MultiProjectImporter gives the multi a **new uid and new dates** (l.103-105). It keeps the sub-project uids, copies `<uid>/*.png|*.svg` sorted by name, **adds `ws:needsCheck="1"`** to every SVG (l.193; SVG.as:36-51), and moves `images/*` into the project folder. A thumbnail is optional.
8. Not checked: `@version`, uid format, `name`, `lastCheckTimestamp`, PNGs, the `categoryID`/`topicID` values.

## 3. Other product types (generalisation)
* **Single-part products** (posters, canvas, wall art, photos, gifts, calendars sold as one article): `generateProject` with one sub-project → plain `Project`. The root element is `<project>` with the same fields as 1b. Exported as `.sswpr` (ProjectManagerDesktop.as:2122-2131); in the app's own folder it is `.sswp`. SVGs sit at the zip root (`0.svg` for 1-page items). Posters and canvas get `rotatable=true` (ArticleConverted.as:756-769), so `<rotated>true</rotated>` plus `ws:rotated="1"` in the SVG when orientation is flipped (ProjectManagerDesktop.as:411-420, Layout.as:1691-1694).
* **Calendar**: `pageCount` default 13, `subPages` 1 → `00..12.svg`. Page 0 uses PAGE_WIDTH_1 (cover sheet), the rest PAGE_WIDTH_2. The project XML adds `calendarLanguage`, `holidayList` (Settings), optional `customHolidays/holiday(time,name,familyMember)`, `hiddenHolidays`, `familyMembers`. The start month is stored inside calendar elements in the SVG (Project.as:1352-1366 builds it for metadata only). Not fully traced.
* **CommodityProject** (non-designable items, coupons): `<commodityProject>` with `@version`, `@uid`, `creationDate`, `lastSaveDate`, `articleID`, configurator fields and selections only (CommodityProject.as:550-590). `pageCount` 0, so no SVGs. It can be a child of `<multiProject>` (MultiProjectLoader.as:136-140) or be `.sswpc` on its own.
* **ImageSelectionProject** (plain print orders, `.sswpi`): `<project>` with `<articles><article uid=… priceArticle=… c1..c8>` image lists (ImageSelectionProject.as:795-850), no page SVGs. This is a different model and out of scope.
* PhotoBooklet: like Photobook, `subPages` 2. With `subPages>1` the first layout is the cover (MultiProjectDesktop.as:999-1002).

## 4. Geometry for layout tools (all values in 1/10 mm = SVG units)
Values below are the current (2026) catalog values for 9da80aeb in `GetArticleDataById-211bd01e….json` ChildArticles. The standalone 2018 file `GetArticleDataById-9da80aeb….json` is **stale** (spine 176, barcode 65/42/75/45). Use the nested one.

**Cover** (W=PAGE_WIDTH_1=4654, H=PAGE_HEIGHT_1=2880; for this book W depends on page count, 4585 at 26 pages up to 4828 at 160, and spine 120..360, per child article):
* Trim/fold-over margin (Page.calculateTrimmingBoundaries, Page.as:2380-2511): left/right `FOLDOVER_LEFT_RIGHT` 1018 (=92), top/bottom `FOLDOVER_TOP_BOTTOM` 1019 (=70). Bleed is **not** used for covers (only when not cover, l.2473). The visible cover is therefore x∈[92, 4562], y∈[70, 2810].
* Spine centred at W/2 (PageSkin.as:1078-1110, subpage width = W/2): spine edges at W/2 ± SPINE_WIDTH/2 (1017=200 → 2227..2427). Hinge/fold lines at W/2 ± (SPINE_WIDTH/2 + SPINE_FOLD_WIDTH) (1038=110 → 2117..2537) (PageSkin.as:489-494). The app warns when the hinge zone is dark (UIManager.as:2174-2185, SPINE_FOLD_WARNING_BRIGHTNESS 1176=128).
* Back = left half [92, 2227], front = right half [2427, 4562]. Keep important content away from the hinge zone: back [92, 2117], front [2537, 4562].
* Cover barcode (only if `BARCODE_COVER_VISIBLE` 1005 = true): x = BARCODE_COVER_LEFT (186), y = H − BARCODE_COVER_BOTTOM (76) − BARCODE_HEIGHT, size BARCODE_WIDTH×HEIGHT (PageSkin.as:612-621). Cover 44131477 has no 1005 and is a "without barcode" variant (`barcodeType`=2).
* Safety margin used by the image tools: border = foldover + 80 (8 mm) (ArticleDataConverted.as:2690-2706, ImageBleedEditor.as:446).

**Inner spread** (W=PAGE_WIDTH_2=4260, H=PAGE_HEIGHT_2=2760):
* Bleed `BLEED_PAGE` 1021 = 30 on all four sides → trimmed spread [30, 4230]×[30, 2730] = 420×270 mm. Gutter/fold at W/2 = 2130, no spine. Each page is 2100×2700 trimmed. Border for the image tools = bleed + 80.
* Last spread barcode (when BARCODE_PAGE_VISIBLE 1008 = true): x = W − BARCODE_PAGE_RIGHT(89) − BARCODE_WIDTH(78), y = H − BARCODE_PAGE_BOTTOM(41) − BARCODE_HEIGHT(56). DataMatrix when barcodeType 1 (PageSkin.as:622-660). **Hidden if the cover's barcodeType == 2** (l.629-641), which is the case here. Reserve the area anyway.
* No production marks for this article (productionMarksP1/P2 absent).

## 5. Pseudo-code generator
```
inputs: configurator JSON (nested), coverId, innerParentId, pageCount N, option articleNumbers, name, articleCategoryID
conf   = root; confVer = attr(conf,1163)
cover  = data(find(coverId));     cover.pageCount=2, subPages=2 unless set
inner  = data(child of innerParentId with attr1004 == N);  subPages=2 unless 1088
cover.w1/h1 (and foldover, spine, spineFold, barcode*) ← inner if ≤0        # updateMappings
now = ms; uids = createUID(now) x3
subs = sort([cover(articleID=coverId), inner(articleID=innerParentId, childArticleID=inner.id, selections)], by designerSortIndex)
write project.xml exactly as 1a/1b (2-space indent, no decl, no final newline)
for s in subs:
   number = 0
   for i in 0 .. s.pageCount/s.subPages - 1:
       first = (i==0 and s.type!='InnerBook')
       (w,h) = first ? (w1,h1) : (w2||w1, h2||h1)
       pageType = 'cover' if s.type=='Cover' or (number==0 and s.type!='InnerBook') else ''
       write s.uid/zeroPad(number, s.pageCount).svg  (2b template, white rect)
       number += (number<1 and s.type!='InnerBook') ? 1 : s.subPages
zip (stored) in order project.xml, [thumbnail.png], per sub-project per file [png], svg; convert PK→SW
```
The concrete Python is `build()` in `scripts/new_project.py`. Choosing the cover variant and the option `configuratorSelection`s is a UI decision (ConfiguratorUtil). It has not been traced; the tool should ask the user or take explicit ids. The cover ids are the configurator children with TYPE=Cover (244 of them). The options are the 14 children without TYPE.

## 6. Open points
* Default cover/option choice logic (ConfiguratorUtil, `selectionPriority`, l.~2245-2630) is not traced.
* The `categoryID`/`topicID` for calendars is not verified.
* Calendar start-date storage inside the SVG is not traced.
* Whether the designer accepts SVGs without `ws:pageType="cover"` on the cover: not tested. The importer adds needsCheck anyway, so it is probably harmless, but keep the attribute.

## 7. Verification
```
python -I scripts/new_project.py create b5dee056-0504-46d1-9bb9-f5a14e3aee53 out_dir --pages 70
# compare out_dir with an extracted app export, masking uids and 13-digit timestamps
→ IDENTICAL (modulo uids/timestamps) 36 svgs
```
The comparison masks uids (`[0-9A-F]{8}-…{12}`) and 13-digit timestamps. It then compares project.xml text byte for byte and every SVG byte for byte, mapped by sub-project position and file name. The cover `0.svg` with `ws:pageType="cover"` and `ws:lastCheckTimestamp`, the 35 identical inner spreads 00..68 (4260×2760) and the element order and whitespace of project.xml all match. The only known differences are the 1 ms creationDate skew between sub-projects in the original and the missing PNG previews/thumbnail, which are optional.
