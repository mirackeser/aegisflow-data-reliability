# SPDX-License-Identifier: Apache-2.0
"""Saved sensor analyses for the history page: atomic owner-only writes, bounded, newest first.

Each analysis the page finishes is saved with a short summary (file names, the verdict, one line per sensor column:
its mean and whether it changed) and the page's own view of the result (the engine's comparison, the candidate
explanations, the health matrix, downsampled series for the charts and, when they fit, the change point, relation, twin
and context evidence), so a past result can be reopened without the
original files. The raw files are never stored. The store keeps the newest ``MAX_ANALYSES``; older ones drop out.

A person can add their own verdict to a saved analysis afterwards (``review``): a real problem, a false alarm or still
being checked, with a short note and the time it was given. It is the person's judgement, kept next to the engine's
result and never mixed into it. Files written before this field existed still load (it is then absent, read as none).
``library`` gives the judged analyses with their signature, so a new result can be shown next to earlier verdicts on
similar findings (``aegisflow_dr.cases``); the verdicts are shown, never applied.

Everything here is the user's own result on their own computer. It is shown with ``textContent`` only and is never
followed as an instruction. A file that does not parse is moved aside, as the other stores do, and the store starts empty.
"""
import json
import math
import os
from pathlib import Path
import re
import secrets
from datetime import datetime, timezone
from threading import Lock

from aegisflow_dr.cases import valid_signature
from aegisflow_dr.pipeline import InputRejected

FILE, REJECTED, FORMAT = "analyses.json", "analyses.rejected.json", "1"
MAX_ANALYSES = 100
MAX_RECORD_BYTES = 700_000
MAX_AI_BYTES = 20_000
MAX_FILE_BYTES = MAX_ANALYSES * (MAX_RECORD_BYTES + MAX_AI_BYTES) + 100_000
MAX_NAME_CHARS, MAX_REFERENCES, MAX_COLUMNS = 80, 5, 40
STATES = ("consistent", "consistent_partial", "inconsistent")
STATUSES = ("ok", "changed", "skipped")
ANALYSIS_ID = re.compile(r"an-[0-9a-f]{16}")
RUN_ID = re.compile(r"run-[0-9a-f]{24}")
AS_OF = re.compile(r"[0-9T:.+\-Z ]{1,40}")
SUMMARY_KEYS = {"id", "saved_at", "file", "references", "as_of", "summary", "run_id", "has_ai"}
REVIEWS = ("confirmed", "false_alarm", "checking")
MAX_NOTE_CHARS = 500


def _name(value):
    """A display name: printable, without markup characters, at most 80 characters."""
    if type(value) is not str:
        raise InputRejected("A file name must be text")
    cleaned = "".join(c for c in value[:MAX_NAME_CHARS] if c.isprintable() and c not in "<>\"'\\/").strip()
    if not cleaned:
        raise InputRejected("A file name needs at least one visible character")
    return cleaned


def _number(value):
    if value is None:
        return None
    if type(value) not in (int, float) or not math.isfinite(value):
        raise InputRejected("A sensor mean must be a finite number or null")
    return value


def _summary(value):
    # ``problems`` (definite problems, the rest being changes to review), ``mismatch`` (no data column in common with
    # the reference) and ``signature`` (what the engine found, for finding earlier judged analyses, ``aegisflow_dr.cases``)
    # are optional: analyses saved before them lack them. So are ``twin``, the one sensor that only the sensor twin singled
    # out, ``context``, the sensors that only their context profile (hour, weekday, mode) shows apart, and ``unfit``, the
    # sensors that no longer fit together with none of them singled out: the history then shows a change to review.
    if type(value) is not dict or set(value) - {"problems", "mismatch", "signature", "twin", "context", "unfit"} != {"state", "findings", "records", "columns"}:
        raise InputRejected("The summary is malformed")
    if value["state"] not in STATES:
        raise InputRejected("Unknown analysis state")
    for key in ("findings", "records"):
        if type(value[key]) is not int or not 0 <= value[key] <= 10_000_000:
            raise InputRejected("The summary counts are malformed")
    if "problems" in value and (type(value["problems"]) is not int or not 0 <= value["problems"] <= value["findings"]):
        raise InputRejected("The summary counts are malformed")
    if "mismatch" in value and (value["mismatch"] is not True or value["state"] != "inconsistent"):
        raise InputRejected("The summary is malformed")
    columns = value["columns"]
    if type(columns) is not list or len(columns) > MAX_COLUMNS:
        raise InputRejected("The summary columns are malformed")
    out = []
    for column in columns:
        # ``shift`` (the file mean minus the reference mean, in reference standard deviations) and ``change`` (the record
        # where A20 found the level moving inside the file) are optional: analyses saved before them lack them.
        if (type(column) is not dict or set(column) - {"shift", "change"} != {"name", "mean", "status"}
                or column["status"] not in STATUSES):
            raise InputRejected("A summary column is malformed")
        item = {"name": _name(column["name"]), "mean": _number(column["mean"]), "status": column["status"]}
        if "shift" in column:
            item["shift"] = _number(column["shift"])
            if item["shift"] is not None and abs(item["shift"]) > 1e6:
                raise InputRejected("A sensor shift is out of range")
        if "change" in column:
            if column["change"] is not None and (type(column["change"]) is not int or not 1 <= column["change"] <= 10_000_000):
                raise InputRejected("A change record is malformed")
            item["change"] = column["change"]
        out.append(item)
    summary = {"state": value["state"], "findings": value["findings"], "records": value["records"], "columns": out}
    if "signature" in value and not valid_signature(value["signature"]):
        raise InputRejected("The summary signature is malformed")
    if "twin" in value and value["twin"] not in [item["name"] for item in out]:
        raise InputRejected("The summary names an unknown sensor")
    for key in ("context", "unfit"):
        if key not in value:
            continue
        names = value[key]
        if (type(names) is not list or not names or not all(type(n) is str for n in names) or len(set(names)) != len(names)
                or not set(names) <= {item["name"] for item in out}):
            raise InputRejected("The summary names an unknown sensor")
    for key in ("problems", "mismatch", "signature", "twin", "context", "unfit"):
        if key in value:
            summary[key] = value[key]
    return summary


def _run_id(value):
    if value is not None and (type(value) is not str or not RUN_ID.fullmatch(value)):
        raise InputRejected("The agent run id is malformed")
    return value


def _review(value):
    """The person's verdict on an analysis, or None. Its time is set by the store, not taken from the page."""
    if value is None:
        return None
    if type(value) is not dict or set(value) != {"verdict", "note", "at"} or value["verdict"] not in REVIEWS \
            or type(value["note"]) is not str or type(value["at"]) is not str or not AS_OF.fullmatch(value["at"]):
        raise InputRejected("The review is malformed")
    return {"verdict": value["verdict"], "note": _note(value["note"]), "at": value["at"]}


def _note(value):
    if type(value) is not str:
        raise InputRejected("The note must be text")
    cleaned = " ".join("".join(c if c.isprintable() else " " for c in value if c not in "<>").split())
    if len(cleaned) > MAX_NOTE_CHARS:
        raise InputRejected("The note is longer than %d characters" % MAX_NOTE_CHARS)
    return cleaned


def _size(value):
    return len(json.dumps(value, separators=(",", ":")).encode())


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _public(item):
    return {"id": item["id"], "saved_at": item["saved_at"], "file": item["file"], "references": item["references"],
            "as_of": item["as_of"], "summary": item["summary"], "run_id": item["run_id"], "has_ai": item["ai"] is not None,
            "review": item["review"]}


class AnalysisStore:
    def __init__(self, directory, *, clock=_now, limit=MAX_ANALYSES):
        self.path = Path(directory) / FILE
        self.clock, self.limit, self.lock = clock, limit, Lock()
        self.rejected_on_load, self.items = False, []  # oldest first
        if self.path.exists():
            try:
                if self.path.stat().st_size > MAX_FILE_BYTES:
                    raise ValueError("Analysis file too large")
                self.items = self._parse(json.loads(self.path.read_text("utf-8")))
            except (InputRejected, ValueError, TypeError, KeyError, OSError, RecursionError):
                os.replace(self.path, self.path.with_name(REJECTED))
                self.rejected_on_load, self.items = True, []

    def _parse(self, data):
        if type(data) is not dict or set(data) != {"format_version", "analyses"} or data["format_version"] != FORMAT \
                or type(data["analyses"]) is not list or len(data["analyses"]) > self.limit:
            raise ValueError("Analysis file is malformed")
        items = []
        for item in data["analyses"]:
            if type(item) is not dict or set(item) - {"review"} != SUMMARY_KEYS - {"has_ai"} | {"view", "ai"} \
                    or not ANALYSIS_ID.fullmatch(str(item["id"])) or type(item["saved_at"]) is not str \
                    or type(item["view"]) is not dict or item["ai"] is not None and type(item["ai"]) is not dict:
                raise ValueError("Analysis file is malformed")
            items.append(self._clean(item, item["id"], item["saved_at"]))
        return items

    @staticmethod
    def _clean(request, analysis_id, saved_at):
        if type(request) is not dict:
            raise InputRejected("An analysis must be an object")
        references = request.get("references")
        if type(references) is not list or not 1 <= len(references) <= MAX_REFERENCES:
            raise InputRejected("An analysis needs 1 to %d reference names" % MAX_REFERENCES)
        as_of = request.get("as_of")
        if as_of is not None and (type(as_of) is not str or not AS_OF.fullmatch(as_of)):
            raise InputRejected("The as-of time is malformed")
        view = request.get("view")
        if type(view) is not dict:
            raise InputRejected("The analysis view must be an object")
        ai = request.get("ai")
        if ai is not None and (type(ai) is not dict or _size(ai) > MAX_AI_BYTES):
            raise InputRejected("The model comment is malformed or too large")
        item = {"id": analysis_id, "saved_at": saved_at, "file": _name(request.get("file")),
                "references": [_name(r) for r in references], "as_of": as_of, "summary": _summary(request.get("summary")),
                "run_id": _run_id(request.get("run_id")), "view": view, "ai": ai,
                "review": _review(request.get("review"))}
        if _size(item) > MAX_RECORD_BYTES + MAX_AI_BYTES:
            raise InputRejected("The analysis is too large to save")
        return item

    def _save(self, items):
        temporary = self.path.with_suffix(".next")
        descriptor = os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump({"format_version": FORMAT, "analyses": items}, stream, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.path)

    def _index(self, analysis_id):
        for index, item in enumerate(self.items):
            if item["id"] == analysis_id:
                return index
        raise KeyError(analysis_id)

    def overview(self):
        with self.lock:
            return {"analyses": [_public(item) for item in reversed(self.items)], "limit": self.limit,
                    "rejected_on_load": self.rejected_on_load}

    def stored(self):
        """The analyses exactly as kept (oldest first), for the sealed record book (``ledger_store``)."""
        with self.lock:
            return [dict(item) for item in self.items]

    def library(self):
        """The analyses a person judged that carry a signature, for ``aegisflow_dr.cases.recall``."""
        with self.lock:
            return [{"id": item["id"], "saved_at": item["saved_at"], "file": item["file"],
                     "signature": item["summary"]["signature"], "verdict": item["review"]["verdict"],
                     "note": item["review"]["note"]}
                    for item in self.items if item["review"] and "signature" in item["summary"]]

    def get(self, analysis_id):
        with self.lock:
            item = self.items[self._index(analysis_id)]
            return {**_public(item), "view": item["view"], "ai": item["ai"]}

    def save(self, request):
        if type(request) is not dict or not set(request) <= {"file", "references", "as_of", "summary", "run_id", "view", "ai"}:
            raise InputRejected("Unexpected analysis fields")
        item = self._clean(request, "an-" + secrets.token_hex(8), self.clock())
        with self.lock:
            items = (self.items + [item])[-self.limit:]
            self._save(items)
            self.items = items
        return _public(item)

    def annotate(self, request):
        """Attach the model comment (and its agent run) to a saved analysis once the run has answered."""
        if type(request) is not dict or set(request) != {"id", "ai", "run_id"}:
            raise InputRejected("An annotation needs id, ai and run_id")
        with self.lock:
            index = self._index(request["id"])
            item = self._clean({**self.items[index], "ai": request["ai"], "run_id": request["run_id"]},
                               self.items[index]["id"], self.items[index]["saved_at"])
            items = self.items[:index] + [item] + self.items[index + 1:]
            self._save(items)
            self.items = items
        return _public(item)

    def review(self, request):
        """Record (or, with verdict null, clear) the person's own verdict and note on a saved analysis."""
        if type(request) is not dict or set(request) != {"id", "verdict", "note"}:
            raise InputRejected("A review needs id, verdict and note")
        verdict = request["verdict"]
        if verdict is not None and verdict not in REVIEWS:
            raise InputRejected("The verdict must be one of: %s" % ", ".join(REVIEWS))
        note = _note(request["note"])
        review = None if verdict is None else {"verdict": verdict, "note": note, "at": self.clock()}
        with self.lock:
            index = self._index(request["id"])
            item = {**self.items[index], "review": review}
            items = self.items[:index] + [item] + self.items[index + 1:]
            self._save(items)
            self.items = items
        return _public(item)

    def remove(self, analysis_id):
        with self.lock:
            index = self._index(analysis_id)
            items = self.items[:index] + self.items[index + 1:]
            self._save(items)
            self.items = items
