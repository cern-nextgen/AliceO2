---
name: run-standalone-benchmark
description: Build the ALICE O2 standalone benchmark in non-deterministic mode and run the single-50kHz benchmark, on an NVIDIA GPU, an AMD GPU or the CPU. Use when asked to benchmark, measure performance, or run a non-deterministic build of the O2 standalone.
---

**Owned by the `build-verify` subagent** — delegate to that agent rather than running this skill directly from the main thread or another agent.

## Run

One command loads the modules, configures, builds and runs. It works from any directory inside the repository. Run it in the background or with a 600000 ms timeout:

```bash
bash "$(git rev-parse --show-toplevel)/.claude/scripts/standalone.sh" benchmark [backend=...] [target=...] [events=...] [memSize=...] [-- extra ca arguments]
```

| parameter | default | meaning |
|---|---|---|
| `backend` | `auto` | `auto`, `cuda`, `hip` or `cpu` |
| `target` | detected | CUDA compute capability (`89`, `90`, `120`) or AMD architecture (`gfx942`, `gfx1100`); separate several with `;` and quote the argument. The GPU parameters are optimized for the first one only, so put the GPU you run on first |
| `events` | `single-50kHz` | name inside `/root/standalone/events` (override with `O2_EVENTS_DIR`), or an absolute path. A missing `o2-simple`, `single-50kHz`, `20kHz`, `30kHz` or `50kHz` is downloaded to `/scratch/events` |
| `memSize` | `9000000000`, `32000000000` on the CPU | bytes |

Relative paths are resolved against the current directory; an `events` value without `/` is a name. Environment variables: `O2_SCRATCH` (build and log directory, default `/scratch/o2-standalone`), `O2_DOWNLOAD_DIR` (where downloads go, default `/scratch`), `ROCM_PATH` (where to look for `amd-smi` if it isn't on `PATH`, default `/opt/rocm`).

Extra `ca` arguments go after `--` and are appended last, e.g. `-- --runs 10 --debug 2` (the default is `--debug 1`).

`auto` detects the GPU of this machine (`.claude/scripts/detect_backend.sh` in the repository). If detection fails, report the message instead of falling back to another backend. A `target` that doesn't match the local GPU only tests compilation, the run will fail.

## Results

Each step prints `PASS: ...`, and the first failure prints `FAIL: ...` and exits non-zero. Everything is in `/scratch/o2-standalone/<backend>[-<target>]-nondet/`: `module.log`, `cmake-configure.log`, `cmake-build.log` and `run.log`, which holds the benchmark times (the logs of the previous run are in `previous/`). If it crashes, don't retry blindly, but report the exact error and ask before re-running.

The results are not verified, as the benchmark is non-deterministic. For verification, see the `run-standalone-verify` skill.
