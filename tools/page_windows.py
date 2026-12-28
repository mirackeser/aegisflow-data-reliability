# SPDX-License-Identifier: Apache-2.0
"""Reference files and new files for ``tools/page_problems.cjs``, which counts what the analysis page calls a problem.

* ``generated``: the files of ``aegisflow_dr.methods_eval`` (three references) on groups not used by another measurement;
* ``skab``: the two plans of ``tools/real_data_skab.py`` (data downloaded by the user, never committed);
* ``modes``: a machine with an operating mode (``aegisflow_dr.profiles_eval``, five references); ``part`` is a healthy file in
  which it only ran longer;
* ``quiet``: SKAB's recording without a fault, cut into files of 400 records, each against the five files before it.

    PYTHONPATH=src python3 tools/page_windows.py generated > windows.json
    PYTHONPATH=src python3 tools/page_windows.py modes > windows.json      # second: generated, on other groups
    PYTHONPATH=src python3 tools/page_windows.py skab <SKAB data folder> > windows.json
    PYTHONPATH=src python3 tools/page_windows.py quiet <SKAB data folder> > windows.json

Every item is ``{"set", "case", "kind", "sensors", "refs", "file"}``; ``kind`` is ``healthy``, ``process`` or a fault, and
``sensors`` the faulty ones where that is known.
"""
import json
from pathlib import Path
import sys

from aegisflow_dr import methods_eval as me, profiles_eval as pe
import real_data_skab as skab

FIRST, GROUPS, QUIET, MODES, SECOND = 2530, 30, 400, 2560, 2590


def generated(first=FIRST, groups=GROUPS):
    for group in range(first, first + groups):
        for world, variants in me.WORLDS.items():
            refs = me.references(world, group)
            texts = [me.csv_bytes(r, i).decode() for i, r in enumerate(refs)]
            for variant in variants:
                columns, sensors, _ = me.current(world, group, variant, refs)
                yield {"set": world, "case": group, "kind": "healthy" if variant == "clean" else variant,
                       "sensors": list(sensors or []), "refs": texts, "file": me.csv_bytes(columns, me.REFERENCES).decode()}


def modes(first=MODES, groups=GROUPS):
    for group in range(first, first + groups):
        refs = [pe.make("mode", group, i) for i in range(pe.REFERENCES["mode"])]
        texts = [pe.csv_bytes(r).decode() for r in refs]
        for variant in pe.WORLDS["mode"]:
            columns, _ = pe.current("mode", group, variant, refs)
            yield {"set": "modes", "case": group, "kind": {"clean": "healthy", "part": "process"}.get(variant, variant),
                   "sensors": ["temp_c"] if "offset" in variant else [], "refs": texts, "file": pe.csv_bytes(columns).decode()}


def runs(folder):
    """The runs that ``real_data_skab`` measures, in order of time: (name, header, rows, labelled start)."""
    found = []
    for path in sorted(Path(folder).glob("*/*.csv")):
        if path.parent.name != "anomaly-free":
            header, rows, start = skab.load(path.read_bytes())
            if start is not None and start >= skab.TRAIN:
                found.append((rows[0][0], "%s/%s" % (path.parent.name, path.stem), header, rows, start))
    return [r[1:] for r in sorted(found)]


def labelled(folder):
    found = runs(folder)
    cut = [(rows, start) for _, _, rows, start in found]
    for k, (name, header, rows, start) in enumerate(found):
        for plan, (blocks, healthy, fault, _) in (("same", skab.same(rows, start)), ("other", skab.other(cut, k))):
            refs = [skab.table(header, b).decode() for b in blocks]
            for kind, window in (("healthy", healthy), ("fault", fault)):
                if window:
                    yield {"set": plan, "case": name, "kind": kind, "sensors": [], "refs": refs,
                           "file": skab.table(header, window).decode()}


def quiet(folder):
    header, rows = skab.read_table(skab.normalize(Path(folder, "anomaly-free", "anomaly-free.csv").read_bytes())["csv"])
    files = [skab.table(header, rows[i:i + QUIET]).decode() for i in range(0, len(rows) - QUIET + 1, QUIET)]
    for k in range(skab.OTHERS, len(files)):
        yield {"set": "quiet", "case": k, "kind": "healthy", "sensors": [], "refs": files[k - skab.OTHERS:k], "file": files[k]}


def main(argv):
    made = {"generated": generated, "modes": modes, "second": lambda: generated(SECOND)}
    if len(argv) == 1 and argv[0] in made:
        items = made[argv[0]]()
    elif len(argv) == 2 and argv[0] in ("skab", "quiet"):
        items = {"skab": labelled, "quiet": quiet}[argv[0]](argv[1])
    else:
        print("usage: page_windows.py generated | second | modes | skab <folder> | quiet <folder>", file=sys.stderr)
        return 2
    print(json.dumps(list(items)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
