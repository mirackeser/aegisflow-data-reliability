# SPDX-License-Identifier: Apache-2.0
"""The menu shows the four pages of the sensor analysis (Analysis, History, Agent office, Quality). The earlier pages
are hidden, not deleted: their address opens the analysis page. Pages other pages link to stay reachable."""
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest

HERE = Path(__file__).resolve().parent
RETIRED = {"/overview", "/investigations", "/sources", "/activity", "/history", "/knowledge", "/agents"}


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.where, self.links = [], []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("nav", "footer", "header", "aside"):
            self.where.append(attrs.get("id") or tag)
        if tag == "a":
            self.links.append((tuple(self.where), attrs.get("href")))

    def handle_endtag(self, tag):
        if tag in ("nav", "footer", "header", "aside") and self.where:
            self.where.pop()


class MenuTests(unittest.TestCase):
    def setUp(self):
        self.parser = _Links()
        self.parser.feed((HERE / "index.html").read_text(encoding="utf-8"))
        self.app = (HERE / "app.js").read_text(encoding="utf-8")

    def test_the_menu_has_the_four_analysis_pages(self):
        menu = [href for where, href in self.parser.links if "main-nav" in where]
        self.assertEqual(menu, ["/analyze", "/saved", "/office", "/quality"])

    def test_no_page_link_in_the_shell_points_at_a_retired_page(self):
        self.assertFalse([href for _, href in self.parser.links if href in RETIRED])
        self.assertFalse([href for where, href in self.parser.links if "footer" in where])

    def test_retired_addresses_open_the_analysis_page_and_their_code_stays(self):
        retired = re.search(r"const RETIRED=new Set\(\[([^\]]*)\]\)", self.app)
        self.assertIsNotNone(retired)
        self.assertEqual(set(re.findall(r"'([^']+)'", retired.group(1))), RETIRED)
        self.assertIn("route=PAGES[path]&&!RETIRED.has(path)?path:'/analyze';", self.app)
        pages = re.search(r"const PAGES=\{(.*?)\};", self.app, re.S).group(1)
        for path in RETIRED | {"/flow", "/incident", "/report"}:
            self.assertIn("'%s':" % path, pages)  # hidden, not deleted

    def test_pages_other_pages_link_to_are_not_retired(self):
        agentflow = (HERE / "agentflow.js").read_text(encoding="utf-8")
        incident = (HERE / "incident.js").read_text(encoding="utf-8")
        self.assertIn("href:'/flow?run='", agentflow)      # the analysis result links to the agent flow
        self.assertIn("href:'/report?incident='", incident)  # an incident links to its report
        self.assertFalse({"/flow", "/incident", "/report", "/analyze", "/saved", "/office", "/quality"} & RETIRED)


if __name__ == "__main__":
    unittest.main()
