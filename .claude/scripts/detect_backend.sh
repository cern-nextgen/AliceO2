#!/usr/bin/env bash
# Detects the GPU backend of this machine and prints shell assignments for eval.
# Usage: detect_backend.sh [backend=auto|cuda|hip|cpu] [target=<89|90|120|gfx942|...>[;...]]
set -euo pipefail

die() {
  echo "detect_backend: $*" >&2
  exit 1
}

backend=auto
target=""
for arg in "$@"; do
  case "$arg" in
    backend=*) backend=${arg#backend=} ;;
    target=*) target=${arg#target=} ;;
    *) die "unknown argument '$arg'" ;;
  esac
done

amd_smi=$(command -v amd-smi || true)
rocm_path=${ROCM_PATH:-/opt/rocm}
if [[ -z $amd_smi && -x $rocm_path/bin/amd-smi ]]; then
  amd_smi=$rocm_path/bin/amd-smi
fi

if [[ $backend == auto ]]; then
  has_nvidia=0
  has_amd=0
  command -v nvidia-smi > /dev/null && has_nvidia=1
  [[ -n $amd_smi ]] && has_amd=1
  if ((has_nvidia && has_amd)); then
    die "found both NVIDIA and AMD tools, pass backend=cuda or backend=hip"
  elif ((has_nvidia)); then
    backend=cuda
  elif ((has_amd)); then
    backend=hip
  elif [[ -e /dev/kfd ]]; then
    die "/dev/kfd exists but amd-smi was not found, add ROCm to PATH or pass backend= and target="
  else
    backend=cpu
  fi
  [[ $backend == cpu && -n $target ]] && die "target= given but no GPU found, pass backend= too"
fi

# The GPU parameters are optimized for one architecture only, so auto-detection must be unambiguous
require_single() {
  [[ $1 != *\;* ]] || die "found several GPU architectures ($1), pass target= for the GPU you run on"
}

case "$backend" in
  cuda)
    if [[ -z $target ]]; then
      command -v nvidia-smi > /dev/null || die "nvidia-smi not found, pass target="
      caps=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader) || die "nvidia-smi failed: $caps"
      target=$(tr -d '. ' <<< "$caps" | sort -un | paste -sd';' -)
      require_single "$target"
    fi
    [[ $target =~ ^[0-9]+(\;[0-9]+)*$ ]] || die "invalid CUDA target '$target'"
    cmake_args=(-DENABLE_CUDA=1 -DENABLE_HIP=0 "-DCUDA_COMPUTETARGET=$target")
    ca_flag=-g
    output_file=GPU.out
    done_marker="CUDA Uninitialized"
    ;;
  hip)
    if [[ -z $target ]]; then
      [[ -n $amd_smi ]] || die "amd-smi not found, pass target="
      asics=$("$amd_smi" static --asic) || die "amd-smi failed: $asics"
      target=$(sed -n 's/^ *TARGET_GRAPHICS_VERSION: *//p' <<< "$asics" | sort -u | paste -sd';' -)
      [[ -n $target ]] || die "amd-smi reports no GPU architecture"
      require_single "$target"
    fi
    [[ $target =~ ^gfx[0-9a-f]+(\;gfx[0-9a-f]+)*$ ]] || die "invalid HIP target '$target'"
    cmake_args=(-DENABLE_CUDA=0 -DENABLE_HIP=1 "-DHIP_AMDGPUTARGET=$target")
    ca_flag=-g
    output_file=GPU.out
    done_marker="HIP Uninitialized"
    ;;
  cpu)
    [[ -z $target ]] || die "backend=cpu takes no target"
    cmake_args=(-DENABLE_CUDA=0 -DENABLE_HIP=0)
    ca_flag=-c
    output_file=CPU.out
    done_marker=""
    ;;
  *) die "unknown backend '$backend'" ;;
esac

build_tag=$backend${target:+-${target//;/_}}

printf 'BACKEND=%q\n' "$backend"
printf 'TARGET=%q\n' "$target"
printf 'BUILD_TAG=%q\n' "$build_tag"
printf 'CMAKE_BACKEND_ARGS=('
printf ' %q' "${cmake_args[@]}"
printf ' )\n'
printf 'CA_FLAG=%q\n' "$ca_flag"
printf 'OUTPUT_FILE=%q\n' "$output_file"
printf 'DONE_MARKER=%q\n' "$done_marker"
