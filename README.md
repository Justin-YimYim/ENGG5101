# Stream insertion policies for gem5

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

Use the existing runners after building in the owner-managed dependency environment:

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
Hardware, seed, mixes, FF/warmup/ROI windows and the two-core completion protocol
remain unchanged; the faster core continues interference until both finish.
The suite's lbm+xz FF remains 150M, while saved metadata/logs use 160M: this is
an unresolved reproduction mismatch. Hard-coded solo SRRIP IPCs are historical
reference constants; configuration/window parity with new runs is unverified.

Non-build checks (overlay fixtures stay under `.work/publish`; ROI fixtures use temp dirs):

```bash
bash -n setup_and_run.sh
PYTHONPYCACHEPREFIX="$PWD/.work/publish/pycache" \
  python3 -m unittest discover -s tests -p 'test_*.py'
git diff --check
```

Local integration verification passed: 19 stdlib tests, 8 production C++ GTests,
16 single-/two-core simulator smokes, and 8 real unsupported-flag rejection checks.
All compared scientific counters matched in four disabled-guidance/base pairs.
The simulator and GTests were built in the existing
`ghcr.io/gem5/ubuntu-24.04_all-dependencies:v26-0` image using
`scons --ignore-style --linker=gold -j3` and the targets listed above.
Stdlib fixtures test mechanics, not simulation results. The real smokes used
existing microbenchmark executables and short startup instruction windows;
they validate integration, not policy performance or cross-machine reproduction.

The SPEC suite retains its original asset/runtime paths and historical solo IPCs;
those prerequisites must be aligned before a scientific run. No new SPEC results,
patch-only performance A/B, cross-machine parity or N-core acceptance is claimed.
Previously saved results remain historical and are not new-integration evidence.
