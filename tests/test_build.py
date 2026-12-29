import csv
import json
import os
import tempfile
import unittest

from prw.aggregate import aggregate, totals
from prw.build import build


def rec(brand, kinds, idx=3.0, dtype="SMARTPHONE", eid="1", model="M"):
    links = {k: {"kind": v, "url": ("https://x.example/" if v in ("url", "marketplace") else None)}
             for k, v in zip(("prices", "repair", "parts"), kinds)}
    key = "".join(c for c in brand.lower() if c.isalnum())
    return {"brand": brand, "brand_key": key, "device_type": dtype, "repairability_index": idx,
            "repairability_class": "B", "eprel_id": eid, "model": model, "links": links,
            "battery_user_replaceable": False}



def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()

class AggregateTest(unittest.TestCase):
    def setUp(self):
        self.recs = [
            rec("Acme", ("url", "url", "url"), 4.0),
            rec("ACME", ("url", "placeholder", "url"), 3.0),
            rec("Acme", ("placeholder",) * 3, 2.0),
            rec("Bolt", ("marketplace", "url", "url"), 3.5),
            rec("Tab", ("url",) * 3, dtype="TABLET"),
        ]

    def test_per_brand_numbers(self):
        b = {x["brand_key"]: x for x in aggregate(self.recs, "SMARTPHONE")}
        self.assertEqual(b["acme"]["models"], 3)
        self.assertEqual(b["acme"]["brand"], "Acme")  # el nombre más repetido
        self.assertEqual(b["acme"]["avg_index"], 3.0)
        self.assertEqual(b["acme"]["all_three_pct"], 33.3)
        self.assertEqual(b["acme"]["none_pct"], 33.3)
        self.assertEqual(b["acme"]["link_url_pct"]["prices"], 66.7)
        self.assertEqual(b["bolt"]["all_three_pct"], 100.0)  # marketplace cuenta como enlace
        self.assertNotIn("tab", b)

    def test_order_and_ranked_flag(self):
        a = aggregate(self.recs, "SMARTPHONE")
        self.assertEqual([x["brand_key"] for x in a], ["bolt", "acme"])
        self.assertTrue(a[1]["ranked"])
        self.assertFalse(a[0]["ranked"])

    def test_totals(self):
        t = totals(self.recs, "SMARTPHONE")
        self.assertEqual((t["models"], t["brands"]), (4, 2))
        self.assertEqual(t["all_three_pct"], 50.0)


class BuildTest(unittest.TestCase):
    def test_csv_matches_brand_rankings(self):
        recs = [rec('Móvil, "One"', ("url",) * 3),
                rec("Acme", ("placeholder",) * 3, idx=None, dtype="TABLET", eid="2")]
        with tempfile.TemporaryDirectory() as d:
            snap = os.path.join(d, "s.json")
            with open(snap, "w") as f:
                json.dump({"fetched_at": "2026-11-27T00:00:00Z", "source": "EPREL", "records": recs}, f)
            out = os.path.join(d, "site")
            build(snap, out)
            for page in ("index.html", "tablets.html"):
                self.assertIn('href="data/brands.csv"', _read(os.path.join(out, page)))
            data = json.loads(_read(os.path.join(out, "data", "brands.json")))
            with open(os.path.join(out, "data", "brands.csv"), encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([r["device_type"] for r in rows], ["SMARTPHONE", "TABLET"])
            for row in rows:
                brand = data["device_types"][row.pop("device_type")]["brands"][0]
                self.assertEqual(row.keys(), brand.keys())
                for key, value in brand.items():
                    if isinstance(value, dict):
                        self.assertEqual(json.loads(row[key]), value)
                    else:
                        self.assertEqual(row[key], "" if value is None else str(value))

    def test_build_site_and_escaping(self):
        recs = [rec("Evil<script>", ("url",) * 3, model='<img src=x onerror=1>'),
                rec("Acme", ("placeholder",) * 3, dtype="TABLET", eid="2")]
        with tempfile.TemporaryDirectory() as d:
            snap = os.path.join(d, "s.json")
            with open(snap, "w") as f:
                json.dump({"fetched_at": "2026-11-27T00:00:00Z", "source": "EPREL", "records": recs}, f)
            out = os.path.join(d, "site")
            build(snap, out)
            for name in ("index.html", "tablets.html", "about.html", "style.css", "sort.js",
                         "data/brands.json", "brand/evilscript.html", "brand/acme.html"):
                self.assertTrue(os.path.exists(os.path.join(out, name)), name)
            index = _read(os.path.join(out, "index.html"))
            page = _read(os.path.join(out, "brand/evilscript.html"))
            self.assertNotIn("<script>alert", index)
            self.assertNotIn("Evil<script>", index)
            self.assertIn("Evil&lt;script&gt;", index)
            self.assertNotIn("<img src=x", page)
            self.assertIn("eprel.ec.europa.eu/screen/product/smartphonestablets20231669/1", page)

    def test_real_snapshot_has_no_emails(self):
        path = os.path.join(os.path.dirname(__file__), "..", "data", "snapshot.json")
        if not os.path.exists(path):
            self.skipTest("sin instantánea")
        with tempfile.TemporaryDirectory() as d:
            build(path, d + "/site")
            for root, _, files in os.walk(d + "/site"):
                for fn in files:
                    if fn.endswith((".html", ".json")):
                        self.assertNotIn("@", _read(os.path.join(root, fn)), fn)


if __name__ == "__main__":
    unittest.main()
