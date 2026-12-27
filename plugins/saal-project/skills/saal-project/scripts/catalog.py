#!/usr/bin/env python3
"""Fetch and read Saal's public product catalog, the way Saal Designer does.

No login: the app downloads these static files itself at start-up.
  base   https://photoservice.cloud/ArticleResources/DataStore/
  shop   data/<shop>/<Name>.json.zip       shop = 32-hex key from the app's
                                           `config` file (CZ shop default below)
  shared articles/GetArticleDataById-<id>.json.zip   fallback when the shop
                                           path answers 403/404
<shop> == md5(GetClientResellerData.Identifier), so the config key is enough.

  catalog.py fetch [--refresh]           download the core files
  catalog.py article <id> [--refresh]    print one article's decoded attributes
  catalog.py categories                  print the category tree

Library use: `import catalog; catalog.article(id)` etc.
Cache: ~/.cache/saal-project/<shop>/ (delete or --refresh to update).
"""
import io
import json
import os
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

BASE = "https://photoservice.cloud/ArticleResources/DataStore/"
SHOP = os.environ.get("SAAL_SHOP", "b5868628be6878996d5401ae35dd80fe")  # Saal CZ, cs_CZ
LOCALES = ["en_GB", "de_DE", "it_IT", "sv_SE", "es_ES", "nl_NL", "fr_FR", "tr_TR", "zh_CN", "ru_RU",
           "pl_PL", "pt_PT", "da_DK", "fi_FI", "el_GR", "cs_CZ", "bg_BG", "et_EE", "hu_HU", "lt_LT", "lv_LV"]
LOCALE = os.environ.get("SAAL_LOCALE", "cs_CZ")
CORE = ["GetClientResellerData", "GetArticleCategories", "GetArticleCategoryDataAttributes",
        "GetArticleData", "GetArticleDataAttributes", "GetDataLocalization"]
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "saal-project" / SHOP
UA = "Mozilla/5.0 (compatible; saal-project-skill)"
NAMES = {int(k): v for k, v in json.loads((Path(__file__).with_name("attr_names.json")).read_text()).items()}


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def _unzip_json(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return json.loads(z.read(z.namelist()[0]).decode("utf-8-sig"))


def fetch(name, refresh=False, shared_fallback=False):
    """Return parsed JSON for data/<shop>/<name>.json.zip, cached."""
    path = CACHE / f"{name}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    urls = [f"{BASE}data/{SHOP}/{name}.json.zip"]
    if shared_fallback:
        urls.append(f"{BASE}articles/{name}.json.zip")
    err = None
    for url in urls:
        try:
            data = _unzip_json(_get(url))
            break
        except urllib.error.HTTPError as e:
            err = e
    else:
        raise RuntimeError(f"{name}: {err}")
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def article(article_id, refresh=False):
    return fetch(f"GetArticleDataById-{article_id}", refresh, shared_fallback=True)["ArticleData"]


def attrs(entry):
    """Decode an article's attribute list to {NAME: value} (unknown ids as A<int>)."""
    out = {}
    for e in entry.get("ArticleData") or []:
        k = e.get("A", e.get("ArticleDataAttributeIdInt"))
        out[NAMES.get(k, f"A{k}")] = e.get("V", e.get("ArticleDataValue"))
    return out


def loc(value, locale=LOCALE):
    """Pick one language from a '|'-separated localized string (falls back to English)."""
    if value is None or "|" not in str(value):
        return value
    parts = str(value).split("|")
    i = LOCALES.index(locale)
    return (parts[i] if i < len(parts) and parts[i] else parts[0]) or value


def localization(locale=LOCALE):
    for block in fetch("GetDataLocalization"):
        if block.get("Locale") == locale:
            return block["Data"]
    return {}


def categories():
    return fetch("GetArticleCategories")["ArticleCategoriesData"]


def main():
    a = sys.argv[1:]
    refresh = "--refresh" in a
    a = [x for x in a if x != "--refresh"]
    if a[:1] == ["fetch"]:
        for n in CORE:
            fetch(n, refresh)
        print(f"cached {len(CORE)} files in {CACHE}")
    elif a[:1] == ["article"] and len(a) == 2:
        art = article(a[1], refresh)
        print(json.dumps({k: v for k, v in art.items() if k != "ArticleData" and not isinstance(v, list)},
                         ensure_ascii=False))
        for k, v in art.items():
            if isinstance(v, list) and k != "ArticleData":
                print(f"{k}: {len(v)}")
        for k, v in attrs(art).items():
            print(f"{k} = {str(loc(v))[:100]}")
    elif a[:1] == ["categories"]:
        def walk(c, d=0):
            print("  " * d + f"{c.get('Name')}  [{c['Id']}]")
            for x in c.get("ChildCategories") or []:
                walk(x, d + 1)
        for c in categories():
            walk(c)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
