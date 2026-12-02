import json
import os
import tempfile
import unittest
import urllib.error

from prw import checklinks as cl
from prw.aggregate import aggregate, totals
from prw.brands import brand_key
from prw.build import build



def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()

class BrandKeyTest(unittest.TestCase):
    def test_case_punctuation_and_legal_suffix(self):
        self.assertEqual(brand_key("Shenzhen Haimeilan TechnologyCo,Ltd"),
                         brand_key("Shenzhen Haimeilan Technology Co., Ltd"))
        self.assertEqual(brand_key("YUNSHENG TECHNOLOGY (HK ) LIMITED"), brand_key("YUNSHENG TECHNOLOGY (HK) LIMITED"))
        self.assertEqual(brand_key("VALE GmbH"), brand_key("VALE"))
        self.assertEqual(brand_key("Batna Sp.z o.o"), "batna")
        self.assertEqual(brand_key("Shenzhen\xa0Mafengwo\xa0Co.,\xa0Ltd."), "shenzhenmafengwo")

    def test_alias_table(self):
        self.assertEqual(brand_key("Shenzhen DOOGEE Hengtong Technology CO.,LTD"), "doogee")
        self.assertEqual(brand_key("Nubia Technology Co., Ltd."), brand_key("nubia"))

    def test_does_not_eat_brand_names(self):
        for name, key in [("Rebecco", "rebecco"), ("Mediacom", "mediacom"), ("POCO", "poco"),
                          ("REDMI", "redmi"), ("Lipa", "lipa"), ("hoco.", "hoco")]:
            self.assertEqual(brand_key(name), key)


class StateTest(unittest.TestCase):
    def test_codes(self):
        self.assertEqual(cl.state_for_code(200), "ok")
        self.assertEqual(cl.state_for_code(404), "not_found")
        self.assertEqual(cl.state_for_code(410), "not_found")
        self.assertEqual(cl.state_for_code(403), "blocked")
        self.assertEqual(cl.state_for_code(302), "blocked")
        self.assertEqual(cl.state_for_code(500), "http_error")

    def test_head_then_get(self):
        calls = []

        def opener(url, method):
            calls.append(method)
            if method == "HEAD":
                raise urllib.error.HTTPError(url, 405, "no", {}, None)
            return 200, url

        self.assertEqual(cl.check_url("https://a.test/", opener)["state"], "ok")
        self.assertEqual(calls, ["HEAD", "GET"])

    def test_unreachable(self):
        def opener(url, method):
            raise urllib.error.URLError(OSError("Name or service not known"))
        r = cl.check_url("https://nope.test/", opener)
        self.assertEqual(r["state"], "unreachable")
        self.assertIn("OSError", r["error"])


class RunTest(unittest.TestCase):
    def test_cache_and_interleave(self):
        urls = ["https://a.test/1", "https://a.test/2", "https://b.test/1"]
        self.assertEqual(cl.interleave_hosts(urls), ["https://a.test/1", "https://b.test/1", "https://a.test/2"])
        seen = []
        checker = lambda u: (seen.append(u), {"state": "ok", "code": 200, "final_url": u, "error": None})[1]
        cache = {"checked": {"https://a.test/1": {"state": "ok", "checked_ts": 1000}}}
        n = cl.run(urls, cache, max_age_days=7, now=2000, checker=checker, sleep=lambda s: None)
        self.assertEqual(n, 2)
        self.assertNotIn("https://a.test/1", seen)
        n = cl.run(urls, cache, max_age_days=7, now=1000 + 7 * 86400 + 500, checker=checker, sleep=lambda s: None)
        self.assertEqual(n, 1)  # solo caduca la más antigua


class ConfirmTest(unittest.TestCase):
    def test_failure_needs_two_checks(self):
        url = "https://flaky.test/"
        bad = lambda u: {"state": "unreachable", "code": None, "final_url": None, "error": "x"}
        cache = {"checked": {}}
        cl.run([url], cache, now=1000, checker=bad, sleep=lambda s: None)
        self.assertEqual(cache["checked"][url]["fail_streak"], 1)
        r = rec("Acme", (url, url, url))
        self.assertEqual(aggregate([r], None, cache["checked"])[0]["broken_pct"], 0.0)
        # antes de RECHECK_HOURS no se repite
        self.assertEqual(cl.run([url], cache, now=1000 + 3600, checker=bad, sleep=lambda s: None), 0)
        cl.run([url], cache, now=1000 + 21 * 3600, checker=bad, sleep=lambda s: None)
        self.assertEqual(cache["checked"][url]["fail_streak"], 2)
        self.assertEqual(aggregate([r], None, cache["checked"])[0]["broken_pct"], 100.0)
        ok = lambda u: {"state": "ok", "code": 200, "final_url": u, "error": None}
        cl.run([url], cache, now=1000 + 30 * 86400, checker=ok, sleep=lambda s: None)
        self.assertEqual(cache["checked"][url]["fail_streak"], 0)

    def test_legacy_entry_without_streak(self):
        # cachés de la primera versión: fallo guardado sin fail_streak
        url = "https://old.test/"
        bad = lambda u: {"state": "not_found", "code": 404, "final_url": None, "error": None}
        cache = {"checked": {url: {"state": "not_found", "code": 404, "checked_ts": 1000}}}
        cl.run([url], cache, now=1000 + 21 * 3600, checker=bad, sleep=lambda s: None)
        self.assertEqual(cache["checked"][url]["fail_streak"], 2)


def rec(brand, urls, dtype="SMARTPHONE", eid="1"):
    links = {k: ({"kind": "url", "url": u} if u else {"kind": "placeholder", "url": None})
             for k, u in zip(("prices", "repair", "parts"), urls)}
    return {"brand": brand, "brand_key": brand_key(brand), "device_type": dtype, "repairability_index": 3,
            "repairability_class": "B", "eprel_id": eid, "model": "M" + eid, "links": links,
            "battery_user_replaceable": False}


class AggregateChecksTest(unittest.TestCase):
    checks = {"https://ok.test/": {"state": "ok"}, "https://dead.test/": {"state": "not_found", "fail_streak": 2},
              "https://shy.test/": {"state": "blocked"}}

    def setUp(self):
        ok, dead, shy = "https://ok.test/", "https://dead.test/", "https://shy.test/"
        self.recs = [rec("Acme", (ok, ok, ok), eid="1"), rec("Acme", (ok, dead, ok), eid="2"),
                     rec("Acme", (ok, shy, ok), eid="3"), rec("Acme", (None, None, None), eid="4")]

    def test_brand_metrics(self):
        b = aggregate(self.recs, "SMARTPHONE", self.checks)[0]
        self.assertEqual(b["all_three_ok_pct"], 25.0)
        self.assertEqual(b["broken_pct"], 25.0)  # «blocked» no cuenta como roto
        t = totals(self.recs, "SMARTPHONE", self.checks)
        self.assertEqual(t["url_states"], {"ok": 7, "not_found": 1, "blocked": 1})

    def test_without_checks_no_columns(self):
        self.assertNotIn("broken_pct", aggregate(self.recs, "SMARTPHONE")[0])

    def test_site_shows_states(self):
        pending = "https://pending.test/"
        records = self.recs + [rec("Acme", (pending, None, None), eid="5")]
        checks = {**self.checks, pending: {"state": "http_error", "fail_streak": 1}}
        with tempfile.TemporaryDirectory() as d:
            snap, chk = os.path.join(d, "s.json"), os.path.join(d, "c.json")
            json.dump({"fetched_at": "2026-11-27T00:00:00Z", "source": "EPREL", "records": records}, open(snap, "w"))
            json.dump({"updated_at": "2026-11-28T00:00:00Z", "checked": checks}, open(chk, "w"))
            build(snap, d + "/site", chk)
            index = _read(d + "/site/index.html")
            self.assertIn("All three open", index)
            self.assertIn("links checked 2026-11-28", index)
            page = _read(d + "/site/brand/acme.html")
            self.assertIn('href="https://dead.test/" rel="nofollow noopener">URL</a> '
                          '<span class="st st-not_found">Broken link (404)</span></td>', page)
            self.assertEqual(page.count("Broken link"), 1)
            self.assertIn("not verifiable", page)
            self.assertIn("failed once, recheck pending", page)


if __name__ == "__main__":
    unittest.main()
