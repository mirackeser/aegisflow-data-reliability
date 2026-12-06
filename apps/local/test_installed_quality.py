# SPDX-License-Identifier: Apache-2.0
"""The README installs the package, so the workbench imports it from site-packages, where docs/ and fixtures/ are not
beside it. The quality page must still show the committed real-data trial and the saved runs; the workbench reads them
from its own checkout. Run in a child process with a copy of the package outside the checkout, as an install leaves it."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# The live, seconds-long evaluations are replaced: only where the committed reports are read from is under test.
SCRIPT = """
import json
from unittest import mock
import aegisflow_dr, workbench
from aegisflow_dr import quality as q
live = {name: mock.Mock(return_value={"id": name})
        for name in ("hypotheses_card", "baseline_card", "profiling_card", "checks_card")}
with mock.patch.multiple(q, **live), mock.patch("aegisflow_dr.hypotheses_eval.evaluate"), \\
        mock.patch("aegisflow_dr.baseline_eval.evaluate"), mock.patch("aegisflow_dr.profiling_eval.evaluate"), \\
        mock.patch("aegisflow_dr.check_evaluation.evaluate"):
    print(json.dumps({"package": aegisflow_dr.__file__, "alone": q.summary(),
                      "page": json.loads(workbench.quality_report())}))
"""


class InstalledQualityTests(unittest.TestCase):
    def test_an_installed_package_still_shows_the_real_data_trial_and_the_saved_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            site = Path(folder).resolve()
            shutil.copytree(ROOT / "src" / "aegisflow_dr", site / "aegisflow_dr",
                            ignore=shutil.ignore_patterns("__pycache__"))
            env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(site), str(HERE))))
            run = subprocess.run([sys.executable, "-c", SCRIPT], cwd=site, env=env, capture_output=True, text=True,
                                 timeout=120)
            self.assertEqual(run.returncode, 0, run.stderr)
            result = json.loads(run.stdout)
            self.assertEqual(Path(result["package"]).parent, site / "aegisflow_dr")
        # The package on its own cannot see the reports (the bug); the page, through the workbench, can.
        self.assertEqual(result["alone"]["real_data"], {"id": "real_data", "available": False})
        self.assertTrue(result["page"]["real_data"]["available"])
        self.assertEqual(result["page"]["real_data"]["clean_pairs"]["denominator"], 26)
        self.assertEqual([(c["id"], c.get("available")) for c in result["page"]["evaluations"][:3]],
                         [("plant", True), ("agents", True), ("agents_v1", True)])


if __name__ == "__main__":
    unittest.main()
