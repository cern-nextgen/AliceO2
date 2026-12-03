#!/usr/bin/env bash
# Builds the O2 GPU standalone benchmark, then verifies its output (deterministic) or benchmarks it.
# Usage: standalone.sh verify|benchmark [backend=] [target=] [events=] [memSize=] [reference=] [-- extra ca arguments]
set -euo pipefail

# All paths are made absolute, as ca runs inside the install directory
script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source_dir=$(cd "$script_dir/../.." && pwd)/GPU/GPUTracking/Standalone
scratch=$(realpath -m "${O2_SCRATCH:-/scratch/o2-standalone}")
events_root=$(realpath -m "${O2_EVENTS_DIR:-/root/standalone/events}")
default_reference=$(realpath -m "${O2_REFERENCE:-/root/alice/o2-simple-GPU.out}")
download_dir=$(realpath -m "${O2_DOWNLOAD_DIR:-/scratch}")
download_url=https://cernbox.cern.ch/remote.php/dav/public-files/SfYXgQOHFga2w75
modules="ninja/fortran-v1.11.1.g9-15 Vc/1.4.5-10 boost/v1.83.0-alice2-57 fmt/11.1.2-14 CMake/v3.31.6-10 ms_gsl/4.2.1-3 TBB/v2022.3.0-3 ROOT/v6-36-04-alice9-15 ONNXRuntime/v1.22.0-71 GLFW/3.3.2-25"

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

# download <path below download_url> <destination>; the destination only appears once complete
download() {
  echo "downloading $download_url/$1 to $2"
  mkdir -p "$(dirname "$2")"
  curl -fsSL --retry 3 -o "$2.part" "$download_url/$1" || fail "download of $download_url/$1"
  mv "$2.part" "$2"
}

# download_events <o2-simple|50kHz>
download_events() {
  local target=$download_dir/events/$1 tmp
  [[ -d $target ]] && return
  download "events/$1.tar.xz" "$target.tar.xz"
  tmp=$(mktemp -d "$download_dir/events/extract.XXXXXX")
  tar -xf "$target.tar.xz" -C "$tmp" || fail "extracting $target.tar.xz"
  [[ -d $tmp/$1 ]] || fail "$target.tar.xz contains no directory $1, see $tmp"
  mv "$tmp/$1" "$target"
  rm -rf "$tmp" "$target.tar.xz"
}

mode=${1:-}
[[ $mode == verify || $mode == benchmark ]] || fail "first argument must be verify or benchmark"
shift

if [[ $mode == verify ]]; then
  events=o2-simple
  mem_size=6000000000
else
  events=50kHz
  mem_size=""
fi
reference=""
detect_args=()
extra_args=()
while (($#)); do
  case "$1" in
    backend=* | target=*) detect_args+=("$1") ;;
    events=*) events=${1#events=} ;;
    memSize=*) mem_size=${1#memSize=} ;;
    reference=*) reference=$(realpath -m "${1#reference=}") ;;
    --)
      shift
      extra_args=("$@")
      break
      ;;
    *) fail "unknown argument '$1'" ;;
  esac
  shift
done

detected=$(bash "$script_dir/detect_backend.sh" "${detect_args[@]}") || fail "backend detection"
eval "$detected"
# The CPU benchmark needs a much larger pool, up to 28 GB were measured for 50kHz
if [[ -z $mem_size ]]; then
  [[ $BACKEND == cpu ]] && mem_size=32000000000 || mem_size=9000000000
fi

events_name=$events
if [[ $events == */* ]]; then
  events=$(realpath -m "$events")
else
  events=$events_root/$events
fi
if [[ ! -d $events && ($events_name == o2-simple || $events_name == 50kHz) ]]; then
  download_events "$events_name"
  events=$download_dir/events/$events_name
fi
[[ -d $events ]] || fail "events directory $events not found"
if [[ $mode == verify ]]; then
  # Only the default reference for o2-simple can be downloaded
  if [[ -z $reference ]]; then
    reference=$default_reference
    if [[ ! -f $reference ]]; then
      [[ $events_name == o2-simple ]] || fail "reference $reference not found, pass reference= matching events=$events_name"
      reference=$download_dir/o2-simple-GPU.out
      [[ -f $reference ]] || download o2-simple-GPU.out "$reference"
    fi
  fi
  [[ -f $reference ]] || fail "reference $reference not found"
  dir=$scratch/$BUILD_TAG-det
  build_args=(-DGPUCA_DETERMINISTIC_MODE=GPU)
  run_args=(--runs 1 --RTCenable --PROCdeterministicGPUReconstruction 1 --RTCoptSpecialCode 1 --debug 6)
else
  dir=$scratch/$BUILD_TAG-nondet
  build_args=(-DGPUCA_DETERMINISTIC_MODE=OFF)
  run_args=(--debug 1)
fi
mkdir -p "$dir"
# Keep the logs of the previous run of this configuration
for log in module cmake-configure cmake-build run; do
  if [[ -f $dir/$log.log ]]; then
    mkdir -p "$dir/previous"
    mv -f "$dir/$log.log" "$dir/previous/$log.log"
  fi
done
echo "backend=$BACKEND target=${TARGET:-none} mode=$mode dir=$dir"

if ! type module > /dev/null 2>&1; then
  source /etc/profile.d/modules.sh
fi
set +u
module load $modules > "$dir/module.log" 2>&1 || fail "module load, see $dir/module.log"
set -u
echo "PASS: module load"

cmake -B "$dir/build" "${CMAKE_BACKEND_ARGS[@]}" "${build_args[@]}" -DCMAKE_INSTALL_PREFIX="$dir/install" "$source_dir" > "$dir/cmake-configure.log" 2>&1 || fail "cmake configure, see $dir/cmake-configure.log"
echo "PASS: cmake configure"
# The GPU parameters are optimized for the first target; a wrong one builds and runs, only slower
if [[ -n $TARGET ]]; then
  first_target=${TARGET%%;*}
  [[ $BACKEND == cuda ]] && first_target=sm_$first_target
  optimized=$(grep -E "Using optimized (CUDA|HIP) settings" "$dir/cmake-configure.log" || true)
  [[ $optimized == *"($first_target)"* ]] || fail "expected settings optimized for $first_target, cmake reports: ${optimized:-nothing}"
  echo "PASS: ${optimized#-- }"
fi
cmake --build "$dir/build" --target install -j8 > "$dir/cmake-build.log" 2>&1 || fail "cmake build, see $dir/cmake-build.log"
echo "PASS: cmake build"

cd "$dir/install"
rm -f "$OUTPUT_FILE"
command=(./ca -e "$events" --absoluteEventsDir "$CA_FLAG" --seed 0 --memSize "$mem_size" --sync "${run_args[@]}" "${extra_args[@]}")
echo "run: ${command[*]}"
"${command[@]}" > "$dir/run.log" 2>&1 || fail "ca exited with an error, see $dir/run.log"
if grep -qE 'std::bad_alloc|Aborted|CUDA Error|HIP Error' "$dir/run.log"; then
  fail "error in $dir/run.log"
fi
if [[ -n $DONE_MARKER ]] && ! grep -q "$DONE_MARKER" "$dir/run.log"; then
  fail "'$DONE_MARKER' missing in $dir/run.log"
fi
echo "PASS: run, log in $dir/run.log"

if [[ $mode == verify ]]; then
  cmp "$dir/install/$OUTPUT_FILE" "$reference" || fail "$dir/install/$OUTPUT_FILE differs from $reference"
  echo "PASS: $dir/install/$OUTPUT_FILE is identical to $reference"
fi
