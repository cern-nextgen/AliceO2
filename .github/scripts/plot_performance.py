"""Plot the wall time of the last commits of the current branch from the CSV files of performance-monitoring.yml, one PNG per GPU.

Usage: plot_performance.py --data DIR [--count N] [--out-dir DIR]

Run it in a checkout of the branch to plot. DIR holds one performance_<gpu>.csv per GPU, the CSV files of all runs
concatenated oldest first (if a commit has several rows, the last one counts). A commit without a row is missing and shown as a gap.
"""

import argparse
import csv
import math
import statistics
import subprocess
import sys
from pathlib import Path

try:
    import matplotlib
except ImportError:
    sys.exit("matplotlib is missing, install it with: pip install matplotlib")
matplotlib.use("Agg")
import matplotlib.pyplot as plt

COLOR = "#0072B2"
FAILED_COLOR = "#D55E00"


def read(path, count):
    """Return the commits of the branch (oldest first), their statuses and their times in seconds (None if there is none)."""
    with open(path, newline="") as f:
        rows = {row["commit"]: row for row in csv.DictReader(f)}
    log = subprocess.run(["git", "rev-list", "-n", str(count), "HEAD"], capture_output=True, text=True, check=True)
    commits = log.stdout.split()[::-1]
    statuses, times = [], []
    for commit in commits:
        row = rows.get(commit, {"status": "missing", "wall_time_us": ""})
        statuses.append(row["status"])
        times.append(float(row["wall_time_us"]) / 1e6 if row["wall_time_us"] else None)
    return commits, statuses, times


def plot(path, count, out_dir):
    commits, statuses, times = read(path, count)
    with open(out_dir / path.name, "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["commit", "status", "wall_time_us"])
        for commit, status, time in zip(commits, statuses, times):
            writer.writerow([commit, status, "" if time is None else round(time * 1e6)])
    commits = [commit[:8] for commit in commits]
    unchanged = [i for i, status in enumerate(statuses) if status == "unchanged"]
    gpu = path.stem.removeprefix("performance_")
    n = len(commits)
    width = min(max(8, 0.3 * n), 24)
    fig, ax = plt.subplots(figsize=(width, 5))

    x = range(n)
    ax.plot(x, [math.nan if t is None else t for t in times], color=COLOR, linewidth=2)
    measured = [i for i in x if times[i] is not None and i not in unchanged]
    ax.plot(measured, [times[i] for i in measured], "o", color=COLOR, markersize=6, label="measured")
    repeated = [i for i in unchanged if times[i] is not None]
    if repeated:
        ax.plot(repeated, [times[i] for i in repeated], "o", color=COLOR, markerfacecolor="white", markersize=6, label="unchanged")
    failed = [i for i in x if statuses[i] == "failed"]
    if failed:  # at the bottom of the plot, independent of the y range
        ax.plot(failed, [0.03] * len(failed), "x", color=FAILED_COLOR, markersize=8, markeredgewidth=2,
                transform=ax.get_xaxis_transform(), label="failed")

    valid = [t for t in times if t is not None]
    if valid:  # show at least +-5% around the median, so that noise does not look like a change
        median = statistics.median(valid)
        low, high = min(valid + [0.95 * median]), max(valid + [1.05 * median])
        margin = 0.1 * (high - low)
        ax.set_ylim(low - margin, high + margin)

    step = max(1, math.ceil(n / (4 * width)))  # about 4 labels per inch
    ticks = list(range(n - 1, -1, -step))[::-1]  # always label the newest commit
    ax.set_xticks(ticks, [commits[i] for i in ticks], rotation=90, family="monospace", fontsize=8)
    ax.set_xlim(-0.5, n - 0.5)
    ax.set_xlabel("commit (oldest to newest)")
    ax.set_ylabel("wall time (s)")
    ax.set_title(gpu)
    ax.grid(axis="y", color="#dddddd")
    ax.set_axisbelow(True)
    if repeated or failed:
        ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False)

    out = out_dir / f"performance_{gpu}.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, required=True, help="directory with the concatenated performance_<gpu>.csv files")
    parser.add_argument("--count", type=int, default=100, help="number of commits, counted back from HEAD")
    parser.add_argument("--out-dir", type=Path, default=Path("."), help="where to write the PNGs")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    paths = sorted(args.data.glob("performance_*.csv"))
    if not paths:
        sys.exit(f"no performance_<gpu>.csv in {args.data}")
    for path in paths:
        plot(path, args.count, args.out_dir)


if __name__ == "__main__":
    main()
