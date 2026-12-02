# SPDX-License-Identifier: Apache-2.0
"""Watch one folder for new sensor files and hand them, one at a time, to the analysis page.

The person names a folder on this computer and a saved reference set. Files already in the folder at that moment are
not analysed: only files that arrive afterwards. A file is offered once it has stopped changing (the same size and
modification time in two scans, and not modified in the last ``SETTLE_SECONDS``), and is then marked as taken, so a
restart or a second tab does not analyse it twice. A file that later changes counts as a new file.

The scan is lazy: it runs when the page asks (``status``), so nothing works in the background while no page is open.
Only regular files directly in the folder are read (no subfolders, no symbolic links, no hidden or Office lock files),
with the extensions the analysis page accepts and at most the table reader's input size. The folder, the reference set
and the taken files are kept in ``watch.json`` in the state directory (owner-only, atomic writes); a file that does not
parse is moved aside and watching is off.
"""
import base64
import json
import os
from pathlib import Path
from threading import Lock
import time
from datetime import datetime, timezone

from aegisflow_dr.pipeline import InputRejected
from aegisflow_dr.tabular import MAX_INPUT_BYTES

FILE, REJECTED, FORMAT = "watch.json", "watch.rejected.json", "1"
EXTENSIONS = (".csv", ".tsv", ".txt", ".xlsx")
MAX_ENTRIES, MAX_PENDING, MAX_PATH_CHARS, SETTLE_SECONDS = 5000, 20, 1024, 2


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _key(name, size, mtime_ns):
    return "%s|%d|%d" % (name, size, mtime_ns)


def _eligible(name):
    return not name.startswith((".", "~$")) and name.lower().endswith(EXTENSIONS) and name.isprintable()


class FolderWatch:
    def __init__(self, directory, references, *, clock=time.time, stamp=_now):
        self.path = Path(directory) / FILE
        self.references, self.clock, self.stamp, self.lock = references, clock, stamp, Lock()
        self.config, self.previous, self.rejected_on_load = None, {}, False
        if self.path.exists():
            try:
                self.config = self._parse(json.loads(self.path.read_text("utf-8")))
            except (ValueError, TypeError, KeyError, OSError, RecursionError):
                os.replace(self.path, self.path.with_name(REJECTED))
                self.rejected_on_load, self.config = True, None

    @staticmethod
    def _parse(data):
        if type(data) is not dict or set(data) != {"format_version", "watch"} or data["format_version"] != FORMAT:
            raise ValueError("Watch file is malformed")
        watch = data["watch"]
        if watch is None:
            return None
        if type(watch) is not dict or set(watch) != {"folder", "reference_set", "started_at", "taken"} \
                or not all(type(watch[k]) is str for k in ("folder", "reference_set", "started_at")) \
                or type(watch["taken"]) is not list or len(watch["taken"]) > MAX_ENTRIES \
                or not all(type(k) is str for k in watch["taken"]):
            raise ValueError("Watch file is malformed")
        return {**watch, "taken": set(watch["taken"])}

    def _save(self):
        temporary = self.path.with_suffix(".next")
        descriptor = os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            watch = None if self.config is None else {**self.config, "taken": sorted(self.config["taken"])}
            json.dump({"format_version": FORMAT, "watch": watch}, stream, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.path)

    @staticmethod
    def _scan(folder):
        """Eligible files directly in ``folder``: name -> (size, mtime_ns). Raises OSError when it cannot be read."""
        found = {}
        with os.scandir(folder) as entries:
            for entry in entries:
                if not _eligible(entry.name) or not entry.is_file(follow_symlinks=False):
                    continue
                stat = entry.stat(follow_symlinks=False)
                if 1 <= stat.st_size <= MAX_INPUT_BYTES:
                    found[entry.name] = (stat.st_size, stat.st_mtime_ns)
                    if len(found) > MAX_ENTRIES:
                        raise InputRejected("The folder holds more than %d sensor files; choose a smaller folder" % MAX_ENTRIES)
        return found

    def start(self, request):
        if type(request) is not dict or set(request) != {"folder", "reference_set"} \
                or type(request["folder"]) is not str or type(request["reference_set"]) is not str:
            raise InputRejected("Watching needs a folder and a reference set")
        raw = request["folder"].strip()
        if not raw or len(raw) > MAX_PATH_CHARS or not raw.isprintable():
            raise InputRejected("Enter the folder's full path")
        folder = Path(raw).expanduser()
        if not folder.is_absolute():
            raise InputRejected("Enter the folder's full path, for example /Users/name/Sensors")
        try:
            folder = folder.resolve(strict=True)
            if not folder.is_dir():
                raise InputRejected("This path is a file, not a folder")
            existing = self._scan(folder)
        except OSError as error:
            raise InputRejected("The folder could not be opened") from error
        try:
            self.references.get(request["reference_set"])
        except KeyError as error:
            raise InputRejected("There is no saved reference with this name") from error
        with self.lock:
            self.config = {"folder": str(folder), "reference_set": request["reference_set"], "started_at": self.stamp(),
                           "taken": {_key(name, *meta) for name, meta in existing.items()}}
            self.previous = dict(existing)
            self._save()
        return self.status()

    def stop(self):
        with self.lock:
            self.config, self.previous = None, {}
            self._save()
        return self.status()

    def status(self):
        with self.lock:
            if self.config is None:
                return {"watching": False, "rejected_on_load": self.rejected_on_load}
            config = self.config
            base = {"watching": True, "folder": config["folder"], "reference_set": config["reference_set"],
                    "started_at": config["started_at"]}
            try:
                self.references.get(config["reference_set"])
            except KeyError:
                return {**base, "problem": "reference_missing", "pending": [], "settling": 0}
            try:
                found = self._scan(config["folder"])
            except (OSError, InputRejected):
                return {**base, "problem": "folder_unreadable", "pending": [], "settling": 0}
            now_ns, pending, settling = int(self.clock() * 1e9), [], 0
            for name, (size, mtime_ns) in found.items():
                if _key(name, size, mtime_ns) in config["taken"]:
                    continue
                if self.previous.get(name) == (size, mtime_ns) and now_ns - mtime_ns >= SETTLE_SECONDS * 10**9:
                    pending.append((mtime_ns, name, size))
                else:
                    settling += 1
            self.previous = found
            pending.sort()
            return {**base, "problem": None, "settling": settling,
                    "pending": [{"name": name, "bytes": size} for _, name, size in pending[:MAX_PENDING]]}

    def take(self, name):
        """The bytes of one ready file, which is then marked as taken. KeyError when it is not (or no longer) ready."""
        if type(name) is not str:
            raise InputRejected("A file name is required")
        with self.lock:
            if self.config is None or name not in self.previous or not _eligible(name) or "/" in name or os.sep in name:
                raise KeyError(name)
            size, mtime_ns = self.previous[name]
            key = _key(name, size, mtime_ns)
            if key in self.config["taken"]:
                raise KeyError(name)
            try:
                descriptor = os.open(Path(self.config["folder"]) / name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
                with os.fdopen(descriptor, "rb") as stream:
                    stat = os.fstat(stream.fileno())
                    data = stream.read(MAX_INPUT_BYTES + 1)
            except OSError as error:
                raise KeyError(name) from error
            if (stat.st_size, stat.st_mtime_ns) != (size, mtime_ns) or len(data) != size:
                raise KeyError(name)  # changed since the scan: it is offered again once it settles
            taken = self.config["taken"] | {key}
            if len(taken) > MAX_ENTRIES:  # forget files that are gone or changed; present ones stay taken
                taken = {k for k in taken if k in {_key(n, *meta) for n, meta in self.previous.items()}} | {key}
            self.config = {**self.config, "taken": taken}
            self._save()
        return {"name": name, "data_b64": base64.b64encode(data).decode()}
