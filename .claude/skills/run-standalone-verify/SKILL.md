---
name: run-standalone-verify
description: Build the ALICE O2 standalone benchmark in deterministic mode and verify results against the reference output, on an NVIDIA GPU, an AMD GPU or the CPU. Use when asked to verify, check correctness, or run a deterministic build of the O2 standalone benchmark.
---

**Owned by the `build-verify` subagent** — delegate to that agent rather than running this skill directly from the main thread or another agent.

## Run

One command loads the modules, configures, builds, runs and compares. It works from any directory inside the repository. Run it in the background or with a 600000 ms timeout:

```bash
bash "$(git rev-parse --show-toplevel)/.claude/scripts/standalone.sh" verify [backend=...] [target=...] [events=...] [memSize=...] [reference=...] [-- extra ca arguments]
```

| parameter | default | meaning |
|---|---|---|
| `backend` | `auto` | `auto`, `cuda`, `hip` or `cpu` |
| `target` | detected | CUDA compute capability (`89`, `90`, `120`) or AMD architecture (`gfx942`, `gfx1100`); separate several with `;` and quote the argument. The GPU parameters are optimized for the first one only, so put the GPU you run on first |
| `events` | `o2-simple` | name inside `/root/standalone/events` (override with `O2_EVENTS_DIR`), or an absolute path. A missing `o2-simple`, `single-50kHz`, `20kHz`, `30kHz` or `50kHz` is downloaded to `/scratch/events` |
| `memSize` | `6000000000` | bytes |
| `reference` | `/root/alice/o2-simple-GPU.out` | reference output; it must match `events`. The same file serves GPU and CPU. If the default (override with `O2_REFERENCE`) is missing and `events=o2-simple`, it is downloaded to `/scratch/o2-simple-GPU.out` |

Relative paths are resolved against the current directory; an `events` value without `/` is a name. Environment variables: `O2_SCRATCH` (build and log directory, default `/scratch/o2-standalone`), `O2_DOWNLOAD_DIR` (where downloads go, default `/scratch`), `ROCM_PATH` (where to look for `amd-smi` if it isn't on `PATH`, default `/opt/rocm`).

Extra `ca` arguments go after `--` and are appended last, e.g. `-- --RECTPCextrapolationTracking 0`.

`auto` detects the GPU of this machine (`.claude/scripts/detect_backend.sh` in the repository). If detection fails, report the message instead of falling back to another backend. A `target` that doesn't match the local GPU only tests compilation, the run will fail.

Downloads are kept and reused, also when the file on the server changes. Delete the copy in `/scratch` to fetch it again.

## Results

Each step prints `PASS: ...`, and the first failure prints `FAIL: ...` and exits non-zero. Everything is in `/scratch/o2-standalone/<backend>[-<target>]-det/`: `module.log`, `cmake-configure.log`, `cmake-build.log`, `run.log` (those of the previous run are in `previous/`), and the output `install/GPU.out` (`install/CPU.out` for the CPU backend), which must be identical to the reference. If it crashes, don't retry blindly, but report the exact error and ask before re-running.

For benchmarking, see the `run-standalone-benchmark` skill.
