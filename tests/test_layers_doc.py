# SPDX-License-Identifier: Apache-2.0
"""docs/layers.md names only code that exists and repeats the capability map's counts."""
from pathlib import Path
import re
import unittest

from aegisflow_dr.capability_map import capability_map
from aegisflow_dr.agents.registry import ROLES

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "aegisflow_dr"


class LayersDocTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = " ".join((ROOT / "docs" / "layers.md").read_text(encoding="utf-8").split())

    def test_every_named_path_exists(self):
        names = re.findall(r"`([\w./]+)`", self.text)
        self.assertGreaterEqual(len(names), 10)
        for name in names:
            with self.subTest(name=name):
                candidates = (PACKAGE / name, ROOT / name, ROOT / "apps" / "local" / name)
                self.assertTrue(any(path.exists() for path in candidates), name)

    def test_counts_and_model_roles_match_the_code(self):
        counts = capability_map()["counts"]
        self.assertIn("%d implemented, %d partial" % (counts["implemented"], counts["partial"]), self.text)
        self.assertEqual((counts["unavailable"], counts["disabled"], counts["planned"]), (1, 1, 0))
        model = sorted(spec.agent_id for spec in ROLES if spec.kind in ("llm", "hybrid"))
        self.assertIn(", ".join(model[:-1]) + " and " + model[-1] + " can ask the optional local model", self.text)

    def test_the_old_planned_ui_wording_is_gone(self):
        self.assertNotIn("apps/web` is planned", self.text)
        self.assertNotIn("No product UI", self.text)
        self.assertTrue((ROOT / "apps" / "local" / "index.html").exists())


if __name__ == "__main__":
    unittest.main()
