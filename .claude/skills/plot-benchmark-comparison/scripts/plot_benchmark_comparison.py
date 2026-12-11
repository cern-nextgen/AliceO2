#!/usr/bin/env python3
"""Render baseline-vs-latest comparison bar charts from standalone-benchmark.yml CI artifacts.

Reads summary_standalone_<platform>.csv ("name,mean,stdev,count", values in
microseconds) from the <platform>-<commit>/ artifact folders, as produced by the
ci-artifact-fetcher subagent, for two commits and renders one grouped bar
chart per requested metric: one bar pair (baseline hatched, latest solid) per
platform, with error bars and a %-change annotation.
"""
import argparse
import csv
import glob
import os
import re
import sys

DEFAULT_PLATFORMS = ["nvidia-h100", "nvidia-rtx6000", "nvidia-l40s", "amd-mi300x", "amd-w7900"]

# Okabe-Ito colorblind-safe palette. Assigned by fixed platform order so a
# platform keeps the same color across every chart, whether or not the full
# default set is plotted.
PALETTE = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#F0E442", "#000000"]


def ensure_matplotlib():
    try:
        import matplotlib  # noqa: F401
        import numpy  # noqa: F401
        return
    except ImportError:
        pass
    print("matplotlib/numpy not found, installing...", file=sys.stderr)
    import subprocess
    try:
        import pip  # noqa: F401
    except ImportError:
        subprocess.run(["dnf", "install", "-y", "python3-pip"], check=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "matplotlib", "numpy"], check=True)


def slugify(name):
    s = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower())
    return re.sub(r"_+", "_", s).strip("_")


def read_summary(artifacts_dir, commit, platform, metric):
    """Return (mean_us, stdev_us) for one metric row, or None if missing."""
    paths = glob.glob(os.path.join(artifacts_dir, f"{platform}-{commit}*", f"summary_standalone_{platform}.csv"))
    if not paths:
        return None
    if len(paths) > 1:
        sys.exit(f"error: commit '{commit}' is ambiguous for {platform}: {paths}")
    with open(paths[0], newline="") as f:
        for row in csv.DictReader(f):
            if row["name"] == metric:
                return float(row["mean"]), float(row["stdev"])
    return None


def platform_label(platform):
    return platform.replace("nvidia-", "").replace("amd-", "")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--baseline", required=True, help="Baseline commit hash (may be abbreviated)")
    ap.add_argument("--baseline-label", required=True, help="Short label for the baseline (e.g. a short SHA)")
    ap.add_argument("--latest", required=True, help="Latest commit hash (may be abbreviated)")
    ap.add_argument("--latest-label", required=True, help="Short label for the latest commit (e.g. a short SHA)")
    ap.add_argument("--artifacts-dir", default="/shared/ci-artifacts", help="Directory holding the <platform>-<commit> folders")
    ap.add_argument("--metrics", required=True, help="Comma-separated exact row names from the summary CSVs")
    ap.add_argument("--platforms", default=",".join(DEFAULT_PLATFORMS),
                     help=f"Comma-separated platform artifact names (default: {','.join(DEFAULT_PLATFORMS)})")
    ap.add_argument("--out-dir", required=True, help="Directory to write the PNG files into")
    args = ap.parse_args()

    ensure_matplotlib()
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mticker

    metrics = [m.strip() for m in args.metrics.split(",") if m.strip()]
    platforms = [p.strip() for p in args.platforms.split(",") if p.strip()]
    colors = {p: PALETTE[i % len(PALETTE)] for i, p in enumerate(platforms)}

    os.makedirs(args.out_dir, exist_ok=True)

    plt.rcParams.update({
        "font.size": 11,
        "axes.edgecolor": "#444444",
        "axes.labelcolor": "#222222",
        "text.color": "#222222",
        "xtick.color": "#333333",
        "ytick.color": "#333333",
    })

    any_written = False
    for metric in metrics:
        present_platforms = []
        base_means, base_stdev, latest_means, latest_stdev = [], [], [], []
        for p in platforms:
            b = read_summary(args.artifacts_dir, args.baseline, p, metric)
            l = read_summary(args.artifacts_dir, args.latest, p, metric)
            if b is None:
                print(f"warning: no '{metric}' row for {p} in baseline ({args.baseline}), skipping {p}", file=sys.stderr)
                continue
            if l is None:
                print(f"warning: no '{metric}' row for {p} in latest ({args.latest}), skipping {p}", file=sys.stderr)
                continue
            present_platforms.append(p)
            base_means.append(b[0] / 1000.0)
            base_stdev.append(b[1] / 1000.0)
            latest_means.append(l[0] / 1000.0)
            latest_stdev.append(l[1] / 1000.0)

        if not present_platforms:
            print(f"warning: metric '{metric}' not found for any platform on either side, skipping chart", file=sys.stderr)
            continue

        base_means, base_stdev = np.array(base_means), np.array(base_stdev)
        latest_means, latest_stdev = np.array(latest_means), np.array(latest_stdev)

        fig, ax = plt.subplots(figsize=(max(7, 2.1 * len(present_platforms)), 6.5))
        fig.suptitle(metric, fontsize=15, fontweight="bold", y=0.975)
        ax.set_title(f"baseline {args.baseline_label}  vs.  latest {args.latest_label}",
                     fontsize=10, color="#666666", pad=10)

        n = len(present_platforms)
        x = np.arange(n)
        width = 0.36
        bar_colors = [colors[p] for p in present_platforms]

        bars_base = ax.bar(x - width / 2, base_means, width, yerr=base_stdev, capsize=4,
                            color=bar_colors, alpha=0.45, edgecolor=bar_colors,
                            linewidth=1.3, hatch="////",
                            error_kw={"ecolor": "#555555", "elinewidth": 1.1})
        bars_latest = ax.bar(x + width / 2, latest_means, width, yerr=latest_stdev, capsize=4,
                              color=bar_colors, edgecolor="white", linewidth=0.6,
                              error_kw={"ecolor": "#555555", "elinewidth": 1.1})

        ax.set_xticks(list(x))
        ax.set_xticklabels([platform_label(p) for p in present_platforms])
        ax.set_ylabel("time (ms)")
        ymax = max((base_means + base_stdev).max(), (latest_means + latest_stdev).max())
        ax.set_ylim(0, ymax * 1.28)
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}" if v >= 10 else f"{v:.1f}"))
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="y", color="#dddddd", linewidth=0.7, zorder=0)
        ax.set_axisbelow(True)

        for rect, m, s in zip(bars_base, base_means, base_stdev):
            label = f"{m:,.0f}" if m >= 10 else f"{m:.2f}"
            ax.text(rect.get_x() + rect.get_width() / 2, m + s + ymax * 0.015,
                     label, ha="center", va="bottom", fontsize=8.5, color="#555555")
        for rect, m, s in zip(bars_latest, latest_means, latest_stdev):
            label = f"{m:,.0f}" if m >= 10 else f"{m:.2f}"
            ax.text(rect.get_x() + rect.get_width() / 2, m + s + ymax * 0.015,
                     label, ha="center", va="bottom", fontsize=9, fontweight="bold", color="#222222")

        for i in range(n):
            if base_means[i] == 0:
                continue
            pct = (latest_means[i] - base_means[i]) / base_means[i] * 100.0
            sign = "+" if pct >= 0 else "−"
            color = "#B00020" if pct > 1 else ("#1A7F37" if pct < -1 else "#666666")
            ax.text(x[i], -ymax * 0.07, f"{sign}{abs(pct):.0f}%", ha="center", va="top",
                    fontsize=9, fontweight="bold", color=color, transform=ax.transData)

        legend_handles = [
            plt.Rectangle((0, 0), 1, 1, facecolor="none", edgecolor="#444444", hatch="////",
                           linewidth=1.3, label=f"baseline ({args.baseline_label})"),
            plt.Rectangle((0, 0), 1, 1, facecolor="#444444", edgecolor="white",
                           label=f"latest ({args.latest_label})"),
        ]
        ax.legend(handles=legend_handles, loc="upper left", frameon=False, fontsize=9)

        plt.tight_layout(rect=[0, 0.03, 1, 0.94])
        path = os.path.join(args.out_dir, f"{slugify(metric)}_vs_baseline.png")
        plt.savefig(path, dpi=180, facecolor="white")
        plt.close(fig)
        print("saved", path)
        any_written = True

    if not any_written:
        print("error: no charts were produced -- check metric names and platform artifact names", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
