# Saal Designer 4.7 – product configurator: reverse-engineered spec

Sources: decompiled AS3 under `src_main/scripts/com/saalGroup/` (paths below are relative to it, written `file:line`). Catalog JSON: fetched by `scripts/catalog.py` into `~/.cache/saal-project/<shop>/`.
Implementation: `scripts/new_project.py` (`option_groups()`, `resolve()`), which
reproduces the ground truth (a real "Fotokniha 21 x 28" export).

---------------------------------------------------------------------------------------------------
## 0. Data model basics

* **Article JSON** (`GetArticleDataById-<id>.json`, root key `ArticleData`): `Id`, `ArticleTypeId` (or `ArticleTypeData.Id`), `ParentArticleId`,
  `ArticleData` = list of attributes, `ChildArticles` = nested children **with full attributes**, recursively.
  Attributes come in two encodings. New files use `{"A":int,"V":str}`. Old files (2018, `articles/` path) use `{"ArticleDataAttributeIdInt":int,"ArticleDataValue":str,"ArticleDataAttributeId":guid}`
  and start with a UTF-8 BOM (open them with `utf-8-sig`).
  The int → constant-name mapping is in `services/constants/ArticleDataAttributeType.as` (also `scripts/attr_names.txt`).
* **Article type** (`services/valueObjects/convertedObjects/ArticleConverted.as:665-845`): the `TYPE` attribute (1175, e.g. `"Cover"`, `"InnerBook"`) takes precedence.
  Otherwise the type comes from `ArticleTypeId` (constants at `ArticleConverted.as:57-99`):
  Configurator `46025311-9c58-e111-8977-0050569c0015`, Photobook `3cd3cd9a-891b-466a-b42b-9d5100bff00f`, InnerBook `ea8ad7b8-1902-e011-a6b1-0050568540bf`,
  Cover `11c84dac-2257-e111-8977-0050569c0015`, AddOn `40e596a7-0f15-e111-b5a7-0050569c0015`, AddOnDesignable `bd392d03-9b1b-4416-8894-fe210b4f52a1`,
  Commodity `073e1fef-…`, Coupon `b3398819-…`, Content `80f8fc4e-…`, FAQ `ffc3b368-…`, USP `ca0228b1-…`. Anything else is "Gift".
  The type has side effects (`ArticleConverted.as:744-835`):
  * Photobook, InnerBook, Photo, PhotoBooklet set `childArticleRequired = true` (a page-count grandchild must be chosen). Their `subPages` defaults to 2.
  * Cover: `pageCount` defaults to 2 when PAGE_COUNT is absent, which is why the cover gets numPages=2.
  * AddOn: `isAddon`, pageCount 0. AddOnDesignable: `isAddon` and `isAddonDesignable`.
* **parentArticle** (`utils/tree/ArticleTreeNode.as:384-399`) is the parent node only if that parent is a *non-configurator* article.
  So the direct children of a configurator have no parentArticle. Grandchildren (the page-count variants under an InnerBook) do have one.
* **Localization.** In the current catalog every label/name attribute is a GUID. Look it up in `GetDataLocalization.json`, which is a list of `{Locale, Language, Data:{guid:text}}`
  (locales here: `cs_CZ`, `de_CZ`, `en_CZ`). Use the `cs_CZ` entry.
  Legacy `|`-separated multi-language strings (e.g. attr 1000 in the 2018 `articles/` files) are split in `ResourceManagerSG.as:789-900`.
  Index order: 0 en_GB, 1 de_DE, 2 it_IT, 3 sv_SE, 4 es_ES, 5 nl_NL, 6 fr_FR, 7 tr_TR, 8 zh_CN, 9 ru_RU, 10 pl_PL, 11 pt_PT, 12 da_DK, 13 fi_FI, 14 el_GR, **15 cs_CZ**, 16 bg_BG, 17 et_EE, 18 hu_HU, 19 lt_LT, 20 lv_LV, 21 ro_RO, 22 sk_SK, 23 sl_SI.
  Check: index 15 of attr 1000 in `GetArticleDataById-9da80aeb…json` is "Fotokniha 21 x 28". `\|` is an escaped pipe.
  Built-in UI strings (e.g. `configurator_pageCountGroupName=Počet stran`, `childArticleLabel_multiplePages={0} stránek`) are in
  `bin_export/750_…ResourceManagerDesktop_Bundle_cs_CZ….bin` (key=value text).

### Configurator attribute ids (from ArticleDataAttributeType.as)
| meaning | C1..C8 ids |
|---|---|
| GROUP_LABEL_Cn (group identity + label GUID) | 1309 1310 1311 1312 1461 1503 1504 1505 |
| ELEMENT_LABEL_Cn (item identity + label GUID) | 1305 1306 1307 1308 1478 1551 1552 1553 |
| GROUP_SORT_INDEX_Cn | 1054 1058 1059 1118 1457 1491 1492 1493 |
| ELEMENT_SORT_INDEX_Cn | 1106 1107 1108 1121 1475 1545 1546 1547 |
| RECOMMENDED_Cn (UI badge only) | 1165 1262 1263 1264 1476 1548 1549 1550 |
| MINIMUM_Cn | 1563 … 1570 |

Single attributes:
* 1161 CONFIGURATOR_ARTICLE_GROUP (int, default 0)
* 1742 SELECTION_PRIORITY (int). 1052 SELECTED=true is the same as priority 100 (`ArticleDataConverted.as:4775-4786`).
* 1259 EXCLUDE_FROM_CONFIGURATOR
* 1258 COMBINATION_REPLACEMENTS
* 1162 CONFIGURATOR_BANS
* 1004 PAGE_COUNT
* 1020 ARTICLE_NUMBER
* 1053 DESIGNER_SORT_INDEX
* 1163 VERSION (configuratorVersion)
* 1267 NAME
* 1285 / 1329 SUB_CATEGORY_C1 / SUB_CATEGORY_SORT_INDEX_C1 (UI sub-lists only)
* 1278 SUB_GROUP_LABEL_C1

---------------------------------------------------------------------------------------------------
## 1. How a configurator defines option groups and items

A configurator article (type 46025311…) is just a container. **Each of its descendants is one concrete orderable article (one combination).**
Group membership is not stored on the configurator. It is spread over the children:

* **Group** = the GUID in `GROUP_LABEL_Cn` of a child, scoped by the child's `CONFIGURATOR_ARTICLE_GROUP`.
  `ArticleGroup.createOrAdd` merges by `(label, configuratorArticleGroup)` (`valueObjects/ArticleGroup.as:39-52`). The slot number n does not matter for identity.
* **Item** = the GUID in the matching `ELEMENT_LABEL_Cn` of that child. Every child carrying the same (group, element) pair is collected into the same `ConfiguratorGroupItem.articleTreeNodes`
  (`services/valueObjects/convertedObjects/ConfiguratorUtil.as:2486-2565`).
* **Page-count group** (`ConfiguratorUtil.as:3615-3626`, `2563-2587`). A grandchild whose parent is a Photobook/InnerBook/PhotoBooklet and which has no GROUP_LABEL_C1 goes into the synthetic group `configurator_pageCountGroupName` ("Počet stran").
  Its item name is `ELEMENT_LABEL_C1` if present, otherwise `"{pageCount} stránek"` (InnerBook/PhotoBooklet use pageCount as is; Photobook uses pageCount−subPages).
  Such a group has `isPageCount=true` and `isChildArticleGroup=true`. That flag is set when any member has a parentArticle (`ConfiguratorUtil.as:2470-2480`, ctor `valueObjects/ConfiguratorGroup.as:82-97`).
  Items with the same name under different inner books (e.g. "70 stránek" under each paper) merge into one item with several nodes.
* **Article groups.** `createConfiguratorGroups` (`ConfiguratorUtil.as:922-1148`) collects the distinct `configuratorArticleGroup` values of all children, sorted numerically.
  It then calls `extractGroupLabels(node, …, groupNo, depth)` (`ConfiguratorUtil.as:3221-3700`) once per value. That function recurses through the tree and:
  * skips `excludeFromConfigurator` or discontinued articles together with their subtree (3237);
  * puts Content/FAQ/USP articles into `contentArticles`, not into groups (3241-3248);
  * skips non-configurator nodes whose configuratorArticleGroup ≠ groupNo, together with their subtree (3250). Grandchildren therefore inherit their inner book's article group;
  * gathers group sort indices (non-addons only), and then calls createOrAdd for C1..C8 (3628-3667).

  Group-level metadata (sort index, type, display mode, upgrade heading, initiallyExpanded) is merged across all children of a configurator (`utils/tree/ArticleTreeNode.as:403-~1600`, the `isConfigurator` branch).
* **Special groups**, created in createConfiguratorGroups and having `configuratorArticleGroup = -1` and `isSpecial`:
  * sliding-scale quantity ("configurator_slidingScalePrices_groupName"). This only exists when prices have quantity ranges, i.e. it needs GetPriceData;
  * orientation (landscape/portrait), only if every article is `rotatable`;
  * a design group (`addDesignGroup`, `ConfiguratorUtil.as:78`).

  None of these exist for photo books.
* **Item order** (`ConfiguratorUtil.as:2843-2915`, `2382-2405`): item.sortIndex = the minimum positive ELEMENT_SORT_INDEX_Cn over its nodes (INT_MAX if none). Ties are broken by a natural string compare of the localized name.
  An individual-size item always goes last.
* **Group order**: `compareGroup` (`ConfiguratorUtil.as:2407`) on sortIndex. The configurator's own GROUP_SORT_INDEX_Cn overrides via `ConfiguratorGroupSortIndex` (`ConfiguratorUtil.as:2462-2470`).
* **Default item** (`ConfiguratorUtil.as:2832-2836`, `2928`): the first item, in scan order, that holds a node with a strictly higher SELECTION_PRIORITY than seen so far (start value 0).
  If no node has a priority, the default is `items[0]` after sorting (`ConfiguratorGroup.selectedItem` getter, `ConfiguratorGroup.as:99-106`).
  RECOMMENDED_C1 does not set the default. It is only a badge: in `screens/PageCountWindow.as:166-197` the three suggested page counts are A = MINIMUM item (or the first), B = RECOMMENDED==1 item (or the item at n/3), C = the last.
* **Validity / combination rules**:
  1. A selection is valid only if each article group resolves to exactly one non-addon article (see §2). Otherwise getProjectData logs "Project can't be generated" and returns null.
  2. `CONFIGURATOR_BANS` (1162) on the configurator is parsed by `parseBans` (`ArticleDataConverted.as:6413-6460`). Syntax: `(id,id,…)(id,…)|(…)…`, where `|` separates ban groups and each `(…)` is a set of article ids.
     A combination is banned if, in some ban group, every set contains at least one selected article (`isBannedCombination`, `ArticleDataConverted.as:6362-6411`).
     The b5dee056 configurator has no bans.
  3. Price validity. `updatePrices` (`ConfiguratorUtil.as:2035-2381`) calls calculatePrice on the resolved articles. `CalculatedPrice.isValid` (`valueObjects/CalculatedPrice.as:145-160`) needs a currency, an amount ≥ 0 and not discontinued.
     Discontinuation comes from price validity dates (`ArticleConverted.as:280-320`), so **GetPriceData is required to know whether an item is orderable**. It is not downloaded here, so this cannot be checked offline.
  4. `findValidCombination` (`ConfiguratorUtil.as:1252-1311`) is the UI repair step after the user changes group X.
     For each other non-special group in order, it tries items after the current one, then items before it (skipping individual-size items), until `updatePrices(...)` returns a valid price. If none is valid, it restores the old item.
     `findValidCombinationParent` (1313-1372) does the same for the parent (category-level) groups, using "findArticleTreeNodes non-empty" as the test.
  5. `COMBINATION_REPLACEMENTS` (1258), described in §2 step 5.

### Parent groups (choosing *which* configurator)
The configurators of one category carry GROUP_LABEL/ELEMENT_LABEL themselves.
`createConfiguratorParentGroups(categoryNode)` (`ConfiguratorUtil.as:1150-1199`) builds groups with `forConfiguratorParent=true` from them.
For b5dee056 these are: C1 "Formát" = "21 x 28" (GROUP_SORT_INDEX_C1 1), C2 "Tloušťka papíru" = "normální" (sort 5), and SUB_GROUP_LABEL_C1 "Oblíbené formáty:;Všechny formáty:".
Selecting Formát and Tloušťka papíru inside category "Fotografická kniha v tvrdých deskách" picks the configurator. The format is not a group inside the configurator.

### What the b5dee056 ("Fotokniha 21 x 28") configurator contains
It has 263 direct children: 244 Cover (group 1), 5 InnerBook (group 0, no 1161; four with 68 page-count grandchildren, one with 48), and 14 gift boxes (8 AddOn plus 6 AddOnDesignable, group 0). The prototype outputs:

| article group | group (cs) | items | default |
|---|---|---|---|
| 0 | Spready (paper) | art print, lesklý fotografický papír, Hedvábný fotografický papír, profesionální tisk - mat, fotografický papír matný | lesklý fotografický papír (211bd01e has SELECTION_PRIORITY 100) |
| 0 | Počet stran (synthetic) | 26 … 160 stránek (68 items) | items[0] by sort ("26 stránek"); "70 stránek" is RECOMMENDED |
| 0 | Dárkové balení | 14 items (žádné, koženka černá, …) | žádné (30109116, priority 100) |
| 1 | Obálka | 29 items (matný, lesklý, metalická zlatá, …) | matný (44131477, priority 100) |
| 1 | Polstrování obalu | polstrované / nepolstrované | nepolstrované |
| 1 | Čárový kód | bez čárového kódu / standard | bez čárového kódu |
| 1 | Speciální povrchová úprava | žádné / stříbro / zlato / růžové zlato | žádné |
| 1 | Logo | bez / s logem | bez |

---------------------------------------------------------------------------------------------------
## 2. From choices to sub-projects: `findArticleTreeNodes` + `getProjectData`

### `ArticleDataConverted.findArticleTreeNodes(groups)` (`ArticleDataConverted.as:847-2504`)
This is called with the groups of one article group.
1. For each non-special group (forConfiguratorParent must match the parameter):
   * if `isChildArticleGroup` (page count): keep it aside;
   * else take `selectedItem.articleTreeNodes`. Addon nodes go to an addon list. Non-addon nodes go to the candidate list, and the group is recorded as a "matching group" (912-972). A group whose selected item contains only addons is *not* a matching group.
2. Addons: an addon node is kept if **every** (GROUP_LABEL_Cn, ELEMENT_LABEL_Cn) pair it carries equals (group.name, selectedItem.name) of some selected group (975-1050).
3. Main article: the **first** candidate (in child sort order) whose label pairs include the selected (group, item) of **every** matching group, for 1..8 matching groups (1074-2430).
   If there is no matching group but there are child-article groups, the selected page-count node is taken directly (1055-1080).
4. If the main article has `childArticleRequired`, the node returned in its place is the node of the selected page-count item **whose parent is that main article** (2431-2475).
5. If the result contains only addons, it is cleared (2476-2496).

### `ConfiguratorUtil.getProjectData(groups, configuratorNode, individualSizes, quantity)` (`ConfiguratorUtil.as:1468-1825`)
1. Collect the article-group numbers ≥ 0, sorted (1500-1510).
2. For each article group g:
   * Run findArticleTreeNodes on the groups with that number (1520-1590).
   * Addon nodes are split off. An AddOnDesignable becomes its *own* ProjectData (a separate designable sub-project). A plain AddOn is appended to `configuratorArticles` (1593-1627).
   * Exactly one node must remain. Otherwise, if commodities or coupons exist they are added, else it returns null (1628-1670).
   * If `node.parentArticle` exists (a page-count grandchild): `articleTreeNode = parent` (the inner book) and `childArticle = node`. Otherwise `articleTreeNode = node` and `detail = data.detail` (1697-1716).
3. **Combination replacements** (1736-1800). For each resolved top-level article A that has `combinationReplacementArticles`: if any *other* resolved article (or its parentArticle) has an id listed in A's map, A is swapped for the replacement node.
   The map is parsed by `parseCombinationReplacements` (`ArticleDataConverted.as:6536-6600`). Format: `"id1, id2, …: replacementId | …"`, and the replacement is looked up globally via `serviceManager.findArticle`.
   If the replacement is not found, it maps to a dummy and getProjectData throws error 8217.
4. Sort the result with `compareByConfiguratorArticleGroup` (875-920): non-designable-addon before designable-addon, then by configuratorArticleGroup ascending.

### Generating the project (`ProjectManagerDesktop.as:309-460`, `project/Project.as:1060-1140`, `project/MultiProject.as:800-820,1163`)
* One `Project` per ProjectData. Fields:
  * articleID = articleTreeNode.article.id
  * childArticleID = childArticle.id
  * configuratorArticleID = configurator id
  * configuratorVersion = configurator VERSION (1163), written only if > 0
  * `<configuratorSelections><configuratorSelection articleNumber=…/>` = ARTICLE_NUMBER of each configuratorArticles entry (`Project.as:1093-1120`)
  * numPages = (childArticle ?? article).data.pageCount (`Project.as:1125-1138`)
* If there is more than one Project, they are wrapped in a `MultiProject`. It also gets configuratorArticleID, configuratorVersion, articleCategoryID (the category the user picked in the UI) and designLineSet.
  The sub-projects are sorted by **DESIGNER_SORT_INDEX** (`MultiProject.as:817`, compareByDesignerSortIndex at 231) and written in that order (1163). Cover (1053=2) therefore comes before inner (1053=3).
* `categoryID`/`topicID` (9ad91ddd-…) are the *design catalogue* category and topic (`Project.as:1060-1064`, `_designCategoryID/_designTopicID`). They come from the design catalog (designs/designCatalog), not from the configurator.
  This spec does not trace where they come from. To reproduce them, copy them from the ground truth or treat them as "no design".

### Restoring a saved project (reverse direction)
* `ProjectLoader.as:702-721` maps each `configuratorSelection@articleNumber` back with `serviceManager.findArticleWithArticleNumber`. That is a *global, first match* linear search (`ServiceManager.as:691-710`).
  Article numbers are not unique: 30107206 is shared by inner 211bd01e and all 68 of its page-count children. That is why only addon numbers are stored.
* `ProjectLoader.as:1020-1024` then runs `configurator.data.group(node)` (= createConfiguratorGroups), `autoSelect(nodesToSelect, configuratorArticles, …)` (`ArticleDataConverted.as:2573-2690`) and getProjectData.
* `ConfiguratorUtil.select` (`ConfiguratorUtil.as:1948-2033`, `3802-3888`) is an exhaustive Cartesian search over all non-special group item indices. Kept combinations are those whose findArticleTreeNodes contains the target article (or a child of it) and that have a price.
  It ranks them by number of matches with the saved configuratorArticles (descending), then by price (ascending). The best one becomes the selection.

---------------------------------------------------------------------------------------------------
## 3. Worked example: reproducing the ground truth

The configurator b5dee056 is in `GetArticleDataById-b5dee056-….json` (it also appears as a skeleton in GetArticleData.json).

Choices: all defaults, plus Počet stran = "70 stránek".
* Article group 0 (inner + gift box):
  * Spready = "lesklý fotografický papír" (GUID 860c9fb9…). Its only non-addon node is **211bd01e** (TYPE InnerBook, no 1161 → group 0, ELEMENT_LABEL_C1 860c9fb9, SELECTION_PRIORITY 100, ARTICLE_NUMBER 30107206), which is therefore the main article.
  * Dárkové balení = "žádné" holds only addons, so it is not a matching group. The addon **979a5a37…** (type 40e596a7 = AddOn, ARTICLE_NUMBER **30109116**, NAME "Žádná dárková krabička", GROUP_LABEL_C1 65412e2d "Dárkové balení" / ELEMENT_LABEL_C1 b3313df4 "žádné", SELECTION_PRIORITY 100) has all its pairs selected, so it is kept. It becomes `configuratorArticles`, which yields `<configuratorSelection articleNumber="30109116"/>`.
  * Because 211bd01e is an InnerBook (childArticleRequired), the page-count item "70 stránek" is resolved to its node whose parent is 211bd01e. That node is **9da80aeb** (PAGE_COUNT 70, SPINE_WIDTH 200, RECOMMENDED_C1 1, no labels, so its name is "{0} stránek").
  * Result: articleID = 211bd01e, childArticleID = 9da80aeb, numPages = 70.
* Article group 1 (cover):
  * Obálka = matný (33f13b3d), Polstrování = nepolstrované (e492821b), Čárový kód = bez (e61846d9), Speciální úprava = žádné (b3313df4), Logo = bez (7d3aa21a).
  * The first cover carrying all five pairs is **44131477** (ARTICLE_NUMBER 30107273, CONFIGURATOR_ARTICLE_GROUP 1, TYPE Cover, SELECTION_PRIORITY 100, so it is also the default).
  * Result: articleID = 44131477, no child, numPages = 2 (Cover default pageCount).
* Combination replacement check: 44131477 has `1258 = "5a1e65a5…, 835854db…, 81987ef7…, 1fce7977…: 8498f25b…"`. 81987ef7 is the inner "profesionální tisk - mat" (FBPB2128M) and 1fce7977 is "art print" (FBPB2128AP).
  The selected inner 211bd01e is not in the list, so there is no replacement.
  Had the user picked art print, the cover would silently become **8498f25b** (FBPC2128MWB). That cover has identical labels but EXCLUDE_FROM_CONFIGURATOR=true, so it is only reachable through this replacement.
* MultiProject: configuratorArticleID = b5dee056, configuratorVersion = 1 (attr 1163), articleCategoryID = 1b9d5f33 (the category "Fotografická kniha v tvrdých deskách" it was picked from).
  Sub-projects are ordered cover (DESIGNER_SORT_INDEX 2), then inner (3).

`new_project.py create` resolves exactly:
```
articleID 211bd01e-… childArticleID 9da80aeb-… numPages 70 configuratorSelections ['30109116']
articleID 44131477-… childArticleID None       numPages 2  configuratorSelections []
```
Where each id lives:
* 30109116 and 44131477: direct children of b5dee056.
* 211bd01e: direct child of b5dee056 (it also has its own top-level-style file `GetArticleDataById-211bd01e`, whose ParentArticleId is b5dee056 and which has the same 68 children).
* 9da80aeb: a child of 211bd01e.
* In GetArticleData.json all four appear only as `{"Id":…}` skeleton entries.

### Pseudo-code
```python
def load_tree(cfg_json):             # GetArticleDataById-<configuratorId>.json
    node = Node(id, attrs={A:V}, type=attrs.get(1175) or TYPE_BY_ID[ArticleTypeId],
                group=int(attrs.get(1161, 0)), prio=int(attrs.get(1742, 100 if attrs.get(1052)=='true' else 0)),
                pageCount=int(attrs[1004]) if 1004 in attrs else (2 if type=='Cover' else None),
                children=[...recursive...])
    node.parentArticle = parent if parent and parent.type != 'Configurator' else None

def build_groups(cfg):
    groups = {}                                   # (articleGroup, groupLabel) -> {itemLabel: [nodes]}
    for g in sorted({c.group for c in cfg.children}):
        def visit(n, depth):
            if n.attrs.get(1259) == 'true': return
            if n.type in ('Content','FAQ','USP'): return
            if n.type != 'Configurator' and n.group != g: return
            for c in n.children: visit(c, depth+1)
            if depth == 0: return
            if n.parentArticle and n.parentArticle.type in ('Photobook','InnerBook','PhotoBooklet') and not GL1(n):
                add(groups, g, PAGECOUNT, EL1(n) or f"{n.pageCount} stránek", n)     # isChildArticleGroup
            for k in 1..8:
                if GL(n,k): add(groups, g, GL(n,k), EL(n,k), n)
        visit(cfg, 0)
    # item sort: min ELEMENT_SORT_INDEX_Ck>0, then natural compare of cs label
    # default item: first item holding a node with highest prio>0, else items[0]
    return groups

def resolve(groups, selection, g):
    sel = {lab: selection[(g, lab)] for (gg, lab) in groups if gg == g}
    matching, cands, addons = [], [], []
    for lab, item in sel.items():
        if lab == PAGECOUNT: continue
        nodes = groups[(g, lab)][item]
        addons += [n for n in nodes if n.isAddon]
        non = [n for n in nodes if not n.isAddon]
        if non: matching.append((lab, item)); cands += non
    keep_addons = [a for a in addons if all(sel.get(l) == e for l, e in pairs(a))]
    main = next(c for c in cands if all(p in pairs(c) for p in matching))
    child = None
    if main.childRequired:
        child = next(n for n in groups[(g, PAGECOUNT)][sel[PAGECOUNT]] if n.parent is main)
    return main, child, keep_addons

def project_data(cfg, groups, selection):
    out = []
    for g in article_groups:
        main, child, addons = resolve(groups, selection, g)
        for a in addons:
            if a.isAddonDesignable: out.append(PD(article=a))        # own sub-project
        out.append(PD(article=main, child=child,
                      selections=[a.attrs[1020] for a in addons if not a.isAddonDesignable]))
    apply_combination_replacements(out)          # attr 1258 on top-level articles
    check_bans(cfg.attrs.get(1162), out)         # optional
    out.sort(key=lambda p: int((p.child or p.article).attrs.get(1053, INT_MAX)))   # MultiProject order
    for p in out: p.numPages = (p.child or p.article).pageCount
    return out
```

---------------------------------------------------------------------------------------------------
## 4. Which catalog files are needed; URL rules

Base: `ServiceManager.baseURL = "https://photoservice.cloud/ArticleResources/DataStore/"` (`services/ServiceManager.as:149`).
`identifier = MD5(GetClientResellerData.ClientResellerData.Identifier)` (`ServiceManager.as:430`). I verified this: md5 of "6a40621e-…--727e0869-…" = b5868628be6878996d5401ae35dd80fe.

Global files, all under `data/<identifier>/<Name>.json.zip` (`services/servicePortal/ServicePortal.as:193-525,761`), sequenced via DumpInfo (`ServiceManager.as:2412-2470`):
* GetDumpInfo
* GetClientResellerData (+Attributes)
* GetArticleCategories
* GetArticleCategoryDataAttributes
* GetArticleData: only a skeleton tree (Id, ArticleTypeId, ArticleCategories, ChildArticles ids). No attributes, so not even configurator names.
* GetArticleDataAttributes (GUID → int key; not needed when files use `A`)
* GetDataLocalization
* GetPriceData: only needed for prices and validity/discontinued.

Per-article detail: `ServicePortal.getArticleDataByID` (`ServicePortal.as:359-378`):
* primary `<base>data/<identifier>/GetArticleDataById-<id>.json.zip`, with fallback `<base>articles/GetArticleDataById-<id>.json.zip`. The downloadManager's second URL is used on failure;
* **if `reseller.HasIndividualArticleData` is false, only the `articles/` URL is used** (`ServiceManager.as:2760`, `Reseller.as:119`). This reseller has `HasIndividualArticleData: true`.

**Only top-level articles are requested.** `requestDetailedArticleData` (`ServiceManager.as:2765-2800`) skips nodes whose parent is an ArticleTreeNode: "if(!_loc7_) requestArticleData".
Children and grandchildren arrive with full attributes inside the parent's file. So **GetArticleDataById for children is not needed**.
That explains the observed behaviour: `data/<identifier>/GetArticleDataById-9da80aeb…` returns 403 (no such per-reseller file), while the `articles/` copies of 9da80aeb/44131477 are stale 2018 files in the old format. Do not rely on those.
Priority bookkeeping (`ServiceManager.as:1126-1129,1198-1200`) also lists both URLs, which confirms the same pair rule.

The minimum for the configurator is GetArticleCategories + GetArticleCategoryDataAttributes + GetArticleData + GetDataLocalization + GetArticleDataById-<configuratorId> (one file per product). GetPriceData is optional and only matters for validity checking.

---------------------------------------------------------------------------------------------------
## 5. Listing products for the user (Czech)

* Category tree: `GetArticleCategories.json` → `ArticleCategoriesData[]`, recursive through `ChildCategories`. Each has Id, ParentId, SortIndex (≤0 → INT_MAX, `valueObjects/ArticleCategory.as:145-149,356-360`), English `Name` and `ArticleCategoryData[{ArticleCategoryDataAttributeId, ArticleCategoryDataValue}]`.
  Map the attribute GUID to an int key with `GetArticleCategoryDataAttributes.json`. Keys (`ArticleCategory.as:18-34`): **1006 NAME** (a localization GUID, so Czech = cs_CZ[value]), 1005 DESCRIPTION, 1007 ARTICLE_GROUP_MAIN, 1010 IMAGE, 1014 DESIGN_LINE_SET.
* Category membership: each top-level article in `GetArticleData.json` has `ArticleCategories:[{Id, SortIndex}]`. Invert that to get a category → articles map, and sort by that SortIndex. An article can be in several categories.
* Keep articles with ArticleTypeId = Configurator (46025311…). Configurators sort in front of sub-categories unless the article has sortConfiguratorBehindCategories (`ArticleConverted.as:836-839`).
* Product names need each configurator's GetArticleDataById: NAME 1267 → cs_CZ. For example, b5dee056 → "Fotokniha 21 x 28".
  The category-level options (Formát, Tloušťka papíru) are the configurators' own GROUP_LABEL/ELEMENT_LABEL pairs (§1 "Parent groups").
* Example (`new_project.py categories` / `products`): "Fotokniha" (2866d53a) → "Fotografická kniha v tvrdých deskách" (1b9d5f33, 8 configurators incl. b5dee056), "Fotokniha v tvrdých deskách XT (extra silná)", "Fotokniha Professional Line", "Fotokniha v měkkých deskách", "Portfolio album", "Saal Box"…; then "Nástěnné umění", "Fotografie", and so on.

---------------------------------------------------------------------------------------------------
## 6. Not determined / caveats
* `categoryID`/`topicID` of the multiProject come from the design catalog, not the configurator. Not traced.
* Validity against prices and discontinuation needs GetPriceData, which was not fetched. Without it a tool may produce a combination the shop rejects.
* Unknown attribute ints seen in this data (1035, 1166, 1318, 1333, 1355, 1365, 1366, 1436, 1686, 1778/1779, 1816, 1878/1879, 1900, 1904, 1913, 1918) have no constant in ArticleDataAttributeType.as. They are presumably newer than 4.7 and are ignored by this app version.
* `findArticleTreeNodes` picks the **first** matching candidate in child order (`ArticleTreeNode.sortChildArticles` / `compareChildArticles`, `utils/tree/ArticleTreeNode.as:48+`, `1831`).
  new_project.py uses JSON order, which worked here because duplicates are excluded (1259). A full port should implement compareChildArticles.
* `autoSelectBasedOnCurrentProject*` (`ConfiguratorUtil.as:148-750`) is not specified here. It handles upgrade and conversion of existing projects.
* The 70-page choice in the ground truth is the RECOMMENDED page count. The default selection by the algorithm would be "26 stránek". The app also lets the user choose in PageCountWindow.
