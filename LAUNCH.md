# Launch checklist

Target: public repo `phone-repair-watch` on the project's GitHub account, site on GitHub Pages
(`https://<account>.github.io/phone-repair-watch/`).

## Before the first push

- [x] Second link-check pass done (>= 20 h after the first) so "Broken link" has confirmed numbers.
- [x] `python3 -m prw.history && python3 -m prw.build && python3 -m unittest` green.
- [x] `data/snapshot.json` has no contact fields (`tests/test_normalize.py` checks it).

## Publish

1. Create the public repo, push `main`.
2. Settings → Pages → Source: **GitHub Actions**.
3. First deploy: the push to `main` runs `pages.yml` (build from committed data). The weekly workflow runs on its Monday/Tuesday schedule.
4. `curl -sI https://<account>.github.io/phone-repair-watch/` returns 200; `about.html` and one brand page open.
5. Open the issues in `ISSUES.md` with the label `good first issue`.
6. Optional: repository secret `EPREL_API_KEY` if an official EPREL Public API key is ever obtained.
   Getting one needs a declaration sealed or digitally signed by an identified person or company,
   so it is not part of the launch. The header name `x-api-key` is an assumption until the key and
   its docs are available.

## Repo settings

- Description: "Which phone brands give working repair links in the EU product database (EPREL). Weekly, by brand."
- Topics: `right-to-repair`, `ecodesign`, `eprel`, `open-data`, `smartphones`, `eu`.
- Website: the Pages URL.

## Facts for posts (first snapshot, 2026-11-27)

- 1,128 smartphones and 1,426 tablets registered in EPREL under Regulation (EU) 2023/1669.
- 45.4 % of phones give a URL in all three repair fields; 54.4 % in none.
- Of 78 brands with 3+ phone models, 33 are at 100 % and 29 at 0 % (Doogee with 98 models, Cubot 27, Umidigi 14).
- Spare-part prices field: 508 URLs, 513 placeholders (`/`, `-`, `N/A`), 95 "See Manual".
- 287 distinct URLs checked twice, 20+ h apart (2026-11-27 and 2026-11-28): 229 open, 23 block robots (403/429),
  27 return 404 both times and 8 do not resolve or connect both times (35 confirmed broken).
- 3.3 % of phones and 2.7 % of tablets have at least one confirmed broken repair link.
- Motorola declared `www.motorola.replacebase.eu`, which does not resolve, in 17 of 50 models (without `www` it works).
- Fairphone has the highest average repairability index (4.2).

Wording rule: say "declared in EPREL", with date and source. Never "breaks the law".
