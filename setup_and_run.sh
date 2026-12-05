#!/usr/bin/env bash
# Build and run native C defaults; statistics include initialization (no ROI).
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
sha=71544177c34148ea68e2fdbfcf52e6e18ad617c7
jobs=2 benchmark=mixed policy=srrip-stream install=0 all=0
workload_args=()
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }
usage() {
    cat <<'HELP'
Usage: setup_and_run.sh [options] [-- workload arguments...]
  --install-deps       Opt in to apt update/install (root or sudo)
  --jobs N             Positive build parallelism (default: 2; needs ample RAM)
  --benchmark NAME     stream, mixed (default), phase
  --policy NAME        lru, srrip, lru-stream, srrip-stream (default)
  --all                Run all 12 combinations sequentially; no workload args
  --help               Show help, including on unsupported platforms
For Ubuntu/WSL2 or native Linux x86_64 with the required dependencies.
Sources/build: .work/gem5; binaries: .work/bin. Each invocation preserves
prior output in results/<UTCtimestamp>-<pid>-<unique>/<benchmark>-<policy>/.
Without workload arguments, each benchmark uses its native C defaults.
HELP
}
# Help must work before platform checks, including on macOS.
for arg in "$@"; do
    [[ $arg == -- ]] && break
    if [[ $arg == --help || $arg == -h ]]; then usage; exit 0; fi
done
while (($#)); do
    case $1 in
        --install-deps) install=1; shift ;;
        --all) all=1; shift ;;
        --jobs|--benchmark|--policy)
            (($# >= 2)) || die "$1 requires a value"
            case $1 in
                --jobs) jobs=$2 ;; --benchmark) benchmark=$2 ;; --policy) policy=$2 ;;
            esac
            shift 2 ;;
        --) shift; workload_args=("$@"); break ;;
        *) die "Unknown option: $1 (see --help)" ;;
    esac
done
[[ $jobs =~ ^[1-9][0-9]*$ ]] || die '--jobs must be a positive integer'
case $benchmark in stream|mixed|phase) ;; *) die 'Invalid benchmark' ;; esac
case $policy in lru|srrip|lru-stream|srrip-stream) ;; *) die 'Invalid policy' ;; esac
(( !all || ${#workload_args[@]} == 0 )) || die '--all cannot take workload arguments'
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || die 'Requires Linux x86_64; macOS and ARM are unsupported'
if ((install)); then
    command -v apt-get >/dev/null || die '--install-deps requires apt-get'
    apt_cmd=(apt-get)
    if ((EUID != 0)); then
        command -v sudo >/dev/null || die 'Install sudo or run --install-deps as root'
        apt_cmd=(sudo apt-get)
    fi
    "${apt_cmd[@]}" update
    "${apt_cmd[@]}" install -y git build-essential m4 scons python3-dev zlib1g-dev pkg-config libprotobuf-dev protobuf-compiler libgoogle-perftools-dev
fi
for cmd in git gcc g++ m4 scons python3 pkg-config tee; do
    command -v "$cmd" >/dev/null || die "Missing $cmd; retry with --install-deps"
done
# Reserve a unique output directory before cloning or building; keep old runs.
[[ ! -L $root/results ]] || die 'Results directory must not be a symlink'
mkdir -p -- "$root/results"
run_root=$(mktemp -d "$root/results/$(date -u +%Y%m%dT%H%M%SZ)-$$-XXXXXX")
gem5="$root/.work/gem5"
mkdir -p -- "$root/.work/bin"
if [[ ! -e $gem5 ]]; then
    git init "$gem5"
    git -C "$gem5" remote add origin https://github.com/gem5/gem5.git
    git -C "$gem5" fetch --depth 1 origin "$sha"
    git -C "$gem5" checkout --detach FETCH_HEAD
else
    [[ ! -L $gem5 ]] || die 'Managed gem5 directory must not be a symlink'
    top=$(git -C "$gem5" rev-parse --show-toplevel) || die 'Existing .work/gem5 is not a checkout'
    [[ $top == "$gem5" ]] || die '.work/gem5 must be its own repository'
    [[ $(git -C "$gem5" rev-parse HEAD) == "$sha" ]] || die "Existing gem5 HEAD must be $sha; resolve manually (no reset performed)"
fi
# Validate every destination and registration before writing any overlay file.
python3 - "$root/stream-policies" "$gem5/src/mem/cache/replacement_policies" <<'PY'
import pathlib, re, sys
src, dst = map(pathlib.Path, sys.argv[1:])
names = ['StreamPolicies.py', 'stream_detector.hh', 'stream_training.hh',
         'stream_training.cc', 'stream_lru_rp.hh', 'stream_lru_rp.cc',
         'stream_srrip_rp.hh', 'stream_srrip_rp.cc']
begin = '# BEGIN ENGG5101 STREAM POLICIES'
end = '# END ENGG5101 STREAM POLICIES'
block = (begin + "\nSimObject('StreamPolicies.py', sim_objects=['StreamSRRIPRP', 'StreamLRURP'])\n"
         "Source('stream_training.cc')\nSource('stream_lru_rp.cc')\n"
         "Source('stream_srrip_rp.cc')\n" + end)
def fail(message):
    sys.exit('Error: ' + message + '; resolve manually before retrying')
script = dst / 'SConscript'
if script.is_symlink():
    fail('SConscript must not be a symlink')
text = script.read_text()
if text.count(begin) != text.count(end) or text.count(begin) > 1:
    fail('Malformed stream registration markers')
if begin in text:
    start, stop = text.index(begin), text.index(end) + len(end)
    if text[start:stop] != block:
        fail('Modified or malformed stream registration block')
    outside = text[:start] + text[stop:]
else:
    outside = text
if re.search(r'StreamPolicies|StreamSRRIPRP|StreamLRURP|stream_(?:training|lru_rp|srrip_rp)\.cc', outside):
    fail('Unmarked duplicate stream registration')
for name in names:
    source, target = src / name, dst / name
    if not source.is_file():
        fail(f'Missing source {source}')
    if target.is_symlink() or (target.exists() and
            (not target.is_file() or target.read_bytes() != source.read_bytes())):
        fail(f'Conflicting overlay file {target}')
for name in names:
    target = dst / name
    if not target.exists():
        target.write_bytes((src / name).read_bytes())
if begin not in text:
    script.write_text(text + '\n' + block + '\n')
PY
(cd -- "$gem5" && scons build/X86/gem5.opt -j"$jobs")
for name in stream mixed phase; do
    gcc -std=c11 -O2 -fno-unroll-loops -fno-tree-vectorize -static \
        "$root/microbenchmarks/$name.c" -o "$root/.work/bin/$name"
done
run_case() {
    local name=$1 replacement=$2 out="$run_root/$1-$2"
    mkdir -- "$out"
    local command=("$gem5/build/X86/gem5.opt" --outdir="$out" "$root/run_gem5.py"
        --benchmark "$name" --policy "$replacement" --binary "$root/.work/bin/$name")
    if ((${#workload_args[@]})); then
        command+=(--args "${workload_args[@]}")
    fi
    "${command[@]}" 2>&1 | tee "$out/run.log"
    [[ -s $out/stats.txt && -s $out/config.ini ]] || die "Missing stats/config output in $out"
    printf 'Completed: %s/stats.txt\n' "$out"
}
if ((all)); then
    for name in stream mixed phase; do
        for replacement in lru srrip lru-stream srrip-stream; do
            run_case "$name" "$replacement"
        done
    done
else
    run_case "$benchmark" "$policy"
fi
printf 'Finished. Statistics: %s/<benchmark>-<policy>/stats.txt\n' "$run_root"
