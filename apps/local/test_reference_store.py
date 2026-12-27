# SPDX-License-Identifier: Apache-2.0
import base64
from http.client import HTTPConnection
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from aegisflow_dr.pipeline import InputRejected
from reference_store import FILE, MAX_SETS, REJECTED, ReferenceStore
from workbench import Workbench, make_server

CSV = base64.b64encode(b"ts,temp_c\n2026-01-01T00:00:00,21.5\n").decode()


def files(*names):
    return [{"name": name, "csv_b64": CSV} for name in names]


class ReferenceStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_save_list_get_replace_remove_and_restart(self):
        times = iter(["2026-12-01T10:00:00Z", "2026-12-02T10:00:00Z", "2026-12-03T10:00:00Z"])
        store = ReferenceStore(self.tmp.name, clock=lambda: next(times))
        first = store.save({"name": "Hat 1 · Ocak", "files": files("ocak.csv", "şubat.csv")})
        self.assertEqual(first["files"], [{"name": "ocak.csv", "bytes": 35}, {"name": "şubat.csv", "bytes": 35}])
        store.save({"name": "<b>Hat 2</b>", "files": files("a.csv")})
        self.assertEqual([s["name"] for s in store.overview()["sets"]], ["bHat 2b", "Hat 1 · Ocak"])  # newest first
        self.assertNotIn("csv_b64", store.overview()["sets"][0]["files"][0])
        store.save({"name": "Hat 1 · Ocak", "files": files("mart.csv")})  # replaces
        self.assertEqual(oct(os.stat(Path(self.tmp.name) / FILE).st_mode & 0o777), "0o600")
        restored = ReferenceStore(self.tmp.name)
        self.assertEqual(restored.get("Hat 1 · Ocak")["files"], files("mart.csv"))
        restored.remove("Hat 1 · Ocak")
        self.assertEqual([s["name"] for s in ReferenceStore(self.tmp.name).overview()["sets"]], ["bHat 2b"])
        for missing in (lambda: restored.get("Hat 1 · Ocak"), lambda: restored.remove("Hat 1 · Ocak")):
            with self.assertRaises(KeyError):
                missing()

    def test_limit_and_refusals(self):
        store = ReferenceStore(self.tmp.name)
        for i in range(MAX_SETS):
            store.save({"name": "set %d" % i, "files": files("a.csv")})
        with self.assertRaises(InputRejected):
            store.save({"name": "one more", "files": files("a.csv")})
        store.save({"name": "set 0", "files": files("b.csv")})  # replacing stays allowed at the limit
        bad = ["x", {"name": "a"}, {"name": " ", "files": files("a.csv")}, {"name": 5, "files": files("a.csv")},
               {"name": "a", "files": []}, {"name": "a", "files": files(*"abcdef")}, {"name": "a", "files": [{"name": "a"}]},
               {"name": "a", "files": [{"name": "a", "csv_b64": 5}]}, {"name": "a", "files": [{"name": "a", "csv_b64": "%%"}]},
               {"name": "a", "files": [{"name": "a", "csv_b64": ""}]},
               {"name": "a", "files": [{"name": "a", "csv_b64": base64.b64encode(b"x" * 1_000_001).decode()}]}]
        for request in bad:
            with self.assertRaises(InputRejected, msg=str(request)[:60]):
                store.save(request)

    def test_a_proposed_update_never_replaces_a_set(self):
        store = ReferenceStore(self.tmp.name)
        store.save({"name": "Hat 1", "files": files("ocak.csv")})
        with self.assertRaises(InputRejected):
            store.save({"name": "Hat 1", "files": files("yeni.csv"), "keep": True})
        self.assertEqual(store.get("Hat 1")["files"], files("ocak.csv"))  # the old set is as it was
        store.save({"name": "Hat 1 · yeni", "files": files("ocak.csv", "yeni.csv"), "keep": True})
        self.assertEqual(len(store.overview()["sets"]), 2)
        store.save({"name": "Hat 1", "files": files("mart.csv"), "keep": False})  # an ordinary save still replaces
        for keep in (1, "yes", None):
            with self.assertRaises(InputRejected, msg=str(keep)):
                store.save({"name": "Hat 2", "files": files("a.csv"), "keep": keep})

    def test_unreadable_file_is_moved_aside(self):
        path = Path(self.tmp.name) / FILE
        for content in ("{", json.dumps({"format_version": "1", "sets": {"a": {"saved_at": "x", "files": []}}})):
            path.write_text(content)
            self.assertTrue(ReferenceStore(self.tmp.name).rejected_on_load)
            self.assertTrue((Path(self.tmp.name) / REJECTED).exists())
            self.assertFalse(path.exists())


class ReferenceHttpTests(unittest.TestCase):
    def test_reference_library_over_http(self):
        with TemporaryDirectory() as directory:
            server = make_server(Workbench(directory, "/missing"), "ref-token")
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                def call(path, body=None):
                    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    headers = {"Authorization": "Bearer ref-token"}
                    if body is not None:
                        headers["Content-Type"] = "application/json"
                    connection.request("POST" if body is not None else "GET", path,
                                       body=None if body is None else json.dumps(body).encode(), headers=headers)
                    response = connection.getresponse()
                    status, payload = response.status, response.read()
                    connection.close()
                    return status, json.loads(payload)
                self.assertEqual(call("/api/references")[1]["sets"], [])
                self.assertEqual(call("/api/references/save", {"name": "Hat 1", "files": files("a.csv")})[0], 200)
                self.assertEqual(call("/api/references/get", {"name": "Hat 1"})[1]["files"], files("a.csv"))
                self.assertEqual(call("/api/references/get", {"name": "nope"})[0], 404)
                self.assertEqual(call("/api/references/get", {"name": []})[0], 400)
                self.assertEqual(call("/api/references/save", {"name": "x"})[0], 422)
                self.assertEqual(call("/api/references/save", [1])[0], 400)
                self.assertEqual(call("/api/references/remove", {"name": "Hat 1"})[1], {"removed": "Hat 1"})
                self.assertEqual(call("/api/references/remove", {"name": "Hat 1"})[0], 404)
            finally:
                server.shutdown()
                server.server_close()
                thread.join()
