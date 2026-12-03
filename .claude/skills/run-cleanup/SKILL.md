---
name: run-cleanup
description: Clean the build files of O2 (deterministic and non-deterministic, all backends). Use when you want a new clean build.
---

**Owned by the `build-verify` subagent** — delegate to that agent rather than running this skill directly from the main thread or another agent.

Clean the files generated with the `run-standalone-verify` and `run-standalone-benchmark` skills. Each combination of backend, target and mode has its own directory, `/scratch/o2-standalone/<backend>[-<target>]-<det|nondet>`, so switching between them needs no cleanup.

Downloaded data is **kept**, as it is large and slow to fetch again: `/scratch/events/` and `/scratch/o2-simple-GPU.out`. Delete these only if the requester explicitly asks to remove the downloads or to fetch fresh data. If `O2_SCRATCH` was set, clean that directory instead of `/scratch/o2-standalone`.

## Clean up

Everything:

```bash
rm -rf /scratch/o2-standalone
```

Or, if the requester names one configuration, only its directory, e.g. `rm -rf /scratch/o2-standalone/cpu-det`.
