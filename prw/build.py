"""Genera la web estática en site/ a partir de data/snapshot.json.

    python3 -m prw.build [snapshot] [salida]

Sin dependencias. El contenido va en HTML (se lee sin JavaScript); sort.js solo
añade la ordenación de tablas.
"""
import csv
import json
import os
import shutil
import sys
from html import escape

from .aggregate import LINK_KEYS, MIN_MODELS_RANKED, aggregate, link_state, totals
from .chart import line_chart
from .history import delta, load_history, series
from .normalize import refresh

EPREL_SHEET = "https://eprel.ec.europa.eu/screen/product/smartphonestablets20231669/{}"
KIND_LABEL = {
    "url": "URL", "marketplace": "Marketplace", "manual": "“See manual”",
    "placeholder": "Placeholder (/, -, N/A)", "empty": "Empty", "other": "Other text",
}
STATE_LABEL = {
    "ok": "opens", "not_found": "Broken link (404)", "blocked": "not verifiable",
    "http_error": "Broken link (HTTP error)", "unreachable": "Broken link (no response)",
    "unchecked": "not checked yet",
    "unconfirmed": "failed once, recheck pending",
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
<script data-goatcounter="https://jesusbs14.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</body></html>
"""


def _fmt_delta(d):
    if d is None:
        return "–"
    return f"+{d}" if d > 0 else str(d)


def brand_table(brands, root="", checked=False, deltas=None):
    head = ("<tr><th>Brand</th><th data-type=num>Models</th><th data-type=num>Avg. index</th>"
            + "".join(f"<th data-type=num>{e(LINK_LABEL[k])}: URL</th>" for k in LINK_KEYS)
            + "<th data-type=num>All three</th><th data-type=num>None</th>"
            + ("<th data-type=num>All three open</th><th data-type=num>Broken link</th>" if checked else "")
            + ("<th data-type=num title=\"Change in “All three” since the previous week, in points\">Week Δ</th>" if deltas is not None else "")
            + "</tr>")
    rows = []
    for b in brands:
        cells = [f'<td><a href="{root}brand/{e(b["brand_key"])}.html">{e(b["brand"])}</a></td>',
                 f'<td>{b["models"]}</td>', f'<td>{_fmt(b["avg_index"])}</td>']
        cells += [f'<td>{b["link_url_pct"][k]}%</td>' for k in LINK_KEYS]
        cells += [f'<td>{b["all_three_pct"]}%</td>', f'<td>{b["none_pct"]}%</td>']
        if checked:
            cells += [f'<td>{b["all_three_ok_pct"]}%</td>', f'<td>{b["broken_pct"]}%</td>']
        if deltas is not None:
            cells.append(f'<td>{_fmt_delta(deltas.get(b["brand_key"]))}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f'<table class="sortable"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table>'


def ranking_page(records, device_type, label, fetched_at, checks=None, checked_at=None, history=None):
    brands = aggregate(records, device_type, checks)
    history = history or []
    weeks = {h["week"] for h in history}
    deltas = None
    if len(weeks) >= 2:
        deltas = {b["brand_key"]: delta(history, device_type, "all_three_pct", b["brand_key"]) for b in brands}
    trend = ""
    if history:
        lines = [("URL in all three fields", series(history, device_type, "all_three_pct")),
                 ("All three URLs open", series(history, device_type, "all_three_ok_pct"))]
        trend = line_chart(lines, f"{label}: weekly share of models")
    t = totals(records, device_type, checks)
    ck = bool(checks)
    check_line = (f'<p class="stats"><b>{t["all_three_ok_pct"]}%</b> have all three URLs opening · '
                  f'<b>{t["broken_pct"]}%</b> have at least one broken link (404, other error or no response) · '
                  f'links checked {e((checked_at or "")[:10])}</p>') if ck else ""
    ranked = [b for b in brands if b["ranked"]]
    small = [b for b in brands if not b["ranked"]]
    body = f"""<h1>{e(label)}: what brands declare in EPREL</h1>
<p class="lead">Since June 2025 every {e(label.lower()[:-1])} sold in the EU needs an EPREL sheet with a repairability index and three web links:
spare-part prices, repair instructions and spare-part availability. This table shows, by brand, how many sheets give an actual URL in each field.</p>
<p class="stats"><b>{t["models"]}</b> models from <b>{t["brands"]}</b> brands ·
<b>{t["all_three_pct"]}%</b> give a URL in all three fields · <b>{t["none_pct"]}%</b> give none · snapshot {e(fetched_at[:10])}</p>
{check_line}
<p><a href="data/brands.csv" download>Download smartphone and tablet rankings (CSV)</a></p>
{trend}
<h2>Brands with {MIN_MODELS_RANKED} or more models</h2>
{brand_table(ranked, checked=ck, deltas=deltas)}
<h2>Brands with fewer than {MIN_MODELS_RANKED} models</h2>
{brand_table(small, checked=ck, deltas=deltas)}
<p class="note">“URL” means the field contains something that looks like a web address. “Open” means it answered with HTTP 2xx when checked.
Servers that refuse automated requests (401, 403, 429, login redirects) count as “not verifiable”, not as broken. See <a href="about.html">Method</a>.</p>"""
    return page(label, body), brands


def brand_trends(key, recs, history):
    if not history:
        return ""
    out = []
    for dtype, _, label in PAGES:
        if not any(r.get("device_type") == dtype for r in recs):
            continue
        lines = [("URL in all three fields", series(history, dtype, "all_three_pct", key)),
                 ("All three URLs open", series(history, dtype, "all_three_ok_pct", key))]
        out.append(line_chart(lines, f"{label}: weekly share of this brand's models"))
    return "".join(out)


def brand_page(key, recs, checks=None, history=None):
    name = aggregate(recs)[0]["brand"]
    rows = []
    for r in sorted(recs, key=lambda r: (r["device_type"] or "", r["model"] or "")):
        cells = [f'<td><a href="{EPREL_SHEET.format(e(r["eprel_id"]))}" rel="nofollow noopener">{e(r["model"])}</a></td>',
                 f'<td>{e((r["device_type"] or "").title())}</td>',
                 f'<td>{_fmt(r["repairability_index"])}</td>', f'<td>{e(r["repairability_class"] or "–")}</td>']
        for k in LINK_KEYS:
            ln = r["links"][k]
            if ln["url"]:
                st = link_state(r, k, checks) if checks else None
                tag = f' <span class="st st-{e(st)}">{e(STATE_LABEL[st])}</span>' if st else ""
                cells.append(f'<td><a href="{e(ln["url"])}" rel="nofollow noopener">{e(KIND_LABEL[ln["kind"]])}</a>{tag}</td>')
            else:
                cells.append(f'<td class="miss">{e(KIND_LABEL[ln["kind"]])}</td>')
        cells.append(f'<td>{"yes" if r.get("battery_user_replaceable") else "no"}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    head = ("<tr><th>Model</th><th>Type</th><th data-type=num>Index</th><th>Class</th>"
            + "".join(f"<th>{e(LINK_LABEL[k])}</th>" for k in LINK_KEYS)
            + "<th>User-replaceable battery</th></tr>")
    body = (f"<h1>{e(name)}</h1><p>{len(recs)} models in EPREL. Model names link to the official EPREL sheet.</p>"
            + brand_trends(key, recs, history) +
            f'<table class="sortable"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table>')
    return page(name, body, root="../")


ABOUT = """<h1>Method</h1>
<p>Every week the script downloads all public EPREL sheets in the product group <code>smartphonestablets20231669</code>
(Regulation (EU) 2023/1669), keeps the latest version of each model and reads three fields:
<code>webLinkPretaxPrices</code>, <code>webLinkRepairInstructions</code> and <code>webLinkInfoSparePartsAvailability</code>.</p>
<p>Each value is classified as: URL, marketplace (a link to Amazon, AliExpress, Temu…), “see manual”, placeholder
(<code>/</code>, <code>-</code>, <code>N/A</code>), empty, or other text. “All three” counts models with a URL or marketplace link in the three fields.</p>
<p>Each distinct URL is then requested once a week (HEAD, then GET if needed, following redirects, two seconds apart per site).
It counts as “opens” with HTTP 2xx, “404” with 404 or 410, “not verifiable” with 401, 403, 429 or a redirect loop (many shops block robots),
“HTTP error” with any other error code and “no response” on DNS, TLS or timeout errors. A failure only counts once it repeats on two checks at least 20 hours apart; until then it shows as “failed once”.
“Broken link” counts models with at least one confirmed 404, HTTP error or no response.
A URL that opens may still not show the information the rule asks for; this check does not read the page.</p>
<p>Brand names are typed by hand in EPREL, so the same maker can appear as “DOOGEE” and “Shenzhen DOOGEE Hengtong Technology Co., Ltd”.
Names are merged ignoring case, punctuation and legal suffixes, plus a short reviewed alias list in <code>prw/brands.py</code>.</p>
<p>Each weekly update also saves a small summary per brand in <code>data/history/</code> (one file per ISO week; a second run in the same week replaces it).
The charts and the “Week Δ” column (change in “All three”, in percentage points) come from those files. If a brand name is merged differently later, its older weeks keep the old name.</p>
<p>The ranking orders brands by “All three”, then by average repairability index. Brands with fewer than three models are listed separately.</p>
<p>EPREL sheets include the contact details of the person who registered them. This project drops them before saving anything.</p>
<p>This site describes what manufacturers declared. It does not check compliance and does not say that any company breaks the law.
Source code and data: see the repository.</p>
<h2 id="source">Source and reuse</h2>
<p>Data: <a href="https://eprel.ec.europa.eu/">EPREL</a>, the European Product Registry for Energy Labelling, © European Union.
EU-owned content is reused under <a href="https://commission.europa.eu/legal-notice_en">the Commission's reuse policy</a> (CC BY 4.0).
Changes made here: only the fields listed above are kept, contact details are removed, brand names are merged and the figures are aggregated by brand.</p>
<p>As EPREL's own public data disclaimer says, the information for each model “has been provided directly by the suppliers, who are solely responsible for its accuracy”,
and national market surveillance authorities enforce compliance. If you think a sheet is wrong, EPREL asks you to report it to
<a href="https://ec.europa.eu/docsroom/documents/48955">the competent national authority</a> (sector 23, “Eco-design and energy labelling”), with the facts and the link to the model.</p>
<p>The listing is read from the same public endpoint the EPREL website uses, about 30 requests a week with a pause between them. EPREL also offers a Public API with a key; the script will switch to it if an <code>EPREL_API_KEY</code> is set.</p>"""


def load_checks(path):
    if not path or not os.path.exists(path):
        return None, None
    from .checklinks import load_cache
    c = load_cache(path)
    return c.get("checked") or None, c.get("updated_at")


def write_brands_csv(path, device_types):
    rows = [dict(device_type=dtype, **brand) for dtype, group in device_types.items()
            for brand in group["brands"]]
    fields = list(rows[0]) if rows else ["device_type", "brand_key", "brand", "models", "avg_index",
                                         "link_url_pct", "link_kinds", "all_three_pct", "none_pct",
                                         "battery_user_pct", "ranked"]
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, dict) else v
                             for k, v in row.items()})


def build(snapshot_path, out_dir, checks_path=None, history_dir=None):
    with open(snapshot_path, encoding="utf-8") as f:
        snap = json.load(f)
    records = refresh(snap["records"])
    checks, checked_at = load_checks(checks_path)
    history = load_history(history_dir)
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(os.path.join(out_dir, "brand"))
    os.makedirs(os.path.join(out_dir, "data"))
    data = {"fetched_at": snap["fetched_at"], "links_checked_at": checked_at,
            "source": snap["source"], "device_types": {}}
    for dtype, fname, label in PAGES:
        html, brands = ranking_page(records, dtype, label, snap["fetched_at"], checks, checked_at, history)
        with open(os.path.join(out_dir, fname), "w", encoding="utf-8") as f:
            f.write(html)
        data["device_types"][dtype] = {"totals": totals(records, dtype, checks), "brands": brands}
    by_brand = {}
    for r in records:
        by_brand.setdefault(r["brand_key"], []).append(r)
    for key, recs in by_brand.items():
        with open(os.path.join(out_dir, "brand", f"{key}.html"), "w", encoding="utf-8") as f:
            f.write(brand_page(key, recs, checks, history))
    with open(os.path.join(out_dir, "about.html"), "w", encoding="utf-8") as f:
        f.write(page("Method", ABOUT))
    with open(os.path.join(out_dir, "data", "brands.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    write_brands_csv(os.path.join(out_dir, "data", "brands.csv"), data["device_types"])
    if history:
        with open(os.path.join(out_dir, "data", "history.json"), "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, separators=(",", ":"))
    for name in ("style.css", "sort.js"):
        shutil.copy(os.path.join(STATIC, name), out_dir)
    return len(by_brand)


if __name__ == "__main__":
    snap = sys.argv[1] if len(sys.argv) > 1 else "data/snapshot.json"
    out = sys.argv[2] if len(sys.argv) > 2 else "site"
    chk = sys.argv[3] if len(sys.argv) > 3 else "data/linkcheck.json"
    hist = sys.argv[4] if len(sys.argv) > 4 else "data/history"
    n = build(snap, out, chk, hist)
    print(f"site/ built: {n} brand pages")
