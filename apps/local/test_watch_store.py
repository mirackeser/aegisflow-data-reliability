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
from reference_store import ReferenceStore
from watch_store import FILE, REJECTED, FolderWatch
from workbench import Workbench, make_server

CSV = b"ts,temp_c\n2026-01-01T00:00:00,21.5\n"
OLD = 1_700_000_000  # a modification time long settled under the test clock


def put(folder, name, data=CSV, mtime=OLD):
    path = Path(folder) / name
    path.write_bytes(data)
    os.utime(path, (mtime, mtime))
    return path


class FolderWatchTests(unittest.TestCase):
    def setUp(self):
        self.state, self.folder = TemporaryDirectory(), TemporaryDirectory()
        self.addCleanup(self.state.cleanup)
        self.addCleanup(self.folder.cleanup)
        self.references = ReferenceStore(self.state.name)
        self.references.save({"name": "Hat 1", "files": [{"name": "r.csv", "csv_b64": base64.b64encode(CSV).decode()}]})
        self.now = OLD + 60
        self.watch = FolderWatch(self.state.name, self.references, clock=lambda: self.now, stamp=lambda: "T0")

    def start(self):
        return self.watch.start({"folder": self.folder.name, "reference_set": "Hat 1"})

    def test_only_new_settled_files_are_offered_once(self):
        put(self.folder.name, "old.csv")
        self.assertEqual(self.start()["pending"], [])
        put(self.folder.name, "new.xlsx", b"PK")
        put(self.folder.name, ".hidden.csv")
        put(self.folder.name, "~$lock.xlsx")
        put(self.folder.name, "notes.pdf")
        put(self.folder.name, "empty.csv", b"")
        os.mkdir(Path(self.folder.name) / "sub.csv")
        os.symlink(Path(self.folder.name) / "old.csv", Path(self.folder.name) / "link.csv")
        first = self.watch.status()
        self.assertEqual((first["pending"], first["settling"]), ([], 1))  # seen once: not settled yet
        self.assertEqual(self.watch.status()["pending"], [{"name": "new.xlsx", "bytes": 2}])
        # A file that is still being written (modified just now) waits.
        put(self.folder.name, "fresh.csv", mtime=self.now - 1)
        self.watch.status()
        self.assertEqual([p["name"] for p in self.watch.status()["pending"]], ["new.xlsx"])
        taken = self.watch.take("new.xlsx")
        self.assertEqual(base64.b64decode(taken["data_b64"]), b"PK")
        for name in ("new.xlsx", "old.csv", "missing.csv", "link.csv", 5):
            with self.assertRaises((KeyError, InputRejected)):
                self.watch.take(name)
        # Survives a restart; a changed file counts as new.
        again = FolderWatch(self.state.name, self.references, clock=lambda: self.now)
        put(self.folder.name, "new.xlsx", b"PK2")
        again.status()
        self.assertEqual([p["name"] for p in again.status()["pending"]], ["new.xlsx"])
        self.assertEqual(oct(os.stat(Path(self.state.name) / FILE).st_mode & 0o777), "0o600")

    def test_a_file_changed_between_scan_and_take_is_refused(self):
        self.start()
        put(self.folder.name, "a.csv")
        self.watch.status()
        self.watch.status()
        put(self.folder.name, "a.csv", CSV + b"2026-01-01T00:01:00,21.6\n")
        with self.assertRaises(KeyError):
            self.watch.take("a.csv")

    def test_problems_and_stop(self):
        self.start()
        self.references.remove("Hat 1")
        self.assertEqual(self.watch.status()["problem"], "reference_missing")
        self.references.save({"name": "Hat 1", "files": [{"name": "r.csv", "csv_b64": base64.b64encode(CSV).decode()}]})
        self.folder.cleanup()
        self.assertEqual(self.watch.status()["problem"], "folder_unreadable")
        self.assertEqual(self.watch.stop(), {"watching": False, "rejected_on_load": False})
        with self.assertRaises(KeyError):
            self.watch.take("a.csv")
        self.assertFalse(FolderWatch(self.state.name, self.references).status()["watching"])

    def test_start_refusals(self):
        put(self.folder.name, "f.csv")
        for request in ("x", {"folder": "a"}, {"folder": 5, "reference_set": "Hat 1"}, {"folder": " ", "reference_set": "Hat 1"},
                        {"folder": "relative/dir", "reference_set": "Hat 1"}, {"folder": "/no/such/dir", "reference_set": "Hat 1"},
                        {"folder": str(Path(self.folder.name) / "f.csv"), "reference_set": "Hat 1"},
                        {"folder": self.folder.name, "reference_set": "nope"}, {"folder": "a\x00b", "reference_set": "Hat 1"}):
            with self.assertRaises(InputRejected, msg=str(request)):
                self.watch.start(request)

    def test_unreadable_file_is_moved_aside(self):
        path = Path(self.state.name) / FILE
        for content in ("{", json.dumps({"format_version": "1", "watch": {"folder": 1}})):
            path.write_text(content)
            watch = FolderWatch(self.state.name, self.references)
            self.assertTrue(watch.status()["rejected_on_load"])
            self.assertTrue((Path(self.state.name) / REJECTED).exists())


class WatchHttpTests(unittest.TestCase):
    def test_watch_over_http(self):
        with TemporaryDirectory() as directory, TemporaryDirectory() as folder:
            bench = Workbench(directory, "/missing")
            bench.references.save({"name": "Hat 1", "files": [{"name": "r.csv", "csv_b64": base64.b64encode(CSV).decode()}]})
            server = make_server(bench, "watch-token")
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                def call(path, body=None):
                    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    headers = {"Authorization": "Bearer watch-token"}
                    if body is not None:
                        headers["Content-Type"] = "application/json"
                    connection.request("POST" if body is not None else "GET", path,
                                       body=None if body is None else json.dumps(body).encode(), headers=headers)
                    response = connection.getresponse()
                    status, payload = response.status, response.read()
                    connection.close()
                    return status, json.loads(payload)
                self.assertFalse(call("/api/watch")[1]["watching"])
                self.assertEqual(call("/api/watch/start", {"folder": folder, "reference_set": "nope"})[0], 422)
                self.assertTrue(call("/api/watch/start", {"folder": folder, "reference_set": "Hat 1"})[1]["watching"])
                put(folder, "a.csv")
                call("/api/watch")
                self.assertEqual(call("/api/watch")[1]["pending"], [{"name": "a.csv", "bytes": len(CSV)}])
                self.assertEqual(base64.b64decode(call("/api/watch/take", {"name": "a.csv"})[1]["data_b64"]), CSV)
                self.assertEqual(call("/api/watch/take", {"name": "a.csv"})[0], 404)
                self.assertEqual(call("/api/watch/take", [1])[0], 400)
                self.assertFalse(call("/api/watch/stop", {})[1]["watching"])
            finally:
                server.shutdown()
                server.server_close()
                thread.join()
