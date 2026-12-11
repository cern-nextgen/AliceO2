#!/usr/bin/env python3

"""Merge the optimized_params.csv reports of o2gpu-analyze (one per architecture) into GPUParameters.csv, in place."""

import csv
import sys


def read(path):
    with open(path, newline="") as f:
        return list(csv.reader(f))


def names(rows):
    return [row[0] if row else "" for row in rows[1:]]


def main():
    if len(sys.argv) < 3:
        sys.exit(f"Usage: {sys.argv[0]} GPUParameters.csv optimized_params.csv...")
    target, *reports = sys.argv[1:]
    rows = read(target)
    for path in reports:
        report = read(path)
        arch, changed = report[0][1], report[0].index("changed")
        if names(report) != names(rows):
            sys.exit(f"Error: the rows of {path} differ from those of {target}")
        column = rows[0].index(arch)
        for row, new in zip(rows[1:], report[1:]):
            # unchanged rows keep their cell, so that values inherited from `default` stay empty
            if new[changed] == "true":
                print(f"{arch} {row[0]}: {row[column] or '(empty)'} -> {new[1]}")
                row[column] = new[1]
    with open(target, "w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)


if __name__ == "__main__":
    main()
