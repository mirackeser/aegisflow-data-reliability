# SPDX-License-Identifier: Apache-2.0
import base64
from http.client import HTTPConnection
import io
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
import zipfile

from aegisflow_dr.forecast import project_all
from aegisflow_dr.pipeline import InputRejected
from analysis_store import FILE, MAX_RECORD_BYTES, REJECTED, AnalysisStore
from workbench import Workbench, make_server, start_link


def damaged_workbook():
    """A one-part .xlsx stored uncompressed with its first stored byte changed, so reading the part fails its CRC."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        archive.writestr("xl/workbook.xml", "<workbook/>")
    payload = bytearray(buffer.getvalue())
    payload[30 + len("xl/workbook.xml")] ^= 1
    return bytes(payload)


def analysis(**changes):
    item = {"file": "unit_error.csv", "references": ["reference.csv"], "as_of": "2026-01-02T02:40:00",
            "summary": {"state": "inconsistent", "findings": 2, "records": 400,
                        "columns": [{"name": "temp_c", "mean": 71.6, "status": "changed"},
                                    {"name": "flow_lpm", "mean": None, "status": "ok"}]},
            "run_id": None, "view": {"comparison": {"findings": []}}}
    item.update(changes)
    return item


class AnalysisStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_save_list_get_annotate_remove_and_restart(self):
        store = AnalysisStore(self.tmp.name, clock=lambda: "2026-12-02T10:00:00Z")
        first = store.save(analysis())
        second = store.save(analysis(file="<b>healthy.csv</b>", summary={**analysis()["summary"], "state": "consistent"}))
        self.assertRegex(first["id"], r"an-[0-9a-f]{16}")
        self.assertEqual(second["file"], "bhealthy.csvb")
        listing = store.overview()["analyses"]
        self.assertEqual([item["id"] for item in listing], [second["id"], first["id"]])  # newest first
        self.assertNotIn("view", listing[0])
        self.assertFalse(listing[0]["has_ai"])
        ai = {"state": "done", "mechanisms": ["unit_change"]}
        annotated = store.annotate({"id": first["id"], "ai": ai, "run_id": "run-" + "a" * 24})
        self.assertTrue(annotated["has_ai"])
        self.assertEqual(oct(os.stat(Path(self.tmp.name) / FILE).st_mode & 0o777), "0o600")
        restored = AnalysisStore(self.tmp.name)
        self.assertEqual(restored.get(first["id"])["ai"], ai)
        self.assertEqual(restored.get(first["id"])["view"], {"comparison": {"findings": []}})
        restored.remove(first["id"])
        self.assertEqual([item["id"] for item in AnalysisStore(self.tmp.name).overview()["analyses"]], [second["id"]])
        for missing in (lambda: restored.get("an-0000000000000000"), lambda: restored.remove(first["id"]),
                        lambda: restored.annotate({"id": first["id"], "ai": None, "run_id": None})):
            with self.assertRaises(KeyError):
                missing()

    def test_review_is_kept_cleared_and_survives_annotation_and_old_files(self):
        store = AnalysisStore(self.tmp.name, clock=lambda: "2026-12-03T09:00:00Z")
        saved = store.save(analysis())
        self.assertIsNone(saved["review"])
        reviewed = store.review({"id": saved["id"], "verdict": "false_alarm", "note": " Sensor\nswapped <b>during</b> service "})
        self.assertEqual(reviewed["review"], {"verdict": "false_alarm", "note": "Sensor swapped bduring/b service",
                                              "at": "2026-12-03T09:00:00Z"})
        store.annotate({"id": saved["id"], "ai": {"state": "done"}, "run_id": None})
        self.assertEqual(AnalysisStore(self.tmp.name).overview()["analyses"][0]["review"]["verdict"], "false_alarm")
        self.assertIsNone(store.review({"id": saved["id"], "verdict": None, "note": ""})["review"])
        for request in ({"id": saved["id"], "verdict": "maybe", "note": ""}, {"id": saved["id"], "verdict": "checking"},
                        {"id": saved["id"], "verdict": "checking", "note": 5},
                        {"id": saved["id"], "verdict": "checking", "note": "x" * 501}, [saved["id"]]):
            with self.assertRaises(InputRejected, msg=str(request)):
                store.review(request)
        with self.assertRaises(KeyError):
            store.review({"id": "an-0000000000000000", "verdict": "checking", "note": ""})
        with self.assertRaises(InputRejected):  # the page cannot set a review while saving
            store.save(analysis(review={"verdict": "confirmed", "note": "", "at": "2026-01-01"}))
        # A file written before reviews existed still loads, without one.
        path = Path(self.tmp.name) / FILE
        data = json.loads(path.read_text())
        for item in data["analyses"]:
            item.pop("review")
        path.write_text(json.dumps(data))
        old = AnalysisStore(self.tmp.name)
        self.assertFalse(old.rejected_on_load)
        self.assertIsNone(old.overview()["analyses"][0]["review"])
        data["analyses"][0]["review"] = {"verdict": "confirmed", "note": "", "at": "<script>"}
        path.write_text(json.dumps(data))
        self.assertTrue(AnalysisStore(self.tmp.name).rejected_on_load)

    def test_a_signature_is_kept_and_judged_analyses_form_the_library(self):
        store = AnalysisStore(self.tmp.name, clock=lambda: "2026-12-27T08:00:00Z")
        tokens = ["check:distribution_shift@temp_c", "mechanism:unit_change@temp_c"]
        signed = store.save(analysis(summary={**analysis()["summary"], "signature": tokens}))
        store.save(analysis(file="old.csv"))  # saved before signatures existed: never in the library
        unjudged = store.save(analysis(file="later.csv", summary={**analysis()["summary"], "signature": []}))
        self.assertEqual(store.get(signed["id"])["summary"]["signature"], tokens)
        self.assertEqual(store.library(), [])  # nothing judged yet
        store.review({"id": signed["id"], "verdict": "false_alarm", "note": "setpoint raised"})
        for item in store.overview()["analyses"]:
            if item["file"] == "old.csv":
                store.review({"id": item["id"], "verdict": "confirmed", "note": ""})
        self.assertEqual(store.library(), [{"id": signed["id"], "saved_at": "2026-12-27T08:00:00Z", "file": "unit_error.csv",
                                            "signature": tokens, "verdict": "false_alarm", "note": "setpoint raised"}])
        self.assertEqual(AnalysisStore(self.tmp.name).library(), store.library())
        self.assertNotIn(unjudged["id"], [item["id"] for item in store.library()])
        for bad in ("check:a@b", ["check:a@b", "check:a@b"], ["<script>"], [5]):
            with self.assertRaises(InputRejected, msg=str(bad)):
                store.save(analysis(summary={**analysis()["summary"], "signature": bad}))

    def test_the_sensor_the_twin_singled_out_is_kept_and_must_be_a_column(self):
        store = AnalysisStore(self.tmp.name)
        summary = analysis()["summary"]
        name = summary["columns"][0]["name"]
        saved = store.save(analysis(summary={**summary, "twin": name}))
        self.assertEqual(store.get(saved["id"])["summary"]["twin"], name)
        self.assertNotIn("twin", store.get(store.save(analysis(file="b.csv"))["id"])["summary"])
        for bad in ("no_such_column", None, 5, [name]):
            with self.assertRaises(InputRejected, msg=str(bad)):
                store.save(analysis(summary={**summary, "twin": bad}))

    def test_the_sensors_only_their_context_profile_or_the_group_shows_apart_are_kept_and_must_be_columns(self):
        store = AnalysisStore(self.tmp.name)
        summary = analysis()["summary"]
        name = summary["columns"][0]["name"]
        for key in ("context", "unfit"):
            saved = store.save(analysis(summary={**summary, key: [name]}))
            self.assertEqual(store.get(saved["id"])["summary"][key], [name])
            for bad in ([], name, None, [name, name], ["no_such_column"], [5], [[name]]):
                with self.assertRaises(InputRejected, msg=key + str(bad)):
                    store.save(analysis(summary={**summary, key: bad}))

    def test_every_optional_key_the_page_adds_is_one_the_store_keeps(self):
        # A key the page writes and the store refuses would leave the analysis out of the history.
        page = (Path(__file__).parent / "sensor.js").read_text(encoding="utf-8")
        name = analysis()["summary"]["columns"][0]["name"]
        value = {"twin": name, "context": [name], "unfit": [name], "mismatch": True}
        written = set(re.findall(r"result\.summary\.([a-z]+)=", page))
        self.assertEqual(written, set(value))
        store = AnalysisStore(self.tmp.name)
        saved = store.save(analysis(summary={**analysis()["summary"], "state": "inconsistent", **value}))
        self.assertEqual({key: store.get(saved["id"])["summary"][key] for key in value}, value)

    def test_oldest_drop_out_at_the_limit(self):
        store = AnalysisStore(self.tmp.name, limit=3)
        ids = [store.save(analysis(file="f%d.csv" % i))["id"] for i in range(5)]
        self.assertEqual([item["id"] for item in store.overview()["analyses"]], ids[:1:-1])

    def test_a_column_may_carry_its_shift_from_the_reference_and_its_change_point(self):
        store = AnalysisStore(self.tmp.name)
        summary = analysis()["summary"]
        column = {"name": "t", "mean": 1.0, "status": "ok", "shift": -0.4, "change": 120}
        saved = store.save(analysis(summary={**summary, "columns": [column, {**column, "name": "u", "shift": None, "change": None}]}))
        self.assertEqual(store.get(saved["id"])["summary"]["columns"],
                         [column, {**column, "name": "u", "shift": None, "change": None}])
        for bad in ({**column, "shift": "1"}, {**column, "shift": 2e6}, {**column, "shift": float("inf")}, {**column, "change": 0},
                    {**column, "change": 1.5}, {**column, "change": True}, {**column, "change": 10_000_001}, {**column, "other": 1}):
            with self.assertRaises(InputRejected, msg=bad):
                store.save(analysis(summary={**summary, "columns": [bad]}))

    def test_optional_problem_count_and_structure_mismatch(self):
        # Final round: the history tells "only changes to review" and "no column in common" apart. Both keys are optional
        # so analyses saved before them still load and save unchanged.
        store = AnalysisStore(self.tmp.name)
        summary = analysis()["summary"]
        plain = store.save(analysis())
        self.assertNotIn("problems", store.get(plain["id"])["summary"])
        changes = store.save(analysis(summary={**summary, "problems": 0}))
        self.assertEqual(store.get(changes["id"])["summary"]["problems"], 0)
        mismatch = store.save(analysis(summary={**summary, "problems": 2, "mismatch": True}))
        self.assertEqual([store.get(mismatch["id"])["summary"][k] for k in ("problems", "mismatch")], [2, True])
        for bad in ({**summary, "problems": 3}, {**summary, "problems": -1}, {**summary, "problems": True},
                    {**summary, "problems": "1"}, {**summary, "mismatch": False}, {**summary, "mismatch": 1},
                    {**summary, "state": "consistent", "mismatch": True}, {**summary, "other": 1}):
            with self.assertRaises(InputRejected, msg=str(bad)):
                store.save(analysis(summary=bad))

    def test_refusals(self):
        store = AnalysisStore(self.tmp.name)
        summary = analysis()["summary"]
        bad = [
            "not an object", analysis(extra=1), analysis(references=[]), analysis(references=["a"] * 6), analysis(references=[3]),
            analysis(file="  "), analysis(as_of="yesterday <b>"), analysis(as_of=5), analysis(view=[]),
            analysis(ai="text"), analysis(ai={"x": "y" * 30_000}), analysis(run_id="run-1"),
            analysis(summary=None), analysis(summary={**summary, "state": "great"}), analysis(summary={**summary, "findings": -1}),
            analysis(summary={**summary, "records": True}), analysis(summary={**summary, "columns": {}}),
            analysis(summary={**summary, "columns": [{"name": "x", "mean": 1, "status": "odd"}]}),
            analysis(summary={**summary, "columns": [{"name": "x", "mean": float("nan"), "status": "ok"}]}),
            analysis(summary={**summary, "columns": [{"name": "x", "mean": "1", "status": "ok"}]}),
            analysis(view={"blob": "x" * (MAX_RECORD_BYTES + 30_000)}),
        ]
        for request in bad:
            with self.assertRaises(InputRejected, msg=str(request)[:80]):
                store.save(request)
        with self.assertRaises(InputRejected):
            store.annotate({"id": "x"})
        self.assertEqual(store.overview()["analyses"], [])

    def test_unreadable_file_is_moved_aside(self):
        path = Path(self.tmp.name) / FILE
        for content in ("{", json.dumps({"format_version": "1", "analyses": [{"id": "an-1"}]})):
            path.write_text(content)
            store = AnalysisStore(self.tmp.name)
            self.assertTrue(store.rejected_on_load)
            self.assertTrue((Path(self.tmp.name) / REJECTED).exists())
            self.assertFalse(path.exists())


class AnalysisHttpTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.server = make_server(Workbench(self.tmp.name, "/missing"), "history-token")
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def call(self, path, body=None, token="history-token"):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        headers = {"Authorization": "Bearer " + token}
        if body is not None:
            headers["Content-Type"] = "application/json"
        connection.request("POST" if body is not None else "GET", path,
                           body=None if body is None else json.dumps(body).encode(), headers=headers)
        response = connection.getresponse()
        status, payload = response.status, response.read()
        connection.close()
        return status, json.loads(payload) if payload.startswith((b"{", b"[")) else None

    def test_saved_analyses_over_http(self):
        self.assertEqual(self.call("/api/analyses", token="wrong")[0], 403)
        self.assertEqual(self.call("/api/analyses")[1]["analyses"], [])
        status, saved = self.call("/api/analyses/save", analysis())
        self.assertEqual(status, 200)
        self.assertEqual(self.call("/api/analyses/" + saved["id"])[1]["view"], {"comparison": {"findings": []}})
        self.assertEqual(self.call("/api/analyses/an-0000000000000000")[0], 404)
        self.assertEqual(self.call("/api/analyses/annotate", {"id": saved["id"], "ai": {"state": "done"}, "run_id": None})[0], 200)
        status, reviewed = self.call("/api/analyses/review", {"id": saved["id"], "verdict": "confirmed", "note": "Valve stuck"})
        self.assertEqual((status, reviewed["review"]["verdict"]), (200, "confirmed"))
        self.assertEqual(self.call("/api/analyses")[1]["analyses"][0]["review"]["note"], "Valve stuck")
        self.assertEqual(self.call("/api/analyses/review", {"id": saved["id"], "verdict": "x", "note": ""})[0], 422)
        self.assertEqual(self.call("/api/analyses/review", {"id": "an-0000000000000000", "verdict": None, "note": ""})[0], 404)
        self.assertEqual(self.call("/api/analyses/save", analysis(summary=None))[0], 422)
        # The projection of the page's distances: computed by the engine, nothing stored.
        series = {"temp_c": [0.1, 0.4, 0.7, 1.0, 1.25], "flow_lpm": [0.0, 0.1]}
        status, projection = self.call("/api/analyses/forecast", {"series": series})
        self.assertEqual((status, projection), (200, json.loads(json.dumps(project_all(series)))))
        self.assertEqual(self.call("/api/analyses/forecast", {"series": series, "limit": 3})[1]["limit"], 3)
        self.assertEqual(self.call("/api/analyses/forecast", {"series": {"t": ["x"]}})[0], 422)
        self.assertEqual(self.call("/api/analyses/forecast", {})[0], 422)
        self.assertEqual(self.call("/api/analyses/forecast", [1])[0], 400)
        self.assertEqual(len(self.call("/api/analyses")[1]["analyses"]), 1)
        self.assertEqual(self.call("/api/analyses/save", [1])[0], 400)
        self.assertEqual(self.call("/api/analyses/remove", {"id": saved["id"]})[1], {"removed": saved["id"]})
        self.assertEqual(self.call("/api/analyses/remove", {"id": saved["id"]})[0], 404)
        self.assertEqual(self.call("/saved")[0], 200)
        # every change above left one entry in the sealed record book; refused or failed changes left none
        self.assertEqual(self.call("/api/ledger", token="wrong")[0], 403)
        status, book = self.call("/api/ledger")
        self.assertEqual((status, book["intact"], book["entries"], book["missing"]), (200, True, 4, []))
        self.assertEqual([e["kind"] for e in book["recent"]], ["removed", "reviewed", "annotated", "saved"])

    def test_convert_turns_a_turkish_csv_into_engine_csv(self):
        source = "zaman;sıcaklık\n2026-01-01T00:00:00;21,5\n".encode("cp1254")
        status, table = self.call("/api/convert", {"data_b64": base64.b64encode(source).decode()})
        self.assertEqual(status, 200)
        self.assertEqual(base64.b64decode(table["csv_b64"]).decode(), "zaman,sıcaklık\n2026-01-01T00:00:00,21.5\n")
        self.assertEqual((table["delimiter"], table["encoding"], table["decimal_comma"]), (";", "cp1254", ["sıcaklık"]))
        self.assertEqual(self.call("/api/convert", {"data_b64": base64.b64encode(b"\xd0\xcf\x11\xe0").decode()})[0], 422)
        # A damaged workbook (here a bad CRC) is refused with the message; it once dropped the connection unanswered.
        status, refused = self.call("/api/convert", {"data_b64": base64.b64encode(damaged_workbook()).decode()})
        self.assertEqual((status, refused), (422, {"error": "INPUT_REJECTED", "message": "The file is not a valid .xlsx workbook"}))
        self.assertEqual(self.call("/api/convert", {"data_b64": "%%%"})[0], 422)
        self.assertEqual(self.call("/api/convert", {"data": "x"})[0], 400)


class StartLinkTests(unittest.TestCase):
    def test_token_rides_in_the_fragment_only(self):
        link = start_link(8765, "abc_DEF-123")
        self.assertEqual(link, "http://127.0.0.1:8765/analyze#access=abc_DEF-123")
        self.assertNotIn("?", link)
