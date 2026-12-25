#!/usr/bin/env python3
"""python3 tests/test_design.py   (the browser tests need Playwright; without it they are skipped)"""
import importlib.util
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("design_scan", os.path.join(ROOT, "design", "scan.py"))
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)
PROBE = open(os.path.join(ROOT, "design", "probe.js"), encoding="utf-8").read()
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class ListTest(unittest.TestCase):
    def test_list_and_probe_name_the_same_signs(self):
        names = scan.sign_names()
        self.assertEqual(list(names), [f"D{i}" for i in range(1, 33)])
        self.assertEqual(set(re.findall(r'mark\("(D\d+)"', PROBE)), {f"D{i}" for i in range(1, 27)})


@unittest.skipIf(sync_playwright is None, "Playwright is not installed")
class BrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            cls.pages = {n: scan.measure(browser, os.path.join(ROOT, "tests", "pages", n + ".html"), PROBE)
                         for n in ("generic", "cream", "dark", "plain")}
            browser.close()

    def seen(self, name, width=1366):
        return set(next(r for r in self.pages[name] if r["width"] == width)["seen"])

    def test_generic_page(self):
        self.assertEqual(self.seen("generic"), {f"D{i}" for i in (4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26)})

    def test_cream_page(self):
        self.assertEqual(self.seen("cream"), {"D1", "D3"})

    def test_dark_page(self):
        self.assertEqual(self.seen("dark"), {"D2"})

    def test_plain_page_is_quiet(self):
        for r in self.pages["plain"]:
            self.assertEqual((r["seen"], r["sideways_scroll"]), ([], 0))

    def test_text_on_a_gradient_is_not_guessed(self):
        self.assertGreaterEqual(self.pages["generic"][1]["contrast_unmeasured"], 2)

    def test_sideways_scroll_on_a_phone(self):
        self.assertGreater(self.pages["generic"][0]["sideways_scroll"], 0)


if __name__ == "__main__":
    unittest.main()
