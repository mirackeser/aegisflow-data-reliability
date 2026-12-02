# SPDX-License-Identifier: Apache-2.0
"""The committed synthetic sensor examples: generated exactly by the tool, each showing its documented result."""
from http.client import HTTPConnection
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import build_sensor_examples  # noqa: E402
from aegisflow_dr.baseline import build_baseline, compare  # noqa: E402
from aegisflow_dr.hypotheses import investigate  # noqa: E402
from workbench import Workbench, make_server  # noqa: E402

EXAMPLES = Path(__file__).with_name("examples")
EXPECTED = {  # file: (supported (mechanism, column) or None, records)
    "unit_error.csv": (("unit_change", "pressure_kpa"), 400),
    "calibration_offset.csv": (("calibration_offset", "temp_c"), 400),
    "missing_values.csv": (("field_outage", "flow_lpm"), 400),
    "missing_rows.csv": (("partial_load", None), 160),
    "healthy.csv": (None, 400),
}


class SensorExampleTests(unittest.TestCase):
    def test_committed_files_match_the_generator(self):
        built = build_sensor_examples.build()
        self.assertEqual(sorted(built), sorted([*EXPECTED, "reference.csv"]))
        for name, data in built.items():
            with self.subTest(name=name):
                self.assertEqual((EXAMPLES / name).read_bytes(), data)

    def test_each_example_shows_its_expected_result(self):
        base = build_baseline([(EXAMPLES / "reference.csv").read_bytes()])
        for name, (truth, records) in EXPECTED.items():
            with self.subTest(name=name):
                payload = (EXAMPLES / name).read_bytes()
                record = investigate(base, payload, as_of=build_sensor_examples.AS_OF)
                supported = [(h["mechanism"], h["column"]) for h in record["hypotheses"] if h["status"] == "supported"]
                self.assertEqual(supported, [truth] if truth else [])
                self.assertEqual(compare(base, payload, as_of=build_sensor_examples.AS_OF)["records"], records)
                self.assertEqual(bool(record["observations"]), truth is not None)

    def test_examples_and_the_analysis_page_are_served(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        server = make_server(Workbench(tmp.name, "/missing"), "examples-token")
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            def call(path):
                c = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                c.request("GET", path)
                r = c.getresponse()
                value = (r.status, r.getheader("Content-Type"), r.read())
                c.close()
                return value
            status, kind, body = call("/examples/reference.csv")
            self.assertEqual((status, kind), (200, "text/csv; charset=utf-8"))
            self.assertEqual(body, (EXAMPLES / "reference.csv").read_bytes())
            for name in EXPECTED:
                self.assertEqual(call("/examples/" + name)[0], 200)
            self.assertNotEqual(call("/examples/../workbench.py")[0], 200)
            self.assertNotEqual(call("/examples/")[0], 200)
            self.assertEqual(call("/analyze")[:2], (200, "text/html; charset=utf-8"))
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    unittest.main()
