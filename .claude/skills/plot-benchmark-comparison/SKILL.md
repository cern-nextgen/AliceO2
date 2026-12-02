---
name: plot-benchmark-comparison
description: Render baseline-vs-latest comparison bar charts (one PNG per metric) from two commits' worth of standalone-benchmark.yml GPU artifacts. Use this whenever the user wants to visualize, plot, chart, or graph benchmark results across GPUs, compare a kernel's or the overall Wall time against a baseline commit, or asks something like "plot the last push against commit X", "chart GPUTPCTrackletSelector across the 5 GPUs", or "did this change help or hurt, show me a graph" — for any kernel/task name, not just the ones used as examples below.
---

Turn two commits' `standalone-benchmark.yml` artifacts into comparison bar charts: one PNG per metric, each showing all GPU platforms side by side with a baseline bar (hatched) next to a latest bar (solid), error bars from stdev, and a %-change annotation per platform. This is the plotting counterpart to the `fetch-benchmark-artifacts` skill — that skill gets the data onto disk and teaches you to read it by hand; this one is for when the user wants the comparison as a picture instead of a table.

## 1. Get both commits' artifacts on disk

Follow `fetch-benchmark-artifacts`'s own convention: artifacts live at `/shared/ci-artifacts/<short-sha>/`, one `<platform>-artifact/` subfolder per matrix GPU. **Delegate the download to the `ci-artifact-fetcher` subagent** for each commit that isn't already cached — check `ls /shared/ci-artifacts/<short-sha>/` first, since a prior fetch (by anyone, for any reason) is reusable. Resolve "latest push" / "the last run on branch X" the same way that skill does: `gh run list --workflow=standalone-benchmark.yml --branch <branch> --limit 5`, then confirm the run's `headSha` actually matches the commit you think it does before treating it as current — PR branches in this repo get cherry-picked onto a separate CI branch (e.g. `ngt-ci-pipeline` or `extrapolation-tracking`), so the commit with CI results often isn't the one checked out locally; match by commit message/diff, not by hash equality, when that happens.

You need two such directories: a baseline and a latest. If the user only names one commit ("plot the latest push"), ask what to compare it against, or use the branch's previous benchmarked commit if that's clear from context.

## 2. Pin down the exact metric name(s)

The script matches the `name` column of `summary_standalone_<platform>.csv` **exactly** — case and punctuation included (e.g. `TPC Sector Tracking (Tasks)` has a space and parentheses; `GPUTPCTrackletSelector` is one word, no spaces). If the user's wording doesn't look like it could be a literal row name, grep one platform's summary CSV first to get the exact string, rather than guessing and having the script silently skip it:

```
grep -i "<rough name>" /shared/ci-artifacts/<short-sha>/nvidia-h100-artifact/summary_standalone_nvidia-h100.csv
```

## 3. Run the script

```
python3 .claude/skills/plot-benchmark-comparison/scripts/plot_benchmark_comparison.py \
  --baseline /shared/ci-artifacts/<baseline-sha> --baseline-label <baseline-sha> \
  --latest   /shared/ci-artifacts/<latest-sha>   --latest-label   <latest-sha> \
  --metrics "GPUTPCExtrapolationTracking,GPUTPCTrackletSelector,TPC Sector Tracking (Tasks),Wall" \
  --out-dir <output-dir>
```

It installs `matplotlib`/`numpy` itself on first use if they're missing (on this Rocky Linux 9 box that's `dnf install -y python3-pip` then `pip install matplotlib numpy` — no venv on this machine, so it installs system-wide). `--platforms` defaults to the 5 GPU matrix jobs (`nvidia-h100,nvidia-rtx6000,nvidia-l40s,amd-mi300x,amd-w7900`) in that fixed order, which also fixes their colors (Okabe-Ito colorblind-safe palette) so a platform keeps the same color across every chart you generate — pass `--platforms` explicitly to add `cpu` or restrict to a subset. A metric or platform missing on either side is skipped with a warning rather than failing the whole run, since not every kernel runs identically on every backend.

Output is one `<metric-slug>_vs_baseline.png` per metric in `--out-dir`.

## 4. Where to put the output

If the user hasn't said where, and this session has already saved benchmark plots somewhere (check the conversation, or `ls -dt /root/alice/benchmark_plots 2>/dev/null`), reuse that directory without asking again. Otherwise ask once where they want the PNGs.

## 5. Look at what you made

Before telling the user it's done, `Read` each generated PNG back. A bad legend position, an overlapping footnote, or a clipped label is only obvious by looking at the rendered image — the script has no way to catch its own layout mistakes, and re-reading costs nothing compared to shipping a chart with text cut off.
