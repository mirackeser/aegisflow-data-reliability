# SPDX-License-Identifier: Apache-2.0
from http.client import HTTPConnection
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from aegisflow_dr.pipeline import InputRejected
from label_store import FILE, MAX_LABELS, REJECTED, LabelStore
from workbench import Workbench, make_server


class LabelStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_save_merge_remove_and_restart(self):
        store = LabelStore(self.tmp.name)
        store.save({"labels": {"TT101_PV": {"label": " Hat 1 sıcaklık ", "unit": "°C"}, "FT2": {"label": "Debi"}}})
        store.save({"labels": {"FT2": {"label": "", "unit": ""}, "PT3": {"unit": "<b>bar</b>"}}})
        expected = {"PT3": {"label": "", "unit": "bbar/b"}, "TT101_PV": {"label": "Hat 1 sıcaklık", "unit": "°C"}}
        self.assertEqual(store.overview()["labels"], expected)
        self.assertEqual(LabelStore(self.tmp.name).overview()["labels"], expected)
        self.assertEqual(oct(os.stat(Path(self.tmp.name) / FILE).st_mode & 0o777), "0o600")

    def test_physical_limits(self):
        store = LabelStore(self.tmp.name)
        store.save({"labels": {"flow": {"min": 0, "max": 60.5}, "temp": {"label": "T", "max": None}, "p": {"min": -1}}})
        self.assertEqual(store.overview()["labels"], {"flow": {"label": "", "unit": "", "min": 0, "max": 60.5},
                                                      "p": {"label": "", "unit": "", "min": -1}, "temp": {"label": "T", "unit": ""}})
        self.assertEqual(LabelStore(self.tmp.name).overview()["labels"]["flow"]["max"], 60.5)
        for item in ({"min": "0"}, {"max": True}, {"min": float("nan")}, {"max": float("inf")}, {"min": 1e16}, {"min": 5, "max": 1}):
            with self.assertRaises(InputRejected, msg=str(item)):
                store.save({"labels": {"x": item}})
        store.save({"labels": {"p": {"min": None}}})
        self.assertNotIn("p", store.overview()["labels"])

    def test_sampling_interval(self):
        store = LabelStore(self.tmp.name)
        store.save({"labels": {"ts": {"label": "Zaman", "interval": 60}, "fast": {"interval": 0.5}, "v": {"interval": None}}})
        self.assertEqual(store.overview()["labels"], {"fast": {"label": "", "unit": "", "interval": 0.5},
                                                      "ts": {"label": "Zaman", "unit": "", "interval": 60}})
        self.assertEqual(LabelStore(self.tmp.name).overview()["labels"]["ts"]["interval"], 60)
        for value in (0, -5, "60", True, float("nan"), float("inf"), 31_536_001):
            with self.assertRaises(InputRejected, msg=str(value)):
                store.save({"labels": {"ts": {"interval": value}}})
        store.save({"labels": {"fast": {"interval": None}}})
        self.assertNotIn("fast", store.overview()["labels"])

    def test_declared_rules(self):
        store = LabelStore(self.tmp.name)
        rules = [{"kind": "at_most", "other": "return_c", "tolerance": 0.5, "when": {"column": "pump", "above": 0}},
                 {"kind": "moves_with", "other": "flow", "sign": "positive"},
                 {"kind": "range", "max": 0.8, "when": {"column": "pump", "below": 0.5, "settle": 6}}, {"kind": "rate", "max_change": 1.5},
                 {"kind": "responds", "other": "flow", "rise": 0.5, "sign": "positive", "change": 3, "within": 5}]
        store.save({"labels": {"supply_c": {"label": "Gidiş", "rules": rules}, "x": {"rules": []}}})
        saved = store.overview()["labels"]
        self.assertEqual(saved["supply_c"]["rules"], rules)
        self.assertNotIn("x", saved, "an entry with no rules and nothing else is removed")
        self.assertEqual(LabelStore(self.tmp.name).overview()["labels"]["supply_c"]["rules"], rules)
        store.save({"labels": {"supply_c": {"label": "Gidiş", "rules": rules + rules[::-1]}}})
        self.assertEqual(store.overview()["labels"]["supply_c"]["rules"], rules, "a rule stated twice is kept once, in its first place")
        store.save({"labels": {"p": {"rules": [{"kind": "at_most", "other": "q"}]}}})
        self.assertEqual(store.overview()["labels"]["p"], {"label": "", "unit": "", "rules": [{"kind": "at_most", "other": "q", "tolerance": 0}]})
        for bad in ("x", [{"kind": "x", "other": "q"}], [{"kind": "at_most", "other": "supply_c"}], [{"kind": "at_most"}],
                    [{"kind": "moves_with", "other": "q"}], [{"kind": "at_most", "other": "q", "tolerance": -1}],
                    [{"kind": "at_most", "other": "q", "when": {"column": "z"}}], [{"kind": "at_most", "other": "q" * 121}],
                    [{"kind": "at_most", "other": "q"}] * 11):
            with self.assertRaises(InputRejected, msg=str(bad)[:60]):
                store.save({"labels": {"supply_c": {"rules": bad}}})

    def test_refusals(self):
        store = LabelStore(self.tmp.name)
        for request in ("x", {}, {"labels": {}}, {"labels": []}, {"labels": {"a": "x"}}, {"labels": {"a": {"other": 1}}},
                        {"labels": {"a": {"label": 5}}}, {"labels": {" ": {"label": "x"}}}, {"labels": {"a": {"label": "x" * 81}}},
                        {"labels": {"a": {"unit": "x" * 21}}}, {"labels": {"x" * 121: {"label": "a"}}},
                        {"labels": {str(i): {"label": "a"} for i in range(MAX_LABELS + 1)}}):
            with self.assertRaises(InputRejected, msg=str(request)[:60]):
                store.save(request)
        store.save({"labels": {str(i): {"label": "a"} for i in range(MAX_LABELS)}})
        with self.assertRaises(InputRejected):
            store.save({"labels": {"one more": {"label": "a"}}})

    def test_unreadable_file_is_moved_aside(self):
        path = Path(self.tmp.name) / FILE
        for content in ("{", json.dumps({"format_version": "1", "labels": {"a": {"label": 1}}})):
            path.write_text(content)
            self.assertTrue(LabelStore(self.tmp.name).overview()["rejected_on_load"])
            self.assertTrue((Path(self.tmp.name) / REJECTED).exists())


class LabelHttpTests(unittest.TestCase):
    def test_labels_over_http(self):
        with TemporaryDirectory() as directory:
            server = make_server(Workbench(directory, "/missing"), "label-token")
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                def call(path, body=None):
                    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    headers = {"Authorization": "Bearer label-token"}
                    if body is not None:
                        headers["Content-Type"] = "application/json"
                    connection.request("POST" if body is not None else "GET", path,
                                       body=None if body is None else json.dumps(body).encode(), headers=headers)
                    response = connection.getresponse()
                    status, payload = response.status, response.read()
                    connection.close()
                    return status, json.loads(payload)
                self.assertEqual(call("/api/labels")[1]["labels"], {})
                saved = call("/api/labels/save", {"labels": {"t": {"label": "Sıcaklık", "unit": "°C"}}})
                self.assertEqual(saved, (200, {"labels": {"t": {"label": "Sıcaklık", "unit": "°C"}}, "limit": MAX_LABELS, "rejected_on_load": False}))
                self.assertEqual(call("/api/labels/save", {"labels": {}})[0], 422)
                self.assertEqual(call("/api/labels/save", [1])[0], 422)
            finally:
                server.shutdown()
                server.server_close()
                thread.join()
