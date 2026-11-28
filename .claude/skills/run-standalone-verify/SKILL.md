---
name: run-standalone-verify
description: Build the ALICE O2 standalone benchmark in deterministic mode and verify results against the reference output. Use when asked to verify, check correctness, or run a deterministic build of the O2 standalone benchmark.
---

**Owned by the `build-verify` subagent** — delegate to that agent rather than running this skill directly from the main thread or another agent.

[Run these 5 commands first, exactly as written, and use their output where each is named below. Run them one per call, or all in one Bash call joined with &&.]
1. `module load ninja/fortran-v1.11.1.g9-15 Vc/1.4.5-10 boost/v1.83.0-alice2-57 fmt/11.1.2-14 CMake/v3.31.6-10 ms_gsl/4.2.1-3 TBB/v2022.3.0-3 ROOT/v6-36-04-alice9-15 ONNXRuntime/v1.22.0-71 GLFW/3.3.2-25`
2. For `backend=cuda` (default, targets the machine's NVIDIA GPU): `cmake -B /scratch/build -DENABLE_CUDA=1 -DENABLE_HIP=0 -DCUDA_COMPUTETARGET=90 -DGPUCA_DETERMINISTIC_MODE=GPU -DCMAKE_INSTALL_PREFIX=/scratch /root/alice/O2/GPU/GPUTracking/Standalone > /scratch/cmake-configure.log`
   For `backend=hip` (targets the machine's AMD MI300X, gfx942): `cmake -B /scratch/build -DENABLE_CUDA=0 -DENABLE_HIP=1 -DHIP_AMDGPUTARGET=gfx942 -DGPUCA_DETERMINISTIC_MODE=GPU -DCMAKE_INSTALL_PREFIX=/scratch /root/alice/O2/GPU/GPUTracking/Standalone > /scratch/cmake-configure.log`
3. `cmake --build /scratch/build --target install -j8 > /scratch/cmake-build.log`
4. `cd /scratch && /scratch/ca -e o2-simple -g --seed 0 --memSize 6000000000 --sync --runs 1 --RTCenable --PROCdeterministicGPUReconstruction 1 --RTCoptSpecialCode 1 --debug 6 > /scratch/run-deterministic.log`
5. `cmp /scratch/GPU.out /root/alice/o2-simple-GPU-new.out || true`

Build and run the deterministic configuration, then compare output against the reference file to confirm correctness. The logs of the cmake commands are written to `/scratch/cmake-configure.log` and `/scratch/cmake-build.log`. The logs of the run are written to `/scratch/run-deterministic.log`. They should end with `CUDA Uninitialized` (cuda backend) or the equivalent clean HIP teardown message (hip backend), and contain no `std::bad_alloc`, `Aborted`, `CUDA Error`, or `HIP Error`. If it crashes, don't retry blindly, but report the exact error and ask before re-running. The reconstructed tracks are written to `/scratch/GPU.out`, and the reference output file can be set with the argument `reference` of this skill. The two files should be identical. Use the following defaults for the parameters: `backend=cuda`, `memSize=6000000000`, `events=o2-simple`, `reference=/root/alice/o2-simple-GPU-new.out`. The argument `events` (input data) and `reference` (reference output for given input data) need to match each other. You can override these defaults by providing arguments to the skill, e.g. pass `backend=hip` to build against the AMD GPU instead. Deterministic mode is cross-backend: when everything is set up correctly, `cuda` and `hip` builds produce byte-identical `GPU.out` against the same reference, so a mismatch on either backend is a real bug, not an expected backend difference. `/root/alice/o2-simple-GPU-new.out` is the current reference (regenerated after recent commits changed the expected output); the older `/root/alice/o2-simple-GPU.out` is stale — don't use it unless explicitly asked to compare against pre-change behavior. For benchmarking, see the `run-standalone-benchmark` skill.

## Load environment modules

[output of command 1, `module load ninja/fortran-v1.11.1.g9-15 Vc/1.4.5-10 boost/v1.83.0-alice2-57 fmt/11.1.2-14 CMake/v3.31.6-10 ms_gsl/4.2.1-3 TBB/v2022.3.0-3 ROOT/v6-36-04-alice9-15 ONNXRuntime/v1.22.0-71 GLFW/3.3.2-25`]

## CMake configure (deterministic mode)

[output of command 2 for the selected `backend` (default cuda): `cmake -B /scratch/build -DENABLE_CUDA=1 -DENABLE_HIP=0 -DCUDA_COMPUTETARGET=90 -DGPUCA_DETERMINISTIC_MODE=GPU -DCMAKE_INSTALL_PREFIX=/scratch /root/alice/O2/GPU/GPUTracking/Standalone > /scratch/cmake-configure.log`, or for `backend=hip`: `cmake -B /scratch/build -DENABLE_CUDA=0 -DENABLE_HIP=1 -DHIP_AMDGPUTARGET=gfx942 -DGPUCA_DETERMINISTIC_MODE=GPU -DCMAKE_INSTALL_PREFIX=/scratch /root/alice/O2/GPU/GPUTracking/Standalone > /scratch/cmake-configure.log`]

## CMake build

[output of command 3, `cmake --build /scratch/build --target install -j8 > /scratch/cmake-build.log`]

## Run (deterministic mode to verify results)

[output of command 4, `cd /scratch && /scratch/ca -e o2-simple -g --seed 0 --memSize 6000000000 --sync --runs 1 --RTCenable --PROCdeterministicGPUReconstruction 1 --RTCoptSpecialCode 1 --debug 6 > /scratch/run-deterministic.log`]

## Verify results (deterministic mode)

[output of command 5, `cmp /scratch/GPU.out /root/alice/o2-simple-GPU-new.out || true`]
