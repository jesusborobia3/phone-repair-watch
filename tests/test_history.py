import json
import os
import tempfile
import unittest

from prw.build import build
from prw.chart import line_chart
from prw.history import delta, iso_week, load_history, record, series, summarize
from tests.test_build import rec


def snap(d, name, fetched_at, recs):
    p = os.path.join(d, name)
    with open(p, "w") as f:
        json.dump({"fetched_at": fetched_at, "source": "EPREL", "records": recs}, f)
    return p



def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()

class HistoryTest(unittest.TestCase):
    def test_iso_week(self):
        self.assertEqual(iso_week("2026-11-27T22:00:00Z"), "2026-W48")
        self.assertEqual(iso_week("2027-01-01T00:00:00+00:00"), "2026-W53")

    def test_summary_is_small_and_has_no_records(self):
        s = summarize([rec("Acme", ("url",) * 3, model="Secret model")], "2026-11-27T00:00:00Z")
        self.assertEqual(s["device_types"]["SMARTPHONE"]["brands"]["acme"]["all_three_pct"], 100.0)
        self.assertNotIn("Secret model", json.dumps(s))

    def test_same_week_overwrites_and_series_order(self):
        with tempfile.TemporaryDirectory() as d:
            h = os.path.join(d, "history")
            a = [rec("Acme", ("placeholder",) * 3, eid="1"), rec("Acme", ("url",) * 3, eid="2")]
            b = [rec("Acme", ("url",) * 3, eid="1"), rec("Acme", ("url",) * 3, eid="2")]
            record(snap(d, "1.json", "2026-11-23T00:00:00Z", b), h)  # W48, luego se reemplaza
            record(snap(d, "2.json", "2026-11-27T00:00:00Z", a), h)  # W48
            record(snap(d, "3.json", "2026-12-04T00:00:00Z", b), h)  # W49
            open(os.path.join(h, "notes.txt"), "w").write("x")
            hist = load_history(h)
            self.assertEqual([x["week"] for x in hist], ["2026-W48", "2026-W49"])
            self.assertEqual(series(hist, "SMARTPHONE", "all_three_pct", "acme"),
                             [("2026-W48", 50.0), ("2026-W49", 100.0)])
            self.assertEqual(delta(hist, "SMARTPHONE", "all_three_pct", "acme"), 50.0)
            self.assertIsNone(delta(hist, "SMARTPHONE", "all_three_pct", "nobody"))
            self.assertEqual(series(hist, "TABLET", "all_three_pct"), [])


class ChartTest(unittest.TestCase):
    def test_escapes_and_single_point(self):
        html = line_chart([("<b>x</b>", [("2026-W48", 40.0)])], "T<script>")
        self.assertNotIn("<script>", html)
        self.assertNotIn("<b>x", html)
        self.assertIn("Only one week so far", html)
        self.assertNotIn("<polyline", html)

    def test_line_and_clamp(self):
        html = line_chart([("a", [("2026-W48", 0), ("2026-W49", 150)])], "t")
        self.assertIn("<polyline", html)
        self.assertNotIn("y=\"-", html)
        self.assertEqual(line_chart([("a", [])], "t"), "")


class BuildWithHistoryTest(unittest.TestCase):
    def test_delta_column_and_charts(self):
        with tempfile.TemporaryDirectory() as d:
            h = os.path.join(d, "history")
            r1 = [rec("Acme", ("placeholder",) * 3, eid=str(i)) for i in range(3)]
            r2 = [rec("Acme", ("url",) * 3, eid="0")] + r1[1:]
            record(snap(d, "1.json", "2026-11-27T00:00:00Z", r1), h)
            s2 = snap(d, "2.json", "2026-12-04T00:00:00Z", r2)
            record(s2, h)
            out = os.path.join(d, "site")
            build(s2, out, None, h)
            index = _read(os.path.join(out, "index.html"))
            self.assertIn("Week Δ", index)
            self.assertIn("<td>+33.3</td>", index)
            self.assertIn("<polyline", _read(os.path.join(out, "brand/acme.html")))
            self.assertEqual(len(json.load(open(os.path.join(out, "data/history.json")))), 2)

    def test_no_history_no_delta_column(self):
        with tempfile.TemporaryDirectory() as d:
            s = snap(d, "1.json", "2026-11-27T00:00:00Z", [rec("Acme", ("url",) * 3)])
            out = os.path.join(d, "site")
            build(s, out, None, os.path.join(d, "missing"))
            index = _read(os.path.join(out, "index.html"))
            self.assertNotIn("Week Δ", index)
            self.assertNotIn("<svg", index)
            self.assertFalse(os.path.exists(os.path.join(out, "data/history.json")))
