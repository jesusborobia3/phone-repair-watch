import unittest

from prw.normalize import classify_link, normalize


class ClassifyLink(unittest.TestCase):
    def test_placeholders(self):
        for v in ["/", "-", " - ", "N/A", "n/a", "NA", "none", "--", "0"]:
            self.assertEqual(classify_link(v)[0], "placeholder", v)

    def test_empty(self):
        self.assertEqual(classify_link(None)[0], "empty")
        self.assertEqual(classify_link("   ")[0], "empty")

    def test_manual(self):
        self.assertEqual(classify_link("See Manual")[0], "manual")
        self.assertEqual(classify_link("Please refer to the user manual")[0], "manual")

    def test_url(self):
        self.assertEqual(classify_link("https://acme.eu/parts"), ("url", "https://acme.eu/parts"))
        self.assertEqual(classify_link("www.acme.eu"), ("url", "https://www.acme.eu"))

    def test_example_domain_is_placeholder(self):
        self.assertEqual(classify_link("https://www.example.com/parts")[0], "placeholder")

    def test_marketplace(self):
        self.assertEqual(classify_link("https://www.aliexpress.com/store/1")[0], "marketplace")
        self.assertEqual(classify_link("https://temu.com/x")[0], "marketplace")

    def test_other_text(self):
        self.assertEqual(classify_link("Contact customer service")[0], "other")


def hit(core, version, **kw):
    base = {
        "productModelCoreId": core, "versionNumber": version, "eprelRegistrationNumber": str(core * 10 + version),
        "supplierOrTrademark": "Acme ", "modelIdentifier": "X1", "deviceType": "SMARTPHONE",
        "status": "PUBLISHED", "blocked": False, "repairabilityIndex": 3.5,
        "webLinkPretaxPrices": "/", "webLinkRepairInstructions": "https://acme.example/repair",
        "webLinkInfoSparePartsAvailability": "See Manual",
        "contactDetails": {"email": "someone@example.com", "phone": "+00 000"},
        "organisation": {"firstName": "Ann", "lastName": "Example"},
    }
    base.update(kw)
    return base


class Normalize(unittest.TestCase):
    def test_keeps_latest_version(self):
        recs = normalize([hit(1, 1, modelIdentifier="old"), hit(1, 3, modelIdentifier="new"), hit(1, 2)])
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["model"], "new")

    def test_drops_unpublished_and_blocked(self):
        recs = normalize([hit(1, 1, status="DRAFT"), hit(2, 1, blocked=True), hit(3, 1)])
        self.assertEqual([r["core_id"] for r in recs], [3])

    def test_no_personal_data(self):
        rec = normalize([hit(1, 1)])[0]
        flat = repr(rec)
        for bad in ["someone@example.com", "+00 000", "Ann", "contactDetails", "organisation"]:
            self.assertNotIn(bad, flat)

    def test_links_and_brand(self):
        rec = normalize([hit(1, 1)])[0]
        self.assertEqual(rec["brand"], "Acme")
        self.assertEqual(rec["brand_key"], "acme")
        self.assertEqual(rec["links"]["prices"]["kind"], "placeholder")
        self.assertEqual(rec["links"]["repair"]["kind"], "url")
        self.assertEqual(rec["links"]["parts"]["kind"], "manual")


if __name__ == "__main__":
    unittest.main()
