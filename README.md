# phone-repair-watch

Ranking by brand of what phone makers declare in EPREL, the EU product database, under the ecodesign rules for smartphones and tablets (Regulation (EU) 2023/1669).

Since June 2025, every phone sold in the EU needs a product sheet with a repairability index and three web links: indicative spare-part prices, repair instructions and spare-part availability. This project downloads all published sheets, looks at what each brand actually put in those fields and publishes the totals.

It only describes what manufacturers declared. It does not claim that any company breaks the law.

## Status

Work in progress. Piece 1: download, normalise and classify links.

First snapshot (2026-11-27): 2,554 sheets, 1,128 of them smartphones. For the spare-part prices field, 508 phones give a URL, 513 give a placeholder such as `/` or `-`, 95 say "See Manual" and 5 point to a marketplace.

## Usage

```
python3 -m prw.fetch            # writes data/snapshot.json
python3 -m unittest             # tests, standard library only
```

No dependencies beyond Python 3.10+.

## Data and privacy

- Source: [EPREL](https://eprel.ec.europa.eu/). Regulation (EU) 2017/1369 requires the public part of the database to be machine readable and free for third-party use. Commission data is reusable with attribution (Decision 2011/833/EU).
- EPREL records include contact details of the person who registered the product. **This project drops them**: the snapshot keeps only the fields listed in `prw/normalize.py` (`KEEP`), and a test checks it.

## Licence

Code: MIT. Data derived from EPREL, © European Union.
