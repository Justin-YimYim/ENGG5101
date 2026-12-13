#!/usr/bin/env bash
# Build and run native C defaults; statistics include initialization (no ROI).
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
sha=71544177c34148ea68e2fdbfcf52e6e18ad617c7
jobs=2 benchmark=mixed policy=srrip-stream install=0 all=0 prepare=0 update=0
workload_args=()
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }
usage() {
    cat <<'HELP'
Usage: setup_and_run.sh [options] [-- workload arguments...]
  --install-deps       Opt in to apt update/install (root or sudo)
  --jobs N             Positive build parallelism (default: 2; needs ample RAM)
  --benchmark NAME     stream, mixed (default), phase
  --policy NAME        lru, bip, srrip, ship-pc, lru-stream, srrip-stream (default),
                       bip-stream, ship-pc-stream
  --all                Run original 12 combinations sequentially; no workload args
  --prepare-only       Offline overlay update of an existing checkout; no build/run
  --update-overlay     Explicitly replace listed managed files/marked registration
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
        --prepare-only) prepare=1; shift ;;
        --update-overlay) update=1; shift ;;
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
case $policy in lru|bip|srrip|ship-pc|lru-stream|srrip-stream|bip-stream|ship-pc-stream) ;; *) die 'Invalid policy' ;; esac
(( !all || ${#workload_args[@]} == 0 )) || die '--all cannot take workload arguments'
(( !prepare || !install )) || die '--prepare-only cannot install dependencies'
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
required=(git python3)
if ((!prepare)); then required+=(gcc g++ m4 scons pkg-config tee); fi
for cmd in "${required[@]}"; do
    command -v "$cmd" >/dev/null || die "Missing $cmd; retry with --install-deps"
done
gem5="$root/.work/gem5"
if [[ ! -e $gem5 ]]; then
    ((!prepare)) || die '--prepare-only requires an existing pinned .work/gem5 checkout (no download performed)'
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
python3 - "$root" "$gem5" "$update" <<'PY'
import difflib
import pathlib
import re
import subprocess
import sys

root, gem5 = map(pathlib.Path, sys.argv[1:3])
update = sys.argv[3] == '1'
src = root / 'stream-policies'
dst = gem5 / 'src/mem/cache/replacement_policies'
if dst.resolve() != dst or not dst.is_dir():
    sys.exit('Error: overlay destination must be a real directory')
# Only these listed managed policy files and the two tests below may be replaced.
names = ['StreamPolicies.py', 'stream_detector.hh', 'stream_training.hh',
         'stream_training.cc', 'stream_lru_rp.hh', 'stream_lru_rp.cc',
         'stream_srrip_rp.hh', 'stream_srrip_rp.cc', 'stream_bip_rp.hh',
         'stream_bip_rp.cc', 'stream_ship_pc_rp.hh', 'stream_ship_pc_rp.cc']
begin = '# BEGIN ENGG5101 STREAM POLICIES'
end = '# END ENGG5101 STREAM POLICIES'
block = """# BEGIN ENGG5101 STREAM POLICIES
SimObject('StreamPolicies.py', sim_objects=['StreamSRRIPRP', 'StreamLRURP', 'StreamBIPRP', 'StreamSHiPPCRP'])
Source('stream_training.cc')
Source('stream_lru_rp.cc')
Source('stream_srrip_rp.cc')
Source('stream_bip_rp.cc')
Source('stream_ship_pc_rp.cc')
GTest('ship_rp.test', 'ship_rp.test.cc', 'ship_rp.cc', 'brrip_rp.cc',
      '../../packet.cc', '../../../sim/bufval.cc', '../../../base/random.cc', with_tag('gem5 simobject'))
GTest('stream_policies.test', 'stream_policies.test.cc', 'stream_training.cc',
      'stream_lru_rp.cc', 'stream_srrip_rp.cc', 'stream_bip_rp.cc',
      'stream_ship_pc_rp.cc', 'lru_rp.cc', 'bip_rp.cc', 'brrip_rp.cc',
      'ship_rp.cc', '../../packet.cc', '../../../sim/bufval.cc', '../../../base/random.cc',
      '../../../base/statistics.cc', '../../../base/stats/info.cc',
      '../../../base/stats/storage.cc', '../../../sim/root.cc',
      '../../../base/time.cc', '../../../base/hostinfo.cc',
      '../../../sim/core.cc', '../../../base/output.cc',
      '../../../sim/globals.cc', '../../../sim/tags.cc',
      with_tag('gem5 simobject'))
# END ENGG5101 STREAM POLICIES"""

def fail(message):
    sys.exit('Error: ' + message + '; resolve manually before retrying')

script = dst / 'SConscript'
if script.is_symlink() or not script.is_file():
    fail('SConscript must be a regular file')
text = script.read_bytes().decode()
if text.count(begin) != text.count(end) or text.count(begin) > 1:
    fail('Malformed stream registration markers')
if begin in text:
    start, stop = text.index(begin), text.index(end) + len(end)
    if start >= stop - len(end):
        fail('Reversed stream registration markers')
    if text[start:stop] != block and not update:
        fail('Conflicting stream registration block; use --update-overlay to replace it')
    outside = text[:start] + text[stop:]
    registration = text[:start] + block + text[stop:]
else:
    outside = text
    registration = text + '\n' + block + '\n'
if re.search(r'StreamPolicies|Stream(?:SRRIP|LRU|BIP|SHiPPC)RP|'
             r'stream_(?:training|lru_rp|srrip_rp|bip_rp|ship_pc_rp)\.cc|'
             r'(?:ship_rp|stream_policies)\.test', outside):
    fail('Unmarked duplicate policy/test registration')
payload = {name: (src / name).read_bytes() for name in names}
payload.update({name: (root / 'tests' / name).read_bytes()
                for name in ('ship_rp.test.cc', 'stream_policies.test.cc')})
# Compare the entire target to pinned upstream or its exact two-line correction.
# Never overwrite unrelated SHiP edits, even with --update-overlay.
rel = 'src/mem/cache/replacement_policies/ship_rp.cc'
upstream = subprocess.check_output(['git', '-C', str(gem5), 'show', 'HEAD:' + rel])
old = upstream.decode()
replacements = (
    ('if (casted_replacement_data->wasReReferenced()) {',
     'if (!casted_replacement_data->wasReReferenced()) {'),
    ('SHCT[getSignature(pkt)]++;',
     'SHCT[casted_replacement_data->getSignature()]++;'),
)
fixed = old
for before, after in replacements:
    if fixed.count(before) != 1:
        fail('Unexpected pinned upstream SHiP source')
    fixed = fixed.replace(before, after)
patch = ''.join(difflib.unified_diff(old.splitlines(True), fixed.splitlines(True),
                fromfile='a/' + rel, tofile='b/' + rel)).encode()
if patch != (root / 'patches/ship-pr3781.patch').read_bytes():
    fail('SHiP patch differs from the exact pinned two-line correction')
ship = dst / 'ship_rp.cc'
if ship.is_symlink() or not ship.is_file() or ship.read_bytes() not in (upstream, fixed.encode()):
    fail('Unexpected SHiP target; expected pinned upstream or exact patched source')
# Validate every file before any writes; explicit updates copy current source bytes.
for name, data in payload.items():
    target = dst / name
    if target.is_symlink() or (target.exists() and not target.is_file()):
        fail(f'Invalid overlay destination {target}')
    if target.exists() and target.read_bytes() != data:
        if not update:
            fail(f'Conflicting overlay file {target}; use --update-overlay for managed policy/test files')
for name, data in payload.items():
    target = dst / name
    if not target.exists() or target.read_bytes() != data:
        target.write_bytes(data)
if ship.read_bytes() != fixed.encode():
    ship.write_bytes(fixed.encode())
if registration != text:
    script.write_bytes(registration.encode())
print('Prepared stream policy overlay and production GTests.')
PY
if ((prepare)); then
    printf 'Prepare-only complete; no compilation or benchmark execution.\n'
    exit 0
fi
# Reserve unique run output and compile only after overlay preparation succeeds.
[[ ! -L $root/results ]] || die 'Results directory must not be a symlink'
mkdir -p -- "$root/results" "$root/.work/bin"
run_root=$(mktemp -d "$root/results/$(date -u +%Y%m%dT%H%M%SZ)-$$-XXXXXX")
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
