import os
import unittest
from unittest.mock import patch
from quality_lab import inspect_catalogue as lab

URL = "https://example.org/watch"
ROWS = [{"brand": "Test", "size": 25.6, "url": URL}, {"brand": "Test", "url": URL+"2"}]
CFG = dict(mode="scrape", brand="Test", urls=[], limit=2)


class TestLab(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, lab.HOSTED, clear=True))
        self.enterContext(patch.object(lab.time, "sleep"))
        self.enterContext(patch.object(lab.socket, "getaddrinfo", side_effect=AssertionError("DNS forbidden in tests")))
        self.enterContext(patch.object(lab.requests, "get", side_effect=AssertionError("HTTP forbidden in tests")))

    def test_runner_identity(self):
        for key in lab.HOSTED:
            with patch.dict(os.environ, {key: "wrong"}):
                with self.assertRaises(RuntimeError):
                    lab.compare(CFG, ROWS)
                with self.assertRaises(RuntimeError):
                    lab.download(URL)

    def test_offline(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(lab, "download") as mock:
            self.assertEqual(lab.compare(dict(CFG, mode="offline"), ROWS)[0]["status"], "offline")
            mock.assert_not_called()

    def test_restrict_targets(self):
        for config in (dict(limit=11), dict(limit=0), dict(mode="bad"), dict(brand="Unknown"),
                       dict(mode="lookup", urls=[URL+"3"]), dict(urls=[URL])):
            with self.assertRaises(ValueError):
                lab.select({**CFG, **config}, ROWS)
        self.assertEqual(lab.select(dict(CFG, mode="lookup", urls=[URL]), ROWS), ROWS[:1])
        for u in ("http://example.org", "https://localhost", "https://u@example.org", "https://example.org:8443"):
            with self.assertRaises(ValueError):
                lab.origin(u)

    def test_robots_denial(self):
        with patch.object(lab, "download", return_value=(200, "User-agent: *\nDisallow: /")) as mock:
            self.assertEqual(lab.compare(CFG, ROWS)[0]["status"], "robots disallowed")
            self.assertEqual(mock.call_count, 1)

    def test_throttle_stops_requests(self):
        with patch.object(lab, "download", side_effect=[(404, ""), (429, "")]) as mock:
            self.assertEqual([r["status"] for r in lab.compare(CFG, ROWS)], ["HTTP 429", "host paused"])
            self.assertEqual(mock.call_count, 2)

    def test_difference(self):
        with patch.object(lab, "download", side_effect=[(404, ""), (200, "<p>Case diameter: 42 mm</p>")]):
            row = lab.compare(dict(CFG, limit=1), ROWS)[0]
            self.assertEqual(row["stored"]["size"], 25.6)
            self.assertEqual(row["parsed"]["size"], 42)
            self.assertIn("size", row["differences"])
