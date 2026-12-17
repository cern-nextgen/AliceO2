"""Plot the wall time per commit from the CSV files of performance-monitoring.yml, one PNG per GPU.

Usage: plot_performance.py performance_<gpu>.csv ... [--out-dir DIR]
"""

import argparse
import csv
import math
import statistics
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


def read(path):
    """Return the commits, their times in seconds (None if failed) and the indices of the unchanged ones."""
    commits, times, unchanged = [], [], []
    last = None
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            value = row["wall_time_us"]
            if value == "no change":  # same build as the last measured commit
                unchanged.append(len(commits))
                time = last
            else:
                time = last = float(value) / 1e6 if value else None
            commits.append(row["commit"][:8])
            times.append(time)
    return commits, times, unchanged


def plot(path, out_dir):
    commits, times, unchanged = read(path)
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
        ax.plot(repeated, [times[i] for i in repeated], "o", color=COLOR, markerfacecolor="white", markersize=6, label="no change")
    failed = [i for i in x if times[i] is None]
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
    parser.add_argument("csv_files", nargs="+", type=Path, help="performance_<gpu>.csv")
    parser.add_argument("--out-dir", type=Path, default=Path("."), help="where to write the PNGs")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for path in args.csv_files:
        plot(path, args.out_dir)


if __name__ == "__main__":
    main()
