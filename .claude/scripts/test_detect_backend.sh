#!/usr/bin/env bash
# Tests detect_backend.sh against mocked GPU tools.
set -euo pipefail

script=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/detect_backend.sh
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

failures=0
# run_case <name> <expected substring> <nvidia-smi body|-> <amd-smi body|-> [args...]
run_case() {
  local name=$1 expected=$2 nvidia=$3 amd=$4
  shift 4
  local bin=$tmp/$name
  mkdir -p "$bin"
  for tool in bash tr sort paste sed dirname; do
    ln -s "$(command -v $tool)" "$bin/$tool"
  done
  [[ $nvidia == - ]] || printf '#!/usr/bin/env bash\n%s\n' "$nvidia" > "$bin/nvidia-smi"
  [[ $amd == - ]] || printf '#!/usr/bin/env bash\n%s\n' "$amd" > "$bin/amd-smi"
  chmod -f +x "$bin/nvidia-smi" "$bin/amd-smi" 2> /dev/null || true
  local out
  out=$(PATH=$bin ROCM_PATH=$bin/no-rocm "$bin/bash" "$script" "$@" 2>&1) || true
  if [[ $out == *"$expected"* ]]; then
    echo "ok   $name"
  else
    echo "FAIL $name: expected '$expected', got:"
    echo "$out"
    failures=$((failures + 1))
  fi
}

# asics <gfx version>...: body of a mocked amd-smi printing one GPU per argument
asics() {
  local body="" i=0 version
  for version in "$@"; do
    body+="printf 'GPU: $i\n    ASIC:\n        MARKET_NAME: Mock\n        TARGET_GRAPHICS_VERSION: $version\n'"$'\n'
    i=$((i + 1))
  done
  echo "$body"
}

run_case nvidia "BUILD_TAG=cuda-90" 'echo 9.0' -
run_case nvidia_same "BUILD_TAG=cuda-89" 'printf "8.9\n8.9\n"' -
run_case nvidia_mixed "several GPU architectures" 'printf "12.0\n8.9\n"' -
run_case amd_mixed "several GPU architectures" - "$(asics gfx942 gfx1100)"
run_case nvidia_broken "nvidia-smi failed" 'echo "No devices were found"; exit 6' -
run_case amd "BUILD_TAG=hip-gfx942" - "$(asics gfx942 gfx942)"
run_case amd_broken "amd-smi failed" - 'echo "driver not loaded"; exit 1'
run_case amd_unknown "invalid HIP target" - "$(asics N/A)"
# found in ROCM_PATH although not on PATH
mkdir -p "$tmp/rocm/bin"
printf '#!/usr/bin/env bash\n%s\n' "$(asics gfx1100)" > "$tmp/rocm/bin/amd-smi"
chmod +x "$tmp/rocm/bin/amd-smi"
out=$(PATH=/usr/bin:/bin ROCM_PATH=$tmp/rocm bash "$script" backend=hip 2>&1) || true
if [[ $out == *"BUILD_TAG=hip-gfx1100"* ]]; then
  echo "ok   rocm_path"
else
  echo "FAIL rocm_path: $out"
  failures=$((failures + 1))
fi
run_case amd_no_gpu "reports no GPU" - 'true'
run_case both "found both" 'echo 9.0' "$(asics gfx942)"
run_case forced_cpu "BUILD_TAG=cpu" 'echo 9.0' - backend=cpu
run_case forced_target "BUILD_TAG=cuda-120" 'echo 9.0' - target=120
run_case cross_hip "BUILD_TAG=hip-gfx1100" - - backend=hip target=gfx1100
run_case bad_target "invalid HIP target" - - backend=hip target=90
# /dev/kfd cannot be mocked
[[ -e /dev/kfd ]] || run_case no_gpu "BUILD_TAG=cpu" - -

exit $((failures > 0))
