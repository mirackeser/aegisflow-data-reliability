# SPDX-License-Identifier: Apache-2.0
import re
import unittest
from pathlib import Path

from aegisflow_dr.agents.registry import ROLES

ROOT = Path(__file__).resolve().parents[1]


class AgentCatalogDoc(unittest.TestCase):
    def test_the_table_matches_the_registry(self):
        text = (ROOT / "docs" / "final" / "AGENT_CATALOG.md").read_text("utf-8")
        rows = re.findall(r"^\| (A\d\d) \| ([^|]+) \| (\w+) \| (\w+) \|", text, re.M)
        self.assertEqual([(a, n.strip(), layer, kind) for a, n, layer, kind in rows],
                         [(r.agent_id, r.name, r.layer, r.kind) for r in ROLES])


if __name__ == "__main__":
    unittest.main()
