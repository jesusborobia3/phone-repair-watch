# phone-repair-watch

Ranking by brand of what phone makers declare in EPREL, the EU product database, under the ecodesign rules for smartphones and tablets (Regulation (EU) 2023/1669).

Since June 2025, every phone sold in the EU needs a product sheet with a repairability index and three web links: indicative spare-part prices, repair instructions and spare-part availability. This project downloads all published sheets, looks at what each brand actually put in those fields and publishes the totals.

It only describes what manufacturers declared. It does not claim that any company breaks the law.

## Status

Ready to publish. A GitHub Actions workflow (`.github/workflows/weekly.yml`) runs every Monday and Tuesday: tests, download, link check, weekly history, build, commit of `data/` and deploy of `site/` to GitHub Pages. The Tuesday run re-checks links that failed on Monday, so failures are confirmed within the same week. See `LAUNCH.md`.

First snapshot (2026-11-27): 2,554 sheets, 1,128 of them smartphones. For the spare-part prices field, 508 phones give a URL, 513 give a placeholder such as `/` or `-`, 95 say "See Manual" and 5 point to a marketplace.

## Usage

```
python3 -m prw.fetch            # writes data/snapshot.json
python3 -m prw.checklinks       # checks every distinct URL, cache in data/linkcheck.json
python3 -m prw.history          # saves this week's summary in data/history/AAAA-Www.json
python3 -m prw.build            # writes the static site to site/
python3 -m unittest             # tests, standard library only
```

No dependencies beyond Python 3.10+.

## Contributing

See `ISSUES.md` for starter tasks: tumble dryers, translations, CSV export, brand aliases.

## Site

`site/index.html` (smartphones) and `site/tablets.html` rank brands by the share of models with a URL in all three fields, then by average repairability index. Brands with fewer than 3 models are listed apart. Each brand has a page with its models, linked to the official EPREL sheet. `site/data/brands.json` has the same numbers. Plain HTML, readable without JavaScript; `sort.js` only adds column sorting.

Both rankings link to `site/data/brands.csv`. Each row covers one brand and device type. The `link_url_pct` and `link_kinds` cells contain JSON, and a blank `avg_index` means no model had a numeric index.

## Link check

`prw/checklinks.py` requests each distinct URL once (HEAD, then GET), two seconds apart per site, and caches the result for a week. States: `ok` (2xx), `not_found` (404/410), `blocked` (401/403/429 or a redirect loop: the site refuses robots, so it is not verifiable), `http_error` and `unreachable` (DNS, TLS, timeout). A failure is only counted as broken after two checks at least 20 hours apart.

First run (2026-11-27): 287 distinct URLs; 228 open, 27 return 404, 21 are not verifiable, 10 do not respond and 1 is a redirect loop.

## History

`prw/history.py` keeps one small JSON file per ISO week in `data/history/` (about 50 kB: totals and a few numbers per brand, no model records). Running it twice in a week replaces that week. The site draws an inline SVG chart per page (no JavaScript) and, from the second week on, adds a "Week Δ" column with the change in "All three" in percentage points. `site/data/history.json` has all weeks.

## Brand names

EPREL brand names are free text, so one maker shows up as "DOOGEE" and "Shenzhen DOOGEE Hengtong Technology CO.,LTD". `prw/brands.py` merges names ignoring case, punctuation and legal suffixes, plus a short reviewed alias table. Sub-brands with their own name (POCO, REDMI) stay separate. 346 raw keys become 334.

## Data and privacy

- Source: [EPREL](https://eprel.ec.europa.eu/). Regulation (EU) 2017/1369 requires the public part of the database to be machine readable and free for third-party use. Commission data is reusable with attribution (Decision 2011/833/EU).
- EPREL's own disclaimer: the information for each model is provided by the suppliers, who are solely responsible for its accuracy. To report a wrong sheet, EPREL points to [the competent national authorities](https://ec.europa.eu/docsroom/documents/48955).
- The listing is read from the public endpoint the EPREL website uses (about 30 requests a week). If the `EPREL_API_KEY` environment variable or repository secret is set, `prw/fetch.py` sends it instead (header `x-api-key`, not yet tested with a real key).
- EPREL records include contact details of the person who registered the product. **This project drops them**: the snapshot keeps only the fields listed in `prw/normalize.py` (`KEEP`), and a test checks it.

## Related

- [repair-price-index](https://github.com/jesusborobia3/repair-price-index): what an official screen or battery repair costs, as a share of the launch price. This repo checks whether brands *declare* repair information in EPREL; that one measures what the repair *costs*.

## Licence

Code: MIT. Data derived from EPREL, © European Union.
