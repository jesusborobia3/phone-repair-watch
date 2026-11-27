"""Genera la web estática en site/ a partir de data/snapshot.json.

    python3 -m prw.build [snapshot] [salida]

Sin dependencias. El contenido va en HTML (se lee sin JavaScript); sort.js solo
añade la ordenación de tablas.
"""
import json
import os
import shutil
import sys
from html import escape

from .aggregate import LINK_KEYS, MIN_MODELS_RANKED, aggregate, totals

EPREL_SHEET = "https://eprel.ec.europa.eu/screen/product/smartphonestablets20231669/{}"
KIND_LABEL = {
    "url": "URL", "marketplace": "Marketplace", "manual": "“See manual”",
    "placeholder": "Placeholder (/, -, N/A)", "empty": "Empty", "other": "Other text",
}
LINK_LABEL = {"prices": "Spare-part prices", "repair": "Repair instructions", "parts": "Parts availability"}
PAGES = (("SMARTPHONE", "index.html", "Smartphones"), ("TABLET", "tablets.html", "Tablets"))
HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")


def e(x):
    return escape("" if x is None else str(x), quote=True)


def _fmt(x, suffix=""):
    return "–" if x is None else f"{x}{suffix}"


def page(title, body, root=""):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} · PhoneRepairWatch</title>
<meta name="description" content="What phone and tablet makers declare in EPREL under the EU ecodesign rules: repairability index and the three mandatory repair links, by brand.">
<link rel="stylesheet" href="{root}style.css">
</head><body>
<header><a class="home" href="{root}index.html">PhoneRepairWatch</a>
<nav><a href="{root}index.html">Smartphones</a> <a href="{root}tablets.html">Tablets</a> <a href="{root}about.html">Method</a></nav></header>
<main>
{body}
</main>
<footer>Data: <a href="https://eprel.ec.europa.eu/">EPREL</a>, © European Union. This site only reports what manufacturers declared; it does not say that anyone breaks the law. Code: MIT.</footer>
<script src="{root}sort.js"></script>
</body></html>
"""


def brand_table(brands, root=""):
    head = ("<tr><th>Brand</th><th data-type=num>Models</th><th data-type=num>Avg. index</th>"
            + "".join(f"<th data-type=num>{e(LINK_LABEL[k])}: URL</th>" for k in LINK_KEYS)
            + "<th data-type=num>All three</th><th data-type=num>None</th></tr>")
    rows = []
    for b in brands:
        cells = [f'<td><a href="{root}brand/{e(b["brand_key"])}.html">{e(b["brand"])}</a></td>',
                 f'<td>{b["models"]}</td>', f'<td>{_fmt(b["avg_index"])}</td>']
        cells += [f'<td>{b["link_url_pct"][k]}%</td>' for k in LINK_KEYS]
        cells += [f'<td>{b["all_three_pct"]}%</td>', f'<td>{b["none_pct"]}%</td>']
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f'<table class="sortable"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table>'


def ranking_page(records, device_type, label, fetched_at):
    brands = aggregate(records, device_type)
    t = totals(records, device_type)
    ranked = [b for b in brands if b["ranked"]]
    small = [b for b in brands if not b["ranked"]]
    body = f"""<h1>{e(label)}: what brands declare in EPREL</h1>
<p class="lead">Since June 2025 every {e(label.lower()[:-1])} sold in the EU needs an EPREL sheet with a repairability index and three web links:
spare-part prices, repair instructions and spare-part availability. This table shows, by brand, how many sheets give an actual URL in each field.</p>
<p class="stats"><b>{t["models"]}</b> models from <b>{t["brands"]}</b> brands ·
<b>{t["all_three_pct"]}%</b> give a URL in all three fields · <b>{t["none_pct"]}%</b> give none · snapshot {e(fetched_at[:10])}</p>
<h2>Brands with {MIN_MODELS_RANKED} or more models</h2>
{brand_table(ranked)}
<h2>Brands with fewer than {MIN_MODELS_RANKED} models</h2>
{brand_table(small)}
<p class="note">A URL here means the field contains something that looks like a web address. Whether it opens is a separate check.</p>"""
    return page(label, body), brands


def brand_page(key, recs):
    name = aggregate(recs)[0]["brand"]
    rows = []
    for r in sorted(recs, key=lambda r: (r["device_type"] or "", r["model"] or "")):
        cells = [f'<td><a href="{EPREL_SHEET.format(e(r["eprel_id"]))}" rel="nofollow noopener">{e(r["model"])}</a></td>',
                 f'<td>{e((r["device_type"] or "").title())}</td>',
                 f'<td>{_fmt(r["repairability_index"])}</td>', f'<td>{e(r["repairability_class"] or "–")}</td>']
        for k in LINK_KEYS:
            ln = r["links"][k]
            if ln["url"]:
                cells.append(f'<td><a href="{e(ln["url"])}" rel="nofollow noopener">{e(KIND_LABEL[ln["kind"]])}</a></td>')
            else:
                cells.append(f'<td class="miss">{e(KIND_LABEL[ln["kind"]])}</td>')
        cells.append(f'<td>{"yes" if r.get("battery_user_replaceable") else "no"}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    head = ("<tr><th>Model</th><th>Type</th><th data-type=num>Index</th><th>Class</th>"
            + "".join(f"<th>{e(LINK_LABEL[k])}</th>" for k in LINK_KEYS)
            + "<th>User-replaceable battery</th></tr>")
    body = (f"<h1>{e(name)}</h1><p>{len(recs)} models in EPREL. Model names link to the official EPREL sheet.</p>"
            f'<table class="sortable"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table>')
    return page(name, body, root="../")


ABOUT = """<h1>Method</h1>
<p>Every week the script downloads all public EPREL sheets in the product group <code>smartphonestablets20231669</code>
(Regulation (EU) 2023/1669), keeps the latest version of each model and reads three fields:
<code>webLinkPretaxPrices</code>, <code>webLinkRepairInstructions</code> and <code>webLinkInfoSparePartsAvailability</code>.</p>
<p>Each value is classified as: URL, marketplace (a link to Amazon, AliExpress, Temu…), “see manual”, placeholder
(<code>/</code>, <code>-</code>, <code>N/A</code>), empty, or other text. “All three” counts models with a URL or marketplace link in the three fields.</p>
<p>The ranking orders brands by “All three”, then by average repairability index. Brands with fewer than three models are listed separately.</p>
<p>EPREL sheets include the contact details of the person who registered them. This project drops them before saving anything.</p>
<p>This site describes what manufacturers declared. It does not check compliance and does not say that any company breaks the law.
Source code and data: see the repository.</p>"""


def build(snapshot_path, out_dir):
    with open(snapshot_path, encoding="utf-8") as f:
        snap = json.load(f)
    records = snap["records"]
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(os.path.join(out_dir, "brand"))
    os.makedirs(os.path.join(out_dir, "data"))
    data = {"fetched_at": snap["fetched_at"], "source": snap["source"], "device_types": {}}
    for dtype, fname, label in PAGES:
        html, brands = ranking_page(records, dtype, label, snap["fetched_at"])
        with open(os.path.join(out_dir, fname), "w", encoding="utf-8") as f:
            f.write(html)
        data["device_types"][dtype] = {"totals": totals(records, dtype), "brands": brands}
    by_brand = {}
    for r in records:
        by_brand.setdefault(r["brand_key"], []).append(r)
    for key, recs in by_brand.items():
        with open(os.path.join(out_dir, "brand", f"{key}.html"), "w", encoding="utf-8") as f:
            f.write(brand_page(key, recs))
    with open(os.path.join(out_dir, "about.html"), "w", encoding="utf-8") as f:
        f.write(page("Method", ABOUT))
    with open(os.path.join(out_dir, "data", "brands.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    for name in ("style.css", "sort.js"):
        shutil.copy(os.path.join(STATIC, name), out_dir)
    return len(by_brand)


if __name__ == "__main__":
    snap = sys.argv[1] if len(sys.argv) > 1 else "data/snapshot.json"
    out = sys.argv[2] if len(sys.argv) > 2 else "site"
    n = build(snap, out)
    print(f"site/ built: {n} brand pages")
