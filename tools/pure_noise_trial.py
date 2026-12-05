# SPDX-License-Identifier: Apache-2.0
"""How often pure noise gets a spike or a level shift, by file length.

Each file has a time column (one record a minute) and one column of seeded Gaussian values (mean 0, sd 1); the
level-shift check needs the time column. Files are profiled at normal sensitivity, as the analysis page does. Prints, per length, how many of the 40 files have a spike (outlier), a level shift, or either. The numbers back
the limit "long healthy files get more chance warnings" in docs/evaluation/thesis-summary.md.

    PYTHONPATH=src python3 tools/pure_noise_trial.py [rows ...]
"""
from datetime import datetime, timedelta
import random
import sys

from aegisflow_dr import profiling

LENGTHS = (1000, 20000, 90000, 100000)
FILES = 40


START = datetime(2026, 1, 1)


def noise_file(rows, seed):
    """``ts`` (one a minute) and ``value`` (``rows`` Gaussian values from the given seed), as CSV bytes."""
    rnd = random.Random(seed)
    return ("ts,value\n" + "\n".join("%s,%.4f" % ((START + timedelta(minutes=i)).isoformat(), rnd.gauss(0, 1))
                                       for i in range(rows)) + "\n").encode()


def count(rows, files=FILES):
    """Of ``files`` seeded files: how many have a spike, a level shift, and either."""
    spike = shift = either = 0
    for seed in range(files):
        checks = {f["check"] for f in profiling.profile_csv(noise_file(rows, seed))["findings"]}
        spike += "outlier" in checks
        shift += "level_shift" in checks
        either += bool(checks & {"outlier", "level_shift"})
    return {"rows": rows, "files": files, "spike": spike, "level_shift": shift, "either": either}


def main(argv=()):
    lines = []
    for rows in [int(a) for a in argv] or LENGTHS:
        c = count(rows)
        lines.append("%d rows: %d/%d files with a finding (spike %d, level shift %d)"
                     % (rows, c["either"], c["files"], c["spike"], c["level_shift"]))
    return "\n".join(lines)


if __name__ == "__main__":  # pragma: no cover
    print(main(sys.argv[1:]))
