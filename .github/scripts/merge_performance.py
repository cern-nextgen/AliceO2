"""Merge the CSV files of one performance-monitoring.yml run into the data branch.

Usage: merge_performance.py ARTIFACTS_DIR DATA_DIR

Every performance_<gpu>.csv below ARTIFACTS_DIR is merged into DATA_DIR/performance_<gpu>.csv by commit:
a row of an existing commit is replaced in place, a new one is appended.
"""

import csv
import sys
from pathlib import Path

HEADER = ["commit", "status", "wall_time_us"]


def read(path):
    if not path.exists():
        return {}
    with open(path, newline="") as f:
        return {row["commit"]: row for row in csv.DictReader(f)}


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    artifacts, data = Path(sys.argv[1]), Path(sys.argv[2])
    for new in sorted(artifacts.rglob("performance_*.csv")):
        target = data / new.name
        rows = read(target)  # dicts keep the order of insertion, a replaced row stays in place
        rows.update(read(new))
        with open(target, "w", newline="") as f:
            writer = csv.DictWriter(f, HEADER, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows.values())
        print(f"{target}: {len(rows)} commits")


if __name__ == "__main__":
    main()
