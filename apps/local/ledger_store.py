# SPDX-License-Identifier: Apache-2.0
"""A sealed record book over the saved analyses: an append-only SHA-256 hash chain in ``ledger.json``.

Every change the page makes to a saved analysis (saved, model comment attached, a person's verdict given or cleared,
removed, dropped as the oldest) appends one entry. An entry holds its number, the time, the kind of change, the
analysis id, the SHA-256 of the analysis as it was stored right after the change (canonical JSON, ``digest``), the hash
of the entry before it (``prev``) and its own hash over all of that (``hash``). The first entry follows ``anchor``.

``verify`` answers two questions without trusting the book's own claims:

* **Is the chain whole?** Every entry's hash is computed again and every ``prev`` must be the hash before it. The first
  entry that fails is named; the entries after it cannot be trusted.
* **Do today's analyses match their last seal?** Each saved analysis is hashed again and compared with the digest of
  the last entry about it. One that differs was changed outside the page (for example by editing ``analyses.json``).
  An analysis with no entry was saved before the book existed or while it was not running ("unsealed"); one whose last
  entry is not a removal but that is no longer stored is "missing".

What it does not prove: the book has no secret key and no outside anchor of its own. Someone who can write the state
folder can rewrite the whole chain consistently. The head hash is therefore shown on the page and printed on the report;
a head written down earlier that is no longer in the chain shows such a rewrite.

Everything here is the user's own record on their own computer, written atomically and owner-only. A book that does not
parse is moved aside to ``ledger.rejected.json`` (kept for inspection, never trusted) and a new one starts, whose first
entry says so.
"""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import re
from threading import Lock

FILE, REJECTED, FORMAT = "ledger.json", "ledger.rejected.json", "1"
KINDS = ("existing", "saved", "annotated", "reviewed", "removed", "dropped", "restarted")
MAX_ENTRIES, MAX_FILE_BYTES = 5000, 3_000_000
ZERO = "0" * 64
HEX = re.compile(r"[0-9a-f]{64}")
SUBJECT = re.compile(r"an-[0-9a-f]{16}")
ENTRY_KEYS = {"seq", "at", "kind", "subject", "digest", "prev", "hash"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def digest(value):
    """SHA-256 of ``value`` in canonical JSON (sorted keys, no spaces, UTF-8)."""
    return hashlib.sha256(canonical(value)).hexdigest()


def entry_hash(entry):
    return digest({k: entry[k] for k in ENTRY_KEYS - {"hash"}})


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _entry_ok(entry):
    return (type(entry) is dict and set(entry) == ENTRY_KEYS and type(entry["seq"]) is int and entry["seq"] >= 1
            and type(entry["at"]) is str and entry["kind"] in KINDS
            and (entry["subject"] is None or type(entry["subject"]) is str and SUBJECT.fullmatch(entry["subject"]))
            and (entry["digest"] is None or type(entry["digest"]) is str and HEX.fullmatch(entry["digest"]))
            and all(type(entry[k]) is str and HEX.fullmatch(entry[k]) for k in ("prev", "hash")))


class LedgerStore:
    def __init__(self, directory, *, clock=_now, limit=MAX_ENTRIES):
        self.path = Path(directory) / FILE
        self.clock, self.limit, self.lock = clock, limit, Lock()
        self.rejected_on_load, self.anchor, self.entries = False, ZERO, []
        self.created = not self.path.exists()
        if not self.created:
            try:
                if self.path.stat().st_size > MAX_FILE_BYTES:
                    raise ValueError("Ledger file too large")
                self.anchor, self.entries = self._parse(json.loads(self.path.read_text("utf-8")))
            except (ValueError, TypeError, KeyError, OSError, RecursionError):
                os.replace(self.path, self.path.with_name(REJECTED))
                self.rejected_on_load, self.anchor, self.entries = True, ZERO, []
                self.append("restarted", None, None)

    def _parse(self, data):
        # The shape is checked here; the hashes are checked by ``verify``, so a book whose content was edited still
        # loads and the page can say which entry broke.
        if type(data) is not dict or set(data) != {"format_version", "anchor", "entries"} \
                or data["format_version"] != FORMAT or type(data["anchor"]) is not str \
                or not HEX.fullmatch(data["anchor"]) or type(data["entries"]) is not list \
                or len(data["entries"]) > self.limit or not all(_entry_ok(e) for e in data["entries"]):
            raise ValueError("Ledger file is malformed")
        return data["anchor"], data["entries"]

    def _save(self, anchor, entries):
        temporary = self.path.with_suffix(".next")
        descriptor = os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump({"format_version": FORMAT, "anchor": anchor, "entries": entries}, stream, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.path)

    def head(self):
        with self.lock:
            return self.entries[-1]["hash"] if self.entries else self.anchor

    def append(self, kind, subject, content):
        """Add one entry; ``content`` is the analysis as stored after the change (None for a removal)."""
        if kind not in KINDS:
            raise ValueError("Unknown ledger entry kind")
        with self.lock:
            last = self.entries[-1] if self.entries else None
            entry = {"seq": last["seq"] + 1 if last else 1, "at": self.clock(), "kind": kind, "subject": subject,
                     "digest": None if content is None else digest(content), "prev": last["hash"] if last else self.anchor}
            entry["hash"] = entry_hash(entry)
            entries, anchor = self.entries + [entry], self.anchor
            if len(entries) > self.limit:
                # The oldest entries leave the file; the hash of the last one that left becomes the anchor, so the
                # chain that is kept still verifies from its first entry.
                anchor, entries = entries[-self.limit - 1]["hash"], entries[-self.limit:]
            self._save(anchor, entries)
            self.anchor, self.entries = anchor, entries
            return dict(entry)

    def seal_existing(self, analyses):
        """When the book is new, seal the analyses that were saved before it existed (kind ``existing``)."""
        if self.created and not self.entries:
            for item in analyses:
                self.append("existing", item["id"], item)
        self.created = False

    def seal_of(self, subject):
        with self.lock:
            return next((dict(e) for e in reversed(self.entries) if e["subject"] == subject), None)

    def verify(self, analyses):
        """The chain's state and, per saved analysis (``analyses``: the stored items), whether it matches its seal."""
        with self.lock:
            entries, anchor = [dict(e) for e in self.entries], self.anchor
        broken, prev = None, anchor
        for index, entry in enumerate(entries):
            if entry["prev"] != prev or entry_hash(entry) != entry["hash"] or (index and entry["seq"] != entries[index - 1]["seq"] + 1):
                broken = entry["seq"]
                break
            prev = entry["hash"]
        trusted = entries if broken is None else [e for e in entries if e["seq"] < broken]
        last = {}
        for entry in trusted:
            if entry["subject"]:
                last[entry["subject"]] = entry
        stored = {item["id"]: item for item in analyses}
        rows = []
        for ident, item in stored.items():
            seal = last.get(ident)
            state = "unsealed" if seal is None or seal["digest"] is None else "sealed" if seal["digest"] == digest(item) else "changed"
            rows.append({"id": ident, "file": item.get("file"), "saved_at": item.get("saved_at"), "state": state,
                         "seal": seal and seal["hash"], "sealed_at": seal and seal["at"]})
        missing = sorted(s for s, e in last.items() if s not in stored and e["kind"] not in ("removed", "dropped"))
        counts = {s: sum(r["state"] == s for r in rows) for s in ("sealed", "changed", "unsealed")}
        return {"intact": broken is None, "broken_at": broken, "entries": len(entries), "anchor": anchor,
                "head": entries[-1]["hash"] if entries else anchor, "first_seq": entries[0]["seq"] if entries else None,
                "analyses": rows, "counts": counts, "missing": missing, "rejected_on_load": self.rejected_on_load,
                "recent": [{k: e[k] for k in ("seq", "at", "kind", "subject", "hash")} for e in entries[-10:]][::-1]}
