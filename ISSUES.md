# Good first issues (to open at launch)

## 1. Add tumble dryers

EPREL has the same kind of repair-information link for tumble dryers. iFixit reported that many of them do not lead anywhere useful.

- Find the EPREL product group name for tumble dryers and the field(s) with the repair link.
- Add a group config next to `smartphonestablets20231669` in `prw/fetch.py` and `prw/normalize.py`.
- Add a `dryers.html` ranking page in `prw/build.py`.
- Tests: one fixture record, check that contact fields are dropped.

## 2. Translate the site (start with German, French or Spanish)

All strings are in `prw/build.py`. Move them into a small dict per language and build `site/<lang>/`.
Keep "declared in EPREL" wording as it is: it matters.

## 3. Add a CSV download

`site/data/brands.json` exists. Write `site/data/brands.csv` with the same columns, and link it from the ranking page.

## 4. Review the brand alias table

`prw/brands.py` merges names like "DOOGEE" and "Shenzhen DOOGEE Hengtong Technology". Look through the brand list for other pairs that are the same maker and add them with a source (the maker's site or the EPREL supplier name).

## 5. Show which link field fails

Brand pages say a model has a broken link. Add a small marker per field (prices, instructions, availability) so it is clear which one fails.
