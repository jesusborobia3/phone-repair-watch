import os
import unittest
from unittest import mock

from prw import fetch


class HeadersTest(unittest.TestCase):
    def test_without_key_uses_referer(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            h = fetch.headers()
        self.assertIn("Referer", h)
        self.assertNotIn("x-api-key", h)

    def test_with_key_uses_api_key_and_no_referer(self):
        with mock.patch.dict(os.environ, {"EPREL_API_KEY": "abc"}, clear=True):
            h = fetch.headers()
        self.assertEqual(h["x-api-key"], "abc")
        self.assertNotIn("Referer", h)

    def test_blank_key_is_ignored(self):
        with mock.patch.dict(os.environ, {"EPREL_API_KEY": "  "}, clear=True):
            h = fetch.headers()
        self.assertIn("Referer", h)

    def test_headers_does_not_mutate_defaults(self):
        with mock.patch.dict(os.environ, {"EPREL_API_KEY": "abc"}, clear=True):
            fetch.headers()
        self.assertNotIn("x-api-key", fetch.HEADERS)


if __name__ == "__main__":
    unittest.main()
