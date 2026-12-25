# SPDX-License-Identifier: Apache-2.0
"""The sealed record book: chain, seals, tampering found, bounded size, rejected files and the workbench routes."""
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_store as L  # noqa: E402

A, B, C = "an-" + "a" * 16, "an-" + "b" * 16, "an-" + "c" * 16


def clock():
    clock.n += 1
    return "2026-12-24T10:%02d:00+00:00" % clock.n


clock.n = 0


def item(ident, note="x"):
    return {"id": ident, "saved_at": "2026-12-24T10:00:00+00:00", "file": "f.csv", "view": {"v": [1.5, 2, None]},
            "note": note, "ü": "ş"}


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def book(self, **kw):
        return L.LedgerStore(self.path, clock=clock, **kw)

    def test_digest_is_canonical(self):
        self.assertEqual(L.digest({"b": 1, "a": [1.5, "ş"]}), L.digest({"a": [1.5, "ş"], "b": 1}))
        self.assertEqual(L.canonical({"b": 1, "a": "ş"}), '{"a":"ş","b":1}'.encode("utf-8"))
        with self.assertRaises(ValueError):
            L.digest({"x": float("nan")})

    def test_chain_and_seals(self):
        book = self.book()
        self.assertTrue(book.created)
        self.assertEqual(book.head(), L.ZERO)
        first = book.append("saved", A, item(A))
        self.assertEqual((first["seq"], first["prev"], first["digest"]), (1, L.ZERO, L.digest(item(A))))
        second = book.append("reviewed", A, item(A, "y"))
        self.assertEqual(second["prev"], first["hash"])
        self.assertEqual(book.head(), second["hash"])
        self.assertEqual(book.seal_of(A)["hash"], second["hash"])
        self.assertIsNone(book.seal_of(B))
        result = book.verify([item(A, "y")])
        self.assertTrue(result["intact"])
        self.assertEqual(result["analyses"][0]["state"], "sealed")
        self.assertEqual(result["counts"], {"sealed": 1, "changed": 0, "unsealed": 0})
        self.assertEqual([r["seq"] for r in result["recent"]], [2, 1])
        with self.assertRaises(ValueError):
            book.append("edited", A, item(A))
        mode = stat.S_IMODE(os.stat(self.path / L.FILE).st_mode)
        self.assertEqual(mode, 0o600)

    def test_an_analysis_changed_outside_the_page_is_named(self):
        book = self.book()
        book.append("saved", A, item(A))
        book.append("saved", B, item(B))
        result = book.verify([item(A, "edited by hand"), item(B), item(C)])
        states = {r["id"]: r["state"] for r in result["analyses"]}
        self.assertEqual(states, {A: "changed", B: "sealed", C: "unsealed"})
        self.assertTrue(result["intact"], "the chain itself is whole; the analysis is what changed")

    def test_a_broken_chain_names_the_first_bad_entry_and_stops_trusting_the_rest(self):
        book = self.book()
        book.append("saved", A, item(A))
        book.append("saved", B, item(B))
        book.append("reviewed", B, item(B, "y"))
        data = json.loads((self.path / L.FILE).read_text())
        data["entries"][1]["digest"] = L.digest(item(B, "forged"))
        (self.path / L.FILE).write_text(json.dumps(data))
        result = self.book().verify([item(A), item(B, "y")])
        self.assertFalse(result["intact"])
        self.assertEqual(result["broken_at"], 2)
        self.assertEqual({r["id"]: r["state"] for r in result["analyses"]}, {A: "sealed", B: "unsealed"})
        # an entry taken out also breaks the chain
        data = json.loads((self.path / L.FILE).read_text())
        del data["entries"][0]
        (self.path / L.FILE).write_text(json.dumps(data))
        self.assertEqual(self.book().verify([])["broken_at"], 2)

    def test_a_rehashed_entry_with_a_wrong_number_is_caught(self):
        book = self.book()
        book.append("saved", A, item(A))
        book.append("saved", B, item(B))
        data = json.loads((self.path / L.FILE).read_text())
        entry = data["entries"][1]
        entry["seq"] = 5
        entry["hash"] = L.entry_hash(entry)
        (self.path / L.FILE).write_text(json.dumps(data))
        self.assertEqual(self.book().verify([])["broken_at"], 5)

    def test_missing_removed_and_dropped(self):
        book = self.book()
        for ident in (A, B, C):
            book.append("saved", ident, item(ident))
        book.append("removed", B, None)
        book.append("dropped", C, None)
        result = book.verify([])
        self.assertEqual(result["missing"], [A])
        self.assertEqual(result["analyses"], [])

    def test_existing_analyses_are_sealed_once_when_the_book_is_new(self):
        book = self.book()
        book.seal_existing([item(A), item(B)])
        self.assertEqual([e["kind"] for e in book.entries], ["existing", "existing"])
        book.seal_existing([item(C)])
        self.assertEqual(len(book.entries), 2, "only a new book seals what was there")
        again = self.book()
        self.assertFalse(again.created)
        again.seal_existing([item(C)])
        self.assertEqual(len(again.entries), 2)

    def test_the_oldest_entries_leave_with_an_anchor_and_the_chain_still_verifies(self):
        book = self.book(limit=3)
        hashes = [book.append("saved", A, item(A, str(i)))["hash"] for i in range(5)]
        self.assertEqual(len(book.entries), 3)
        self.assertEqual(book.anchor, hashes[1])
        result = self.book(limit=3).verify([item(A, "4")])
        self.assertTrue(result["intact"])
        self.assertEqual((result["first_seq"], result["entries"], result["head"]), (3, 3, hashes[4]))

    def test_a_book_that_does_not_parse_is_moved_aside_and_a_new_one_says_so(self):
        for broken in ("{not json", json.dumps({"format_version": "1", "anchor": L.ZERO, "entries": [{"seq": 1}]}),
                       json.dumps({"format_version": "2", "anchor": L.ZERO, "entries": []})):
            (self.path / L.FILE).write_text(broken)
            book = self.book()
            self.assertTrue(book.rejected_on_load)
            self.assertTrue((self.path / L.REJECTED).exists())
            self.assertEqual([e["kind"] for e in book.entries], ["restarted"])
            self.assertTrue(book.verify([])["rejected_on_load"])
            (self.path / L.FILE).unlink()
        big = self.path / L.FILE
        big.write_text(" " * (L.MAX_FILE_BYTES + 1))
        self.assertTrue(self.book().rejected_on_load)
        self.assertEqual(self.book().verify([])["first_seq"], 1)

    def test_an_empty_book_verifies(self):
        result = self.book().verify([item(A)])
        self.assertEqual((result["intact"], result["entries"], result["head"], result["first_seq"]), (True, 0, L.ZERO, None))
        self.assertEqual(result["analyses"][0]["state"], "unsealed")


class WorkbenchLedgerTests(unittest.TestCase):
    """The page's changes to saved analyses each leave one entry, and hand edits to analyses.json are found."""

    def setUp(self):
        import workbench
        self.dir = tempfile.TemporaryDirectory()
        self.workbench = workbench.Workbench(self.dir.name, self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def request(self, **extra):
        return {"file": "new.csv", "references": ["ref.csv"], "as_of": None, "run_id": None,
                "summary": {"state": "inconsistent", "findings": 1, "records": 400,
                            "columns": [{"name": "temp_c", "mean": 20.5, "status": "changed"}]},
                "view": {"comparison": {"records": 400}}, **extra}

    def test_every_change_appends_one_entry(self):
        wb = self.workbench
        saved = wb.change_analysis("save", self.request())
        wb.change_analysis("review", {"id": saved["id"], "verdict": "confirmed", "note": "checked"})
        wb.change_analysis("annotate", {"id": saved["id"], "ai": {"text": "comment"}, "run_id": None})
        other = wb.change_analysis("save", self.request())
        wb.change_analysis("remove", {"id": other["id"]})
        self.assertEqual([e["kind"] for e in wb.ledger.entries], ["saved", "reviewed", "annotated", "saved", "removed"])
        result = wb.ledger.verify(wb.analyses.stored())
        self.assertTrue(result["intact"])
        self.assertEqual(result["counts"], {"sealed": 1, "changed": 0, "unsealed": 0})
        self.assertEqual(result["missing"], [])
        with self.assertRaises(KeyError):
            wb.change_analysis("remove", {"id": other["id"]})
        self.assertEqual(len(wb.ledger.entries), 5, "a failed change leaves no entry")

    def test_the_oldest_analysis_dropping_out_is_recorded(self):
        wb = self.workbench
        wb.analyses.limit = 2
        ids = [wb.change_analysis("save", self.request())["id"] for _ in range(3)]
        kinds = [(e["kind"], e["subject"]) for e in wb.ledger.entries]
        self.assertEqual(kinds[-2:], [("dropped", ids[0]), ("saved", ids[2])])
        self.assertEqual(wb.ledger.verify(wb.analyses.stored())["missing"], [])

    def test_a_hand_edit_of_the_saved_file_is_found_after_a_restart(self):
        import workbench
        saved = self.workbench.change_analysis("save", self.request())
        path = Path(self.dir.name) / "analyses.json"
        data = json.loads(path.read_text())
        data["analyses"][0]["file"] = "other.csv"
        path.write_text(json.dumps(data))
        again = workbench.Workbench(self.dir.name, self.dir.name)
        result = again.ledger.verify(again.analyses.stored())
        self.assertEqual([(r["id"], r["state"]) for r in result["analyses"]], [(saved["id"], "changed")])
        self.assertEqual(len(again.ledger.entries), 1, "a restart adds no entry")

    def test_analyses_saved_before_the_book_existed_are_sealed_as_existing(self):
        import workbench
        saved = self.workbench.analyses.save(self.request())
        self.assertFalse((Path(self.dir.name) / L.FILE).exists(), "an empty new book writes nothing")
        again = workbench.Workbench(self.dir.name, self.dir.name)
        self.assertEqual([(e["kind"], e["subject"]) for e in again.ledger.entries], [("existing", saved["id"])])
        self.assertEqual(again.ledger.verify(again.analyses.stored())["counts"]["sealed"], 1)


if __name__ == "__main__":
    unittest.main()
