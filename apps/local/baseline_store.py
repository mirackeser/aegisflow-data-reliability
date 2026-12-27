# SPDX-License-Identifier: Apache-2.0
"""Local persistence for saved profile baselines: atomic 0600 writes and a refusal to trust edited files."""
import base64
import binascii
import hashlib
import json
import os
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from aegisflow_dr.baseline import build_baseline, compare as compare_baseline, load_baseline
from aegisflow_dr.cases import signature as case_signature
from aegisflow_dr.counterfactual import explain as explain_counterfactual
from aegisflow_dr.hypotheses import investigate as investigate_baseline
from aegisflow_dr.outage import describe as describe_outages
from aegisflow_dr.pipeline import InputRejected
from aegisflow_dr.relations import attribute as attribute_relations, describe as describe_relations
from aegisflow_dr.segments import describe as describe_segments, flagged as flagged_segments
from aegisflow_dr.profiles import describe as describe_profiles
from aegisflow_dr.twin import describe as describe_twin
from aegisflow_dr.variation import describe as describe_variation

FILE = "baselines.json"
REJECTED = "baselines.rejected.json"
FORMAT = "1"
MAX_FILE_BYTES = 8_000_000
MAX_BASELINES = 50
MAX_NAME_CHARS = 80
# The analysis page's own slot: a key slug() never produces from other input, so it cannot collide with a saved
# baseline; it is not listed, not removable and not counted against MAX_BASELINES.
ANALYSIS = "_analysis"
# Same folding as the knowledge base: NFKD does not decompose these letters.
_TRANSLIT = str.maketrans({"ı": "i", "ß": "ss", "ø": "o", "đ": "d", "ł": "l", "æ": "ae", "œ": "oe"})
_SLUG = re.compile(r"[a-z0-9_-]{1,64}")


def slug(name) -> str:
    if name == ANALYSIS:
        return ANALYSIS
    if type(name) is not str or not 1 <= len(name) <= MAX_NAME_CHARS:
        raise InputRejected(f"The baseline name must be 1 to {MAX_NAME_CHARS} characters")
    value = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", name.lower()).translate(_TRANSLIT).encode("ascii", "ignore").decode()).strip("-")[:64].strip("-")
    if not value:
        raise InputRejected("The baseline name needs at least one letter or digit")
    return value


def from_base64(value) -> bytes:
    """Decode a strict base64 string into the exact file bytes the browser read."""
    if type(value) is not str:
        raise InputRejected("File content must be a base64 string")
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as error:
        raise InputRejected("File content is not valid base64") from error


def _stamp(clock) -> str:
    return datetime.fromtimestamp(clock(), timezone.utc).isoformat(timespec="seconds")


def _time_aware(record):
    """True or False for a baseline with a time column (as ``compare`` decides it), None without one."""
    if record["time_column"] is None:
        return None
    return any(r["first"] is not None and datetime.fromisoformat(r["first"]).tzinfo is not None for r in record["references"])


def _entry(name, item):
    record = item["record"]
    return {"name": name, "created": item["created"], "references": len(record["references"]),
            "records": sum(r["records"] for r in record["references"]), "time_column": record["time_column"],
            "time_aware": _time_aware(record), "digest": record["digest"]}


class BaselineStore:
    def __init__(self, directory, *, clock=time.time):
        self.path = Path(directory) / FILE
        self.clock = clock
        self.lock = Lock()
        self.rejected_on_load = False
        self.items = {}
        if self.path.exists():
            try:
                if self.path.stat().st_size > MAX_FILE_BYTES:
                    raise InputRejected("Baseline file too large")
                self.items = self._parse(json.loads(self.path.read_text("utf-8")))
            except (InputRejected, ValueError, OSError):
                # Keep the unverifiable file for inspection instead of overwriting it.
                os.replace(self.path, self.path.with_name(REJECTED))
                self.rejected_on_load = True
                self.items = {}

    @staticmethod
    def _parse(data):
        if type(data) is not dict or set(data) != {"format_version", "baselines"} or data["format_version"] != FORMAT \
                or type(data["baselines"]) is not dict or len(data["baselines"]) > MAX_BASELINES + 1:
            raise InputRejected("Baseline file is malformed")
        items = {}
        for name, item in data["baselines"].items():
            if not _SLUG.fullmatch(name) or type(item) is not dict or set(item) != {"created", "record"} \
                    or type(item["created"]) is not str:
                raise InputRejected("Baseline file is malformed")
            items[name] = {"created": item["created"], "record": load_baseline(item["record"])}
        return items

    def _save(self, items):
        """Write ``items`` atomically; the caller swaps its in-memory state only after this returns."""
        temporary = self.path.with_suffix(".next")
        descriptor = os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump({"format_version": FORMAT, "baselines": items}, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.path)

    def overview(self):
        with self.lock:
            return {"baselines": [_entry(name, self.items[name]) for name in sorted(self.items) if name != ANALYSIS],
                    "rejected_on_load": self.rejected_on_load}

    def _find(self, name):
        key = slug(name)
        if key not in self.items:
            raise KeyError(key)
        return key

    def get(self, name):
        with self.lock:
            return self.items[self._find(name)]["record"]

    def save(self, name, references, freshness_sla_seconds=None, replace=False, analysis=False):
        """Build and store a baseline from the reference files' bytes (hashed exactly as given).

        ``analysis=True`` writes the analysis page's slot (name ``ANALYSIS``), replacing it without asking; that name is
        refused otherwise.
        """
        key = slug(name)
        if (key == ANALYSIS) != (analysis is True):
            raise InputRejected("This name is reserved for the analysis page")
        replace = replace or analysis is True
        if type(references) is not list or any(type(r) is not bytes for r in references):
            raise InputRejected("references must be a list of CSV files")
        with self.lock:
            if key in self.items and replace is not True:
                raise InputRejected("A baseline with this name exists")
            if key not in self.items and key != ANALYSIS and len(set(self.items) - {ANALYSIS}) >= MAX_BASELINES:
                raise InputRejected(f"At most {MAX_BASELINES} baselines can be saved")
            record = build_baseline(references, freshness_sla_seconds=freshness_sla_seconds)
            items = {**self.items, key: {"created": _stamp(self.clock), "record": record}}
            self._save(items)
            self.items = items
            return _entry(key, items[key])

    def compare(self, name, payload, as_of=None):
        if type(payload) is not bytes:
            raise InputRejected("The CSV must be a file")
        with self.lock:
            key = self._find(name)
            record = self.items[key]["record"]
        return {**compare_baseline(record, payload, as_of=as_of), "name": key}

    def investigate(self, name, payload, as_of=None):
        """Candidate explanations for the comparison of ``payload`` with a saved baseline (same inputs as ``compare``).

        Returns ``{"name": key, "investigation": record}``: the record is the unmodified contract document (it verifies
        with ``hypotheses.verify_investigation``) and names the baseline digest, file hash and "as of" time it describes,
        so a caller can tell when the baseline was replaced after its comparison.
        """
        if type(payload) is not bytes:
            raise InputRejected("The CSV must be a file")
        with self.lock:
            key = self._find(name)
            record = self.items[key]["record"]
        return {"name": key, "investigation": investigate_baseline(record, payload, as_of=as_of)}

    def segments(self, name, payload, references, labels=None, as_of=None):
        """Change point and drift evidence of ``payload`` against a saved baseline and its reference files
        (``aegisflow_dr.segments``), and the sensor relations the references show with the sensor dictionary's declared
        rules (``aegisflow_dr.relations``): ``{"name": key, "segments": record, "relations": graph}``. The references are
        the files the baseline was built from; they are needed for the reference ceilings and are not stored. Each
        relation finding is linked to what the single-sensor checks say about its two sensors
        (``relations["attribution"]``), from the same investigation ``investigate`` gives for this ``as_of``. Each
        distribution shift of the comparison is checked again on the parts of the file before and from the sensor's
        change point (``aegisflow_dr.counterfactual``): ``{..., "counterfactual": record}``. ``twin`` holds what the
        other sensors say each sensor should read (``aegisflow_dr.twin``), ``profiles`` what it usually reads at that hour,
        weekday, month or operating mode (``aegisflow_dr.profiles``), ``variation`` how far the references are from each
        other where a distribution shift was found (``aegisflow_dr.variation``), ``outage`` which
        sensors went silent together (``aegisflow_dr.outage``). ``signature`` lists what the
        comparison flagged and the hypothesis loop supported (``aegisflow_dr.cases``), for finding earlier judged
        analyses with findings like these."""
        if type(payload) is not bytes or type(references) is not list or not all(type(r) is bytes for r in references):
            raise InputRejected("The CSV and the reference files must be files")
        with self.lock:
            key = self._find(name)
            record = self.items[key]["record"]
        digests = sorted(r["sha256"] for r in record["references"])
        if sorted(hashlib.sha256(r).hexdigest() for r in references) != digests:
            raise InputRejected("The reference files are not the ones this baseline was built from")
        inside = describe_segments(record, payload, references)
        relations = describe_relations(references, payload, labels)
        investigation = investigate_baseline(record, payload, as_of=as_of)
        comparison = compare_baseline(record, payload, as_of=as_of)
        relations["attribution"] = attribute_relations(relations, investigation,
                                                       [column for column, _ in flagged_segments(inside)])
        counterfactual = explain_counterfactual(record, payload, comparison, inside)
        return {"name": key, "segments": inside, "relations": relations, "counterfactual": counterfactual,
                "twin": describe_twin(references, payload), "profiles": describe_profiles(references, payload),
                "variation": describe_variation(references, comparison), "outage": describe_outages(record, payload),
                "signature": case_signature(comparison, investigation)}

    def remove(self, name):
        with self.lock:
            key = self._find(name)
            if key == ANALYSIS:
                raise KeyError(key)
            items = {k: v for k, v in self.items.items() if k != key}
            self._save(items)
            self.items = items
            return {"removed": key}
