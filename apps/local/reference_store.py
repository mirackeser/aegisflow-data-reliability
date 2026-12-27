# SPDX-License-Identifier: Apache-2.0
"""A small library of named reference sets for the analysis page: save the trusted files once, reuse them later.

A set is one to five reference files, kept as the engine CSV the page converted them to, in ``references.json`` in the
state directory (atomic owner-only writes). Unlike saved analyses, the files themselves are stored here: that is the
point of the library. They are the user's own files on their own computer and never leave it. At most
``MAX_SETS`` sets are kept; saving under an existing name replaces that set, except for a proposed update (``keep``),
which must take a new name so the set it came from stays as it was. A file that does not parse is moved aside
and the library starts empty, as the other stores do.
"""
import base64
import binascii
import json
import os
from pathlib import Path
from threading import Lock
from datetime import datetime, timezone

from aegisflow_dr.pipeline import InputRejected

FILE, REJECTED, FORMAT = "references.json", "references.rejected.json", "1"
MAX_SETS, MAX_FILES, MAX_FILE_BYTES, MAX_NAME_CHARS = 10, 5, 5_000_000, 80
MAX_STORE_BYTES = MAX_SETS * MAX_FILES * (MAX_FILE_BYTES * 4 // 3 + 200) + 10_000


def _name(value, what="name"):
    if type(value) is not str:
        raise InputRejected("The %s must be text" % what)
    cleaned = "".join(c for c in value[:MAX_NAME_CHARS] if c.isprintable() and c not in "<>\"'\\/").strip()
    if not cleaned:
        raise InputRejected("The %s needs at least one visible character" % what)
    return cleaned


def _file(item):
    if type(item) is not dict or set(item) != {"name", "csv_b64"}:
        raise InputRejected("A reference file needs name and csv_b64")
    if type(item["csv_b64"]) is not str:
        raise InputRejected("File content must be a base64 string")
    try:
        data = base64.b64decode(item["csv_b64"], validate=True)
    except (binascii.Error, ValueError) as error:
        raise InputRejected("File content is not valid base64") from error
    if not 1 <= len(data) <= MAX_FILE_BYTES:
        raise InputRejected("Each reference file must be 1 byte to 5 MB")
    return {"name": _name(item["name"], "file name"), "csv_b64": item["csv_b64"], "bytes": len(data)}


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _public(name, item):
    return {"name": name, "saved_at": item["saved_at"], "files": [{"name": f["name"], "bytes": f["bytes"]} for f in item["files"]]}


class ReferenceStore:
    def __init__(self, directory, *, clock=_now):
        self.path = Path(directory) / FILE
        self.clock, self.lock = clock, Lock()
        self.rejected_on_load, self.items = False, {}
        if self.path.exists():
            try:
                if self.path.stat().st_size > MAX_STORE_BYTES:
                    raise ValueError("Reference library too large")
                self.items = self._parse(json.loads(self.path.read_text("utf-8")))
            except (InputRejected, ValueError, TypeError, KeyError, OSError, RecursionError):
                os.replace(self.path, self.path.with_name(REJECTED))
                self.rejected_on_load, self.items = True, {}

    @staticmethod
    def _parse(data):
        if type(data) is not dict or set(data) != {"format_version", "sets"} or data["format_version"] != FORMAT \
                or type(data["sets"]) is not dict or len(data["sets"]) > MAX_SETS:
            raise ValueError("Reference library is malformed")
        items = {}
        for name, item in data["sets"].items():
            if type(item) is not dict or set(item) != {"saved_at", "files"} or type(item["saved_at"]) is not str \
                    or type(item["files"]) is not list or not 1 <= len(item["files"]) <= MAX_FILES:
                raise ValueError("Reference library is malformed")
            items[_name(name)] = {"saved_at": item["saved_at"],
                                  "files": [_file(f) for f in item["files"]]}
        return items

    def _save(self, items):
        temporary = self.path.with_suffix(".next")
        descriptor = os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stored = {name: {"saved_at": item["saved_at"],
                             "files": [{"name": f["name"], "csv_b64": f["csv_b64"]} for f in item["files"]]}
                      for name, item in items.items()}
            json.dump({"format_version": FORMAT, "sets": stored}, stream, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.path)

    def overview(self):
        with self.lock:
            ordered = sorted(self.items.items(), key=lambda pair: pair[1]["saved_at"], reverse=True)
            return {"sets": [_public(name, item) for name, item in ordered], "limit": MAX_SETS,
                    "rejected_on_load": self.rejected_on_load}

    def get(self, name):
        with self.lock:
            item = self.items[name]
            return {**_public(name, item), "files": [{"name": f["name"], "csv_b64": f["csv_b64"]} for f in item["files"]]}

    def save(self, request):
        """Save a set. With ``"keep": true`` (a proposed update, ``aegisflow_dr.adaptive``) an existing set of that name
        is never replaced: the request is refused instead."""
        if type(request) is not dict or set(request) - {"keep"} != {"name", "files"} \
                or type(request.get("keep", False)) is not bool:
            raise InputRejected("A reference set needs name and files")
        name = _name(request["name"])
        if type(request["files"]) is not list or not 1 <= len(request["files"]) <= MAX_FILES:
            raise InputRejected("A reference set holds 1 to %d files" % MAX_FILES)
        item = {"saved_at": self.clock(), "files": [_file(f) for f in request["files"]]}
        with self.lock:
            if request.get("keep") and name in self.items:
                raise InputRejected("A reference set with this name exists; choose another name")
            if name not in self.items and len(self.items) >= MAX_SETS:
                raise InputRejected("The library holds at most %d reference sets; delete one first" % MAX_SETS)
            items = {**self.items, name: item}
            self._save(items)
            self.items = items
        return _public(name, item)

    def remove(self, name):
        with self.lock:
            if name not in self.items:
                raise KeyError(name)
            items = {key: value for key, value in self.items.items() if key != name}
            self._save(items)
            self.items = items
