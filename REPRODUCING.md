# Building and testing the stream policies

[Project overview](README.md) · [Report figures and tables](results/revision-2/README.md) · [SPEC windows and scoring](results/spec-policy-evaluation/VALIDATION.md)

Run the examples from the repository root. Use an isolated checkout for new runs and keep the archived results unchanged. The two-core microbenchmark instructions are independent of SPEC.

This integration extends the existing single-core and two-core runners with
`bip-stream` and `ship-pc-stream`. Each performs the base reset once, then changes
only insertion priority for a high-confidence stream. Base RNG consumption,
hit/victim handling and SHiP signature/outcome training are retained. Disabled
or nontriggered guidance preserves the base policy's behavior.

`patches/ship-pr3781.patch` is the exact two-line shared SHiP correction:
invalidation detrains lines without reuse; hits credit the stored insertion
signature. SHCT width, mapping, fallback signature and invalidation scope stay
unchanged. Both SHiP-PC variants use this corrected shared implementation.

The new variants support baseline fill guidance only. Both runners reject
`--hit-feedback` or `--ignore-clean-evict` with either new variant, including
when `--disable-stream` is set. Existing LRU/SRRIP stream HF and CleanEvict
behavior and defaults are retained. Detector semantics are unchanged.
`streamOverrides` counts classifications; `actualInsertionChanges` counts
numeric priority changes, which can be fewer than classifications.

## Build the overlay

Prepare an existing pinned checkout without downloads, builds or benchmarks:

```bash
./setup_and_run.sh --prepare-only
# For an intentional update of an existing managed overlay:
./setup_and_run.sh --prepare-only --update-overlay
```

Default preparation refuses conflicting files. Explicit update replaces only
listed overlay policy headers/sources, the two production tests and the marked
SConscript block. It copies the current detector header without editing its
source. Unmarked registrations, symlinks and unexpected SHiP target bytes fail
before writes. The SHiP patch is idempotent and retains upstream copyright.
`--prepare-only` requires an existing checkout and rejects `--install-deps`.

Normal `setup_and_run.sh --policy bip-stream` retains the existing dependency,
download, build and native benchmark flow; dependency installation remains
opt-in. Its defaults remain `mixed`/`srrip-stream`, and `--all` still runs the
original 12 workload/policy combinations. Native C defaults and flags are
unchanged. For separate owner-managed compilation after preparation:

```bash
(cd .work/gem5 && scons build/X86/gem5.opt -j2)
(cd .work/gem5 && scons -j2 \
  build/X86/mem/cache/replacement_policies/ship_rp.test.opt \
  build/X86/mem/cache/replacement_policies/stream_policies.test.opt)
.work/gem5/build/X86/mem/cache/replacement_policies/ship_rp.test.opt
.work/gem5/build/X86/mem/cache/replacement_policies/stream_policies.test.opt
```

## Simulator examples

The first example uses a separately compiled workload. A whole-program run does not reproduce the pure kernel ROI. The last command launches simulations and requires the licensed assets and runtime paths described below.

```bash
.work/gem5/build/X86/gem5.opt --outdir=.work/publish/example-single \
  run_gem5.py --benchmark mixed --binary .work/bin/mixed --policy bip-stream
.work/gem5/build/X86/gem5.opt --outdir=.work/publish/help-two-core \
  run_gem5_multicore.py --help
python3 run_multicore_suite.py --dry-run
python3 run_multicore_suite.py --dry-run --policies bip-stream ship-pc-stream --jobs 1
python3 run_multicore_suite.py --policies srrip bip-stream ship-pc-stream --jobs 1
```

The suite defaults to its original seven-policy panel. `--policies` selects an
explicit subset; actual runs require `srrip` for normalized summaries.
`--dry-run` prints cases without creating run output, building or executing.
Failed, missing or incomplete selected ROIs stop summaries and preserve raw output.
The suite's lbm+xz FF is now 160M, matching the saved
actual run's metadata/logs. Other mixes, FF windows, hardware, seed, warmup/ROI
windows and the two-core completion protocol remain unchanged; the faster core
continues interference until both finish. Hard-coded solo SRRIP IPCs are historical
reference constants. For the separate build, use the measured SRRIP references in [windows.csv](results/spec-policy-evaluation/windows.csv) and recompute WS as described in the [validation note](results/spec-policy-evaluation/VALIDATION.md).

## Offline checks

Overlay fixtures stay under `.work/publish`; ROI fixtures use temporary directories:

```bash
bash -n setup_and_run.sh
mkdir -p .work/publish/non-spec
PYTHONPYCACHEPREFIX="$PWD/.work/publish/pycache" \
  python3 -m unittest discover -s tests -p 'test_*.py'
git diff --check
```

The earlier integration checks passed: 19 stdlib tests, 8 production C++ GTests,
16 single-/two-core simulator smokes, and 8 real unsupported-flag rejection checks.
All compared scientific counters matched in four disabled-guidance/base pairs.
The simulator and GTests were built in the existing
`ghcr.io/gem5/ubuntu-24.04_all-dependencies:v26-0` image using
`scons --ignore-style --linker=gold -j3` and the targets listed above.
Stdlib fixtures test mechanics, not simulation results. The real smokes used
existing microbenchmark executables and short startup instruction windows;
they validate integration, not policy performance or cross-machine reproduction.

## Sampled SPEC runs

`run_multicore_suite.py` expects a licensed installation under `.work/spec2017/` with `bin` and `benchspec/CPU` subdirectories. The default seven-policy plan is the historical layout. To inspect the nine-policy design used in the separate study without launching simulations:

```bash
python3 run_multicore_suite.py --dry-run --policies lru srrip bip ship-pc lru-stream srrip-stream bip-stream ship-pc-stream srrip-stream-hf
```

This prints the 27 shared cases only. It does not create the 45 single-core windows or the six solo references. The built-in SPEC summary uses historical constants. For Fig. 4, recompute WS with matching measured solos; never pair new shared IPCs with old solo IPCs. [Protocol and counter definitions](results/spec-policy-evaluation/VALIDATION.md).
Previously saved results remain historical and are not new-integration evidence.

## Opt-in two-core micro study

Review the [results](results/multicore-micro-20261211T171453Z/REPORT.md),
[paired gains](results/multicore-micro-20261211T171453Z/paired-ws.png),
[per-case counters](results/multicore-micro-20261211T171453Z/summary.csv) and
[verification summary](results/multicore-micro-20261211T171453Z/verification.json).
These are 57 synthetic-workload simulations, not SPEC results. The summaries
can be inspected without gem5. Machine-specific logs, build snapshots and raw
simulation directories are not included. To reproduce the study, use a fresh
output path and run the stages below rather than resuming the published summary.

`run_multicore_suite.py --suite micro` uses the existing single/dual runners.
Its fixed mixes are core0/core1 `stream+mixed`, `stream+cyclic`, `mixed+mixed`.
Arguments are respectively `4096 100000`, `128 4096 512 100000`, and
`512 192 100000`. These long repetitions keep both kernels active until the
sample window ends; these runs stop early and do not produce whole-program
checksums. Kernel sizes and access loops are unchanged. Separate short native
checks validate checksums and argument rejection.

Build the microbenchmarks once on a host with GCC 13.3:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 run_multicore_suite.py --suite micro --build-micro
```

This refuses an existing `.work/bin/multicore` directory. It builds three
`*-native` and three `*-work` static binaries with `-std=c11 -O2
-fno-unroll-loops -fno-tree-vectorize -static`; marker builds additionally use
`-DGEM5_WORK_ROI`, `.work/gem5/include`, and the bundled
`util/m5/src/abi/x86/m5op.S`. No libm5 archive, simulator rebuild, or automatic
resume rebuild is involved. Compiler version, exact commands, smoke outputs,
source/header/assembly and binary snapshots are retained in
`.work/publish/non-spec/build-*/`; the binary directory holds a build receipt.
Existing `.work/bin/roi` binaries are preserved.

`GEM5_WORK_ROI` calls `m5_work_begin(getpid()-100,0)` and the matching work end.
It is distinct from the historical `GEM5_ROI` stats reset/dump macros; builds
without the new flag retain their original behavior. Both runners accept
`--work-begin-roi` only with explicit `--fast-forward 0` and positive warm/ROI
quotas. The solo process has pid 100, the dual processes pid 100/101. Atomic
CPUs run through initialization until each required workbegin ID occurs
exactly once. The first core continues its kernel while waiting: this is
**both-ready gating**, not simultaneous entry or a guest barrier. Events log
IDs, ticks and per-core committed instruction-stop counts. Unexpected IDs,
duplicates, workend, workload exit, or tick limits fail the cell.

After all markers, all CPUs switch to O3. Each warms for at least 1M
instructions; one explicit stats reset follows completion by every core.
Measurement continues until every core reaches at least 5M instructions; the
faster core stays active, and its overshoot is retained. O3's gem5
`totalInsts`/instruction-stop counters exclude NOP/prefetch; validation matches
them against raw `commitStats0.numInstsNotNOP`. Inclusive committed counts,
cycles and IPC are also retained, with IPC derived from raw
`commitStats0.numInsts / numCycles`. The conservative stop quotas guarantee
the inclusive instruction minimum. Any marker/exit during warmup or ROI fails.
No guest stats operations occur in this mode. Duplicate final atexit dumps
are accepted only when the selected complete last block matches the logged
ROI tick range and committed counts.

Hardware matches the historical dual runner: two X86O3CPU at 2GHz, private
32KiB 8-way LRU L1I/D, shared 256KiB 8-way LLC with 20-cycle latency and 32
MSHRs, 64B lines, 4GiB DDR3_1600_8x8, no prefetchers. Solo SRRIP references
use the same settings, including explicit `--llc-mshrs 32` and `--mem-size
4GiB`. The single runner's default remains 16 LLC MSHRs.

The full finite plan has 57 cells in seed-major submission order: 51 dual
policy cells, three unique solo SRRIP seed-0 references, and three dual SRRIP
seed-1 determinism checks. The nine-policy panel is the historical seven plus
`bip-stream` and `ship-pc-stream`. BIP and BIP-stream each use seeds 0–4;
the other seven use seed 0. There are no extra seeds or policy selection in
micro mode. The default SPEC panel, paths, call signatures, and
lbm+xz 160M window remain intact.

Inspect commands without writes, compilation, or processes:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 run_multicore_suite.py --suite micro --dry-run
PYTHONDONTWRITEBYTECODE=1 python3 run_multicore_suite.py --dry-run
```

The simulator needs the existing dependency image; do not install host
libraries. The following commands run the study inside the image.
Mount at the same absolute path so build receipts, snapshots, commands and
resume identity agree. Enter the already available image without downloads:

```bash
docker run --rm -it --pull never --network none \
  --user "$(id -u):$(id -g)" --volume "$PWD:$PWD" --workdir "$PWD" \
  ghcr.io/gem5/ubuntu-24.04_all-dependencies:v26-0 /bin/bash
```

Then, inside that image (choose a new root once and retain it across stages):

```bash
export PYTHONDONTWRITEBYTECODE=1
micro_output="$PWD/results/multicore-micro-replication"
/usr/bin/python3 run_multicore_suite.py --suite micro --stage preflight \
  --output "$micro_output" --jobs 3 --timeout-seconds 1800
# After checking the nine preflight cells:
/usr/bin/python3 run_multicore_suite.py --suite micro --stage full --resume \
  --output "$micro_output" --jobs 3 --timeout-seconds 1800
# Recheck accepted raw artifacts and reproduce identical summaries:
/usr/bin/python3 run_multicore_suite.py --suite micro --stage report \
  --output "$micro_output" --timeout-seconds 1800
```

Preflight runs only three solos, three dual SRRIP seed-0 cells and three dual
SRRIP seed-1 checks. It persists the **full** plan in the one `metadata.json`
before any collection. Full reuses validated preflight cells and adds 48.
`--resume` also resumes an interrupted full stage when all existing cell
directories are valid terminal successes. Every existing cell is rechecked
against raw config/stats/log, commands, immutable source bytes and build
receipts. Missing, truncated or failed artifacts cause refusal before new
admission; preserve that root and use a new root for a changed/retried study.
Snapshots, metadata and raw outputs are never overwritten. Report requires
all 57 accepted cells and writes only `summary.csv` and `REPORT.md`; existing
identical summaries are reused, differing summaries are refused. Preflight
does not fabricate pending CSV rows or publish a partial performance report.

Micro defaults are three concurrent cells (maximum three) and 1800 seconds
per cell; SPEC keeps 12 jobs. Only up to `jobs` futures are submitted at once.
On failure, new admission stops and active cells drain within their timeouts;
timeouts kill the simulator process group. Each cell keeps config/stats/log
and a receipt with command, return code, start/elapsed time and status. Runtime
depends on the host: the timeout envelope can exceed eight hours even at
three jobs. The commands do not enforce an overall time limit.
Preflight must establish marker
ABI, real config serialization, complete ROIs, runtime and deterministic
SRRIP behavior in the image before production acceptance.

WS is the sum of shared IPC divided by matching measured solo SRRIP IPC;
micro never uses historical SPEC solo constants. Per-seed CSV retains IPC,
instruction counts, cycles, sumIPC, LLC misses/MPKI, total LLC hits/misses,
memory traffic and available insertion-change/stream-override counters.
Normalization uses same-mix shared SRRIP seed 0 and each policy's baseline;
BIP comparisons use matched seeds. The report shows the four base/stream
pairs separately by mix, with GM paired ratios and descriptive min/max over
matched seeds, plus a separate HF/fill-only comparator and SRRIP seed checks.
Seeds are not independent workloads or evidence of statistical significance;
incompatible cohorts are not pooled. Local tests use explicitly synthetic
fixtures plus read-only historical stats. The measured results linked above
come from separate gem5 runs, not the test fixtures.
