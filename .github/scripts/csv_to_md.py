# python3 csv_to_md.py --baseline baseline/nvidia-l40s-artifact/summary_profiler_nvidia-l40s.csv --current artifacts/nvidia-l40s-artifact/summary_profiler_nvidia-l40s.csv --alpha 0.05

import argparse
import csv
import math
import tabulate as tab
from scipy.stats import t as t_dist

parser = argparse.ArgumentParser()
parser.add_argument('-b', '--baseline', required=True, help='Baseline CSV file')
parser.add_argument('-c', '--current', required=True, help='Current CSV file')
parser.add_argument('--alpha', type=float, default=0.05, help='Significance level (default 0.05 -> 95%% CI)')
args = parser.parse_args()

def get_2d_list(csv_filename):
  with open(csv_filename) as csv_file:
    csv_reader = csv.reader(csv_file)
    next(csv_reader)
    return [[str(name), float(mean), float(stdev), int(count), int(runs)] for name, mean, stdev, count, runs in csv_reader]

table_baseline = get_2d_list(args.baseline)
table_current = get_2d_list(args.current)
dict_baseline = {row[0]: row[1:] for row in table_baseline}
dict_current = {row[0]: row[1:] for row in table_current}
all_names = [row[0] for row in table_baseline] + [name for name in dict_current if name not in dict_baseline]

def welch(x, sx, m, y, sy, n):
  """Welch's t-test for difference of means d = x - y.

  x, sx, m: mean, stdev, sample size of "current"
  y, sy, n: mean, stdev, sample size of "baseline"

  Returns d, se, t, nu, ci_half_width
  """
  d = x - y
  if m < 2 or n < 2:
    return d, 0.0, 0.0, 0.0, 0.0
  var_x = sx**2 / m
  var_y = sy**2 / n
  se = math.sqrt(var_x + var_y)
  if se == 0.0:
    return d, 0.0, 0.0, float(m + n - 2), 0.0
  t = d / se
  nu = (var_x + var_y)**2 / (var_x**2 / (m - 1) + var_y**2 / (n - 1))
  t_star = t_dist.ppf(1.0 - args.alpha / 2.0, nu)
  ci_half_width = t_star * se
  return d, se, t, nu, ci_half_width

def get_emoji(d, ci_half_width):
  ci_low = d - ci_half_width
  ci_high = d + ci_half_width
  if ci_low > 0:
    return ':red_circle:'
  elif ci_high < 0:
    return ':green_circle:'
  else:
    return ':white_circle:'

table = []
for name in all_names:
  in_baseline = name in dict_baseline
  in_current = name in dict_current
  if in_baseline and in_current:
    baseline_mean, baseline_stdev, baseline_count, baseline_runs = dict_baseline[name]
    mean, stdev, count, runs = dict_current[name]
    d, se, t, nu, ci_half_width = welch(mean, stdev, runs, baseline_mean, baseline_stdev, baseline_runs)
    emoji = get_emoji(d, ci_half_width)
    ci_low = d - ci_half_width
    ci_high = d + ci_half_width
    row = [
      name,
      int(mean),
      f'{stdev:.2f}',
      count,
      runs,
      int(baseline_mean),
      f'{baseline_stdev:.2f}',
      baseline_count,
      baseline_runs,
      f'{d:.2f}',
      f'[{ci_low:.2f}, {ci_high:.2f}]',
      emoji,
    ]
    sort_key = mean
  elif in_current:
    mean, stdev, count, runs = dict_current[name]
    row = [name, int(mean), f'{stdev:.2f}', count, runs, '-', '-', '-', '-', '-', '-', ':new:']
    sort_key = mean
  else:
    baseline_mean, baseline_stdev, baseline_count, baseline_runs = dict_baseline[name]
    row = [name, '-', '-', '-', '-', int(baseline_mean), f'{baseline_stdev:.2f}', baseline_count, baseline_runs, '-', '-', ':wastebasket:']
    sort_key = baseline_mean
  table.append(row + [sort_key])

table.sort(key = lambda row: row[-1], reverse=True)
table = [row[:-1] for row in table]

confidence_pct = int(round((1.0 - args.alpha) * 100))
header = [
  'name',
  'mean (\u03BCs)',
  'stdev \u03C3',
  'count',
  'runs',
  'mean (base)',
  'stdev (base)',
  'count (base)',
  'runs (base)',
  'diff \u0394',
  f'{confidence_pct}% CI (\u0394)',
  '',
]
print(tab.tabulate(table, header, tablefmt="github"))