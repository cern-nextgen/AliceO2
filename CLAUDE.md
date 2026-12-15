This is the main repository of the ALICE Experiment Simulation, Reconstruction and Analysis Framework.

Skills specific to developing code for this repository can be found in the
`.skills/` folder of this project.

Additional skills and subagents may also exist under `.claude/`
(`.claude/skills/`, `.claude/agents/`) — these are local, not necessarily
committed yet, and separate from the ones in `.skills/`.

For work on `GPU/GPUTracking/SectorTracker` specifically (the `TrackletConstructor`,
`TrackletSelector`, `ExtrapolationTracking` kernels), start with the
`sectortracker-context` skill instead of re-locating source files, thesis
sections, or past findings from scratch.

## Storage on the development nodes

- `/shared` persists across sessions, resumes and node/GPU changes. Notes, findings, reproduction
  instructions and fetched CI artifacts go here (`/shared/gpu-notes/`, `/shared/ci-artifacts/`).
- `/scratch` is wiped when the node changes or the machine shuts down. Builds, run logs, downloaded
  events and test copies of the source go here and are discarded.
- A finding is not finished until it is written to `/shared/gpu-notes/`.

## Workstreams

The work alternates between the streams below. Use one session per stream, named after it.
Streams that need a node with a specific GPU say so.

**At the start of a session:** if the session name or the user's first message names a stream
(session name column), read everything in its "Read first" column before the first reply, then
state which stream you are in and what the notes list as open. Do not read the other streams' notes
unless the task needs them. If neither names a stream, ask which one.

| Stream | Session name | Goal | Read first | Node |
|---|---|---|---|---|
| Sector tracker development | `sector-tracker` | Optimize `TrackletConstructor`, `TrackletSelector`, `ExtrapolationTracking` | `sectortracker-context` skill; `/shared/gpu-notes/{TrackletConstructor,TrackletSelector,ExtrapolationTracking}.md` | any GPU |
| Benchmark CI | `benchmark-ci` | `.github/workflows/standalone-benchmark.yml`: fetch, compare and plot runs | `/shared/gpu-notes/CI.md`; `fetch-benchmark-artifacts`, `plot-benchmark-comparison` skills | any |
| Performance monitoring CI | `perf-monitoring-ci` | Regression monitoring of the benchmark over commits | `/shared/gpu-notes/CI.md`; workflow files in `.github/` | any |
| Autotuning | `autotuning` | `GPUParameters.csv` / `GPUTPCParameters.csv` tuning, tuner repo `/root/alice/O2GPU-autotuner`, `autotune-gpu-parameters.yml` | `/shared/gpu-notes/autotuning.md`; tuner repo README | the GPU being tuned |
| AMD compiler / kernel faults | `amd-kernel-faults` | Reproduce and isolate crashes in AMD builds (e.g. `GPUTPCGMMergerTrackFit_rebuild` on MI300X) | `/shared/gpu-notes/GPUTPCGMMergerTrackFit_rebuild.md` | MI300X (reproduces only there so far) |

Rules that apply to every stream:

- Build and verify with the `run-standalone-verify` and `run-standalone-benchmark` skills; do not
  start builds or long runs that were not asked for.
- Leave your changes unstaged and uncommitted. The user does all git commits and pushes.
- Do not touch the working tree for experiments: use a `git archive` copy or a worktree under `/scratch`.
- Long, noisy, mechanical work (artifact download, builds, run loops) goes to a subagent; diagnosis and
  design stay in the session.
- Before ending a session on a stream, append a dated entry to that stream's notes: what was found, what
  is untested, how to reproduce.

