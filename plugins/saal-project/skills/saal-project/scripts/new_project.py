#!/usr/bin/env python3
"""Choose a Saal product from the public catalog and create a blank project.

Reproduces Saal Designer 4.7's configurator and new-project logic (see
references/configurator.md and references/newproject.md). Verified: for
"Fotokniha 21 x 28" + 70 pages it yields the same project.xml and 36 SVGs as
the app (ignoring random uids/timestamps).

  new_project.py categories                         category tree (Czech names)
  new_project.py products <categoryId>              configurators (= products) in it
  new_project.py options  <configuratorId>          option groups, items, defaults
  new_project.py create   <configuratorId> <out.sswprm|out_dir>
                 [--pages N] [--name NAME] ["Group=Item" ...]

Group/Item are the Czech labels printed by `options` (page count group is
"Počet stran", items like "40 stránek"; --pages N is a shortcut). Unchosen
groups take the app's default. Photo books only (cover + inner book) for now.
Orderability (prices/discontinued items) is NOT checked.
"""
import io
import json
import random
import sys
import time
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).parent))
import catalog as cat  # noqa: E402
import sswprm_zip  # noqa: E402

T_CONF = "46025311-9c58-e111-8977-0050569c0015"
T_ADDON = "40e596a7-0f15-e111-b5a7-0050569c0015"
T_ADDOND = "bd392d03-9b1b-4416-8894-fe210b4f52a1"
T_PB = "3cd3cd9a-891b-466a-b42b-9d5100bff00f"
T_INNER = "ea8ad7b8-1902-e011-a6b1-0050568540bf"
T_COVER = "11c84dac-2257-e111-8977-0050569c0015"
TYPES = {T_PB: "Photobook", T_INNER: "InnerBook", T_COVER: "Cover", T_ADDON: "AddOn",
         T_ADDOND: "AddOnDesignable", T_CONF: "Configurator"}
GL = [1309, 1310, 1311, 1312, 1461, 1503, 1504, 1505]   # GROUP_LABEL_C1..C8
EL = [1305, 1306, 1307, 1308, 1478, 1551, 1552, 1553]   # ELEMENT_LABEL_C1..C8
PAGE = "configurator_pageCountGroupName"
PAGE_LABEL = "Počet stran"
VERSION = "d4.7.386"                                    # GlobalManager.fullVersion
LAYOUTS_SIMPLE = "9ad91ddd-2087-841e-197e-f43744139f04"  # UILayouts.as:116
NS = ('xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
      'xmlns:ws="http://www.saal-digital.de/photoProductOrderSoftware" '
      'xmlns:wsBorderStyle="http://www.saal-digital.de/photoProductOrderSoftwareBorderStyle" '
      'xmlns:wsMaskStyle="http://www.saal-digital.de/photoProductOrderSoftwareMaskStyle" '
      'xmlns:ImSo="http://www.imagingsolutions.ch/ImSo"')

_CS = None


def L(guid):
    """Czech label for a localization GUID (PAGE group has a fixed label)."""
    global _CS
    if guid == PAGE:
        return PAGE_LABEL
    if _CS is None:
        _CS = cat.localization()
    return _CS.get(guid, guid) if guid else guid


class Node:
    def __init__(self, j, parent):
        self.j, self.id, self.parent = j, j["Id"], parent
        self.a = {e.get("A", e.get("ArticleDataAttributeIdInt")): e.get("V", e.get("ArticleDataValue"))
                  for e in j.get("ArticleData") or []}
        tid = (j.get("ArticleTypeId") or (j.get("ArticleTypeData") or {}).get("Id", "")).lower()
        self.type = self.a.get(1175) or TYPES.get(tid, "Gift")
        self.is_conf = self.type == "Configurator"
        self.is_addon = self.type in ("AddOn", "AddOnDesignable")
        self.child_required = self.type in ("Photobook", "InnerBook", "Photo", "PhotoBooklet")
        self.group = int(self.a.get(1161, 0))
        self.prio = int(self.a.get(1742, 100 if self.a.get(1052) == "true" else 0))
        self.page_count = int(float(self.a[1004])) if 1004 in self.a else (2 if self.type == "Cover" else None)
        self.parent_article = parent if parent and not parent.is_conf else None
        self.children = [Node(c, self) for c in j.get("ChildArticles") or []]

    def pairs(self):
        return [(self.a.get(GL[i]), self.a.get(EL[i])) for i in range(8) if self.a.get(GL[i])]


def restricted(n):
    """True when the app forbids design on the page (DESIGNER_RESTRICTION_LEVEL 1),
    e.g. cork/fabric/leatherette covers: anything placed there is ignored."""
    return str(n.a.get(1170, "0")) == "1"


def find_node(n, node_id):
    if n.id == node_id:
        return n
    for c in n.children:
        hit = find_node(c, node_id)
        if hit:
            return hit
    return None


def project_restrictions(project_dir):
    """{sub-project uid: True if its pages cannot be designed} for an extracted project."""
    import xml.etree.ElementTree as ET
    x = ET.parse(Path(project_dir) / "project.xml").getroot()
    root = Node(cat.article(x.findtext("configuratorArticleID")), None)
    out = {}
    for p in x:
        if p.get("uid"):
            n = find_node(root, p.findtext("childArticleID") or p.findtext("articleID"))
            out[p.get("uid")] = bool(n and restricted(n))
    return out


def option_groups(root):
    groups = {}

    def collect(n, g, depth):
        if n.a.get(1259) == "true":            # excluded from configurator
            return
        if not n.is_conf and n.group != g:
            return
        for c in n.children:
            collect(c, g, depth + 1)
        if depth == 0:
            return
        labels = []
        if n.parent_article is not None and n.child_required and not n.a.get(GL[0]):
            labels.append((PAGE, n.a.get(EL[0]) or f"{n.page_count} stránek"))
        labels += n.pairs()
        for lab, item in labels:
            groups.setdefault((g, lab), {}).setdefault(item, []).append(n)

    for g in sorted({c.group for c in root.children}):
        collect(root, g, 0)
    return groups


def default_item(items):
    best, bp = None, 0
    for name, nodes in items.items():
        for n in nodes:
            if n.prio > bp:
                bp, best = n.prio, name
    return best if best is not None else next(iter(items))


def label_of(item):
    return item if isinstance(item, str) and item.endswith("stránek") else L(item)


def resolve(root, groups, choices):
    """choices: {czech group label: czech item label}. Returns sub-project dicts."""
    sel = {k: default_item(v) for k, v in groups.items()}
    for glab, ilab in choices.items():
        keys = [k for k in groups if L(k[1]) == glab]
        if not keys:
            raise SystemExit(f"unknown option group {glab!r}; see `options`")
        for k in keys:
            hit = [i for i in groups[k] if label_of(i) == ilab]
            if not hit:
                raise SystemExit(f"{glab!r} has no item {ilab!r}; choose from "
                                 f"{[label_of(i) for i in groups[k]]}")
            sel[k] = hit[0]
    subs = []
    for g in sorted({k[0] for k in groups}):
        chosen = {lab: sel[(gg, lab)] for gg, lab in groups if gg == g and lab != PAGE}
        addons, cands, match = [], [], []
        for lab, item in chosen.items():
            nodes = groups[(g, lab)][item]
            plain = [n for n in nodes if not n.is_addon]
            addons += [n for n in nodes if n.is_addon]
            if plain:
                match.append((lab, item))
                cands += [n for n in plain if n not in cands]
        addons = [a for a in dict.fromkeys(addons) if all(chosen.get(l) == e for l, e in a.pairs())]
        main = next((c for c in cands if all(p in c.pairs() for p in match)), None)
        if main is None:
            raise SystemExit(f"no product matches the choices in article group {g}")
        child = None
        if main.child_required:
            page_item = sel.get((g, PAGE))
            child = next((n for n in groups[(g, PAGE)].get(page_item, []) if n.parent is main), None)
            if child is None:
                raise SystemExit(f"page count {page_item!r} not available for this paper/variant")
        subs.append({"main": main, "child": child,
                     "selections": [a.a.get(1020) for a in addons if a.type != "AddOnDesignable"]})
    return subs


def geometry(n):
    a = n.a
    t = a.get(1175, n.type)
    pc = int(float(a[1004])) if 1004 in a else (2 if t == "Cover" else 1)
    sub = int(a[1088]) if 1088 in a else (2 if t in ("Cover", "InnerBook", "Photobook", "PhotoBooklet") else 1)
    f = lambda k: float(a.get(k, 0) or 0)
    return {"type": t, "pageCount": pc, "subPages": sub, "w1": f(1013), "h1": f(1014),
            "w2": f(1015), "h2": f(1016), "sort": int(a.get(1053, 0) or 0) or 2147483647}


def create_uid(now_ms):
    r = lambda k: "".join(random.choice("0123456789ABCDEF") for _ in range(k))
    return f"{r(8)}-{r(4)}-{r(4)}-{r(4)}-{(now_ms & 0xFFFFFFFF):08X}{r(4)}"


def fixed(x):
    return f"{x:.6f}".rstrip("0").rstrip(".")


def svg_page(w, h, cover, ts):
    extra = (' ws:pageType="cover"' + f' ws:lastCheckTimestamp="{ts}"') if cover else ""
    W, H = fixed(w), fixed(h)
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">\n'
            f'<svg version="1.1" viewBox="0 0 {W} {H}" width="{fixed(w / 10)}mm" height="{fixed(h / 10)}mm" '
            f'preserveAspectRatio="none"{extra} {NS}>\n  <defs/>\n  <g>\n'
            f'    <rect x="0" y="0" width="{W}" height="{H}" style="fill:#ffffff"/>\n  </g>\n</svg>')


def build(root, subs, name):
    """Return {relative path: text} of an extracted blank project."""
    conf_version = int(root.a.get(1163, 0) or 0)
    art_cat = next((c["Id"] for c in root.j.get("ArticleCategories") or [] if c.get("ParentId")), None)
    now = int(time.time() * 1000)
    parts = []
    for s in subs:
        d = geometry(s["child"] or s["main"])
        parts.append({**s, "uid": create_uid(now), "d": d})
    inner = next((p["d"] for p in parts if p["d"]["type"] == "InnerBook"), None)
    for p in parts:   # cover inherits sizes from the inner book (MultiProject.as:1717-1767)
        if p["d"]["type"] == "Cover" and inner:
            p["d"]["w1"] = p["d"]["w1"] or inner["w1"]
            p["d"]["h1"] = p["d"]["h1"] or inner["h1"]
    parts.sort(key=lambda p: p["d"]["sort"])
    if {p["d"]["type"] for p in parts} - {"Cover", "InnerBook"}:
        raise SystemExit("only photo books (cover + inner book) are supported so far")

    head = lambda indent: [f"{indent}<name>{escape(name)}</name>", f"{indent}<quantity>1</quantity>",
                           f"{indent}<creationDate>{now}</creationDate>", f"{indent}<lastSaveDate>{now}</lastSaveDate>"]
    conf = [f"<configuratorArticleID>{root.id}</configuratorArticleID>"] + \
           ([f"<configuratorVersion>{conf_version}</configuratorVersion>"] if conf_version > 0 else [])
    X = [f'<multiProject version="{VERSION}" uid="{create_uid(now)}">'] + head("  ")
    if art_cat:
        X.append(f"  <articleCategoryID>{art_cat}</articleCategoryID>")
    X += [f"  <categoryID>{LAYOUTS_SIMPLE}</categoryID>", f"  <topicID>{LAYOUTS_SIMPLE}</topicID>"]
    X += ["  " + c for c in conf]
    files = {}
    for p in parts:
        d = p["d"]
        X += [f'  <project version="{VERSION}" uid="{p["uid"]}">'] + head("    ")
        X += [f"    <articleID>{p['main'].id}</articleID>",
              f"    <categoryID>{LAYOUTS_SIMPLE}</categoryID>", f"    <topicID>{LAYOUTS_SIMPLE}</topicID>"]
        if p["child"]:
            X.append(f"    <childArticleID>{p['child'].id}</childArticleID>")
        X += ["    <backgroundColor>#ffffff</backgroundColor>", "    <rotated>false</rotated>"]
        X += ["    " + c for c in conf]
        if p["selections"]:
            X += ["    <configuratorSelections>"]
            X += [f'      <configuratorSelection articleNumber="{n}"/>' for n in p["selections"]]
            X += ["    </configuratorSelections>"]
        X += [f"    <numPages>{d['pageCount']}</numPages>", "  </project>"]
        width = len(str(d["pageCount"]))
        is_inner = d["type"] == "InnerBook"
        number = 0
        for i in range(d["pageCount"] // d["subPages"]):
            first = i == 0 and not is_inner
            w, h = (d["w1"], d["h1"]) if first else (d["w2"] or d["w1"], d["h2"] or d["h1"])
            cover = d["type"] == "Cover" or (number == 0 and not is_inner)
            files[f"{p['uid']}/{str(number).rjust(width, '0')}.svg"] = svg_page(w, h, cover, now)
            number += 1 if (number < 1 and not is_inner) else d["subPages"]
    X.append("</multiProject>")
    return {"project.xml": "\n".join(X), **files}


def write(files, out):
    out = Path(out)
    if out.suffix.lower() in (".sswprm", ".sswpr"):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            for path in ["project.xml"] + sorted(k for k in files if k != "project.xml"):
                z.writestr(path, files[path].encode("utf-8"))
        out.write_bytes(sswprm_zip.convert(bytearray(buf.getvalue()), to_saal=True))
    else:
        for path, text in files.items():
            (out / path).parent.mkdir(parents=True, exist_ok=True)
            (out / path).write_text(text, encoding="utf-8")
    print(f"wrote {out}")


def category_names():
    key_of = {a["Id"].lower(): a.get("ArticleCategoryDataKey", a.get("Key"))
              for a in cat.fetch("GetArticleCategoryDataAttributes")["ArticleCategoryDataAttributes"]}
    names = {}

    def walk(c):
        for e in c.get("ArticleCategoryData") or []:
            if key_of.get(e["ArticleCategoryDataAttributeId"].lower()) == 1006:
                names[c["Id"]] = L(e["ArticleCategoryDataValue"])
        for x in c.get("ChildCategories") or []:
            walk(x)
    for c in cat.categories():
        walk(c)
    return names


def main():
    a = sys.argv[1:]
    if a[:1] == ["categories"]:
        names = category_names()

        def walk(c, d=0):
            print("  " * d + f"{names.get(c['Id'], c.get('Name'))}  [{c['Id']}]")
            for x in sorted(c.get("ChildCategories") or [], key=lambda x: x.get("SortIndex") or 1e9):
                walk(x, d + 1)
        for c in sorted(cat.categories(), key=lambda x: x.get("SortIndex") or 1e9):
            walk(c)
    elif a[:1] == ["products"] and len(a) == 2:
        arts = cat.fetch("GetArticleData")["Articles"]
        hits = [(next(c.get("SortIndex", 0) for c in x["ArticleCategories"] if c["Id"] == a[1]), x["Id"])
                for x in arts if x.get("ArticleTypeId") == T_CONF
                and any(c["Id"] == a[1] for c in x.get("ArticleCategories") or [])]
        for _, cid in sorted(hits):
            root = cat.article(cid)
            ra = cat.attrs(root)
            print(f"{L(ra.get('NAME'))}  [{cid}]")
    elif a[:1] == ["options"] and len(a) == 2:
        root = Node(cat.article(a[1]), None)
        for (g, lab), items in option_groups(root).items():
            d = default_item(items)
            print(f"{L(lab)}  (part {g}, default: {label_of(d)})")
            print("   " + " | ".join(label_of(i) + (" (bez potisku)" if all(restricted(n) for n in items[i]
                                                                           if not n.is_addon) and any(not n.is_addon for n in items[i]) else "")
                                  for i in items))
    elif a[:1] == ["create"] and len(a) >= 3:
        conf_id, out, rest = a[1], a[2], a[3:]
        name, choices = "Můj fotoprodukt", {}
        i = 0
        while i < len(rest):
            if rest[i] == "--pages":
                choices[PAGE_LABEL] = f"{rest[i + 1]} stránek"
                i += 2
            elif rest[i] == "--name":
                name = rest[i + 1]
                i += 2
            else:
                k, v = rest[i].split("=", 1)
                choices[k] = v
                i += 1
        root = Node(cat.article(conf_id), None)
        subs = resolve(root, option_groups(root), choices)
        for s in subs:
            print(f"part: {s['main'].type:9} article {s['main'].id}"
                  + (f" child {s['child'].id} ({s['child'].page_count} pages)" if s["child"] else "")
                  + (f" selections {s['selections']}" if s["selections"] else "")
                  + ("  ** material, no design possible **" if restricted(s["main"]) else ""))
        write(build(root, subs, name), out)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
