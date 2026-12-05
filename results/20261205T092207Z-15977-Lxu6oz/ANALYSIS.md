# Preliminary 12-Run Microbenchmark Results & Analysis (`20261205T092207Z-15977-Lxu6oz`)

> **Scope Note**: This batch corresponds to **Stage 6C (whole-program smoke matrix)** in `IMPLEMENTATION_PLAN.md`.
> Statistics cover the **entire program execution including array initialization and warm-up** (no `GEM5_ROI` m5ops reset/dump).
> Use these results to verify policy wiring, PC propagation, detector behavior, and trends; formal kernel numbers still require Stage 6B (disabled equivalence) and Stage 6D (`GEM5_ROI`).

## 1. Environment & Reproducibility Metadata

- **Run ID**: `20261205T092207Z-15977-Lxu6oz`
- **Project Commit (before results commit)**: `662fcaedb6af6e479d7e844942f16d2506b0e5fd`
- **gem5 Revision**: `71544177c34148ea68e2fdbfcf52e6e18ad617c7` (`build/X86/gem5.opt`)
- **Host OS / Kernel**: Ubuntu 20.04.6 LTS on WSL2 (`Linux 6.6.87.2-microsoft-standard-WSL2 x86_64`)
- **Compiler**: `gcc (Ubuntu 14.3.0-12ubuntu1~20~ppa1) 14.3.0`
- **Python / SCons**: Python 3.11.9 (`pyenv`, shared lib) / SCons 4.11.1
- **Global RNG Seed**: gem5 default `5489` (not overridden)
- **Command**:
  ```bash
  bash setup_and_run.sh --all --jobs 8
  ```
- **Native C Default Workload Parameters**:
  - `stream`: `size_KiB=4096 passes=1`
  - `mixed`: `hot_KiB=128 stream_KiB=4096 chunk_KiB=512 rounds=1`
  - `phase`: `stream_KiB=4096 hot_KiB=128 reuse_passes=8`
- **Compiled Benchmark Binary SHA-256**:
  - `stream`: `e06e9bc293904ca266035967f93e00a61dafd0c359289f2c711482a51b17fc72`
  - `mixed`: `fcd7d81310bf01de29e3befa2795827a53d6b535b7ed2ab25db300beabe64fbb`
  - `phase`: `6de7679d7052ecf0fcff0697aa42e0b68b4ce795de467452a30ee8157403e8be`

## 2. Performance, LLC & Memory Traffic Summary

All **12/12 runs** exited with `code=0` and verified `checksum == expected`. Speedup is computed against each policy's own paired baseline (`base_simTicks / augmented_simTicks`).

| Benchmark | Policy | Checksum | `simTicks` | Speedup vs Base | IPC | Committed Insts | LLC Demand Hits | LLC Demand Misses | LLC Demand MPKI | LLC Miss Rate | DRAM Read (MiB) | DRAM Write (MiB) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `stream` | `lru` | OK | 6,877,225,500 | 1.0000x | 0.3902 | 5,367,090 | 33 | 132,741 | 24.73 | 99.98% | 8.10 | 4.01 |
| `stream` | `lru-stream` | OK | 6,703,413,000 | **1.0259x** | 0.4003 | 5,367,090 | 3,557 | 129,217 | 24.08 | 97.32% | 7.89 | 3.80 |
| `stream` | `srrip` | OK | 6,768,361,500 | 1.0000x | 0.3965 | 5,367,090 | 33 | 132,741 | 24.73 | 99.98% | 8.10 | 4.01 |
| `stream` | `srrip-stream` | OK | 6,704,490,500 | **1.0095x** | 0.4003 | 5,367,090 | 3,555 | 129,221 | 24.08 | 97.32% | 7.89 | 3.81 |
| `mixed` | `lru` | OK | 7,427,469,000 | 1.0000x | 0.4086 | 6,069,090 | 20,517 | 151,238 | 24.92 | 88.05% | 9.23 | 4.13 |
| `mixed` | `lru-stream` | OK | 7,150,526,500 | **1.0387x** | 0.4244 | 6,069,090 | 34,630 | 137,125 | 22.59 | 79.84% | 8.37 | 4.13 |
| `mixed` | `srrip` | OK | 7,329,394,000 | 1.0000x | 0.4140 | 6,069,090 | 19,710 | 152,045 | 25.05 | 88.52% | 9.28 | 4.13 |
| `mixed` | `srrip-stream` | OK | 7,150,447,000 | **1.0250x** | 0.4244 | 6,069,090 | 34,523 | 137,231 | 22.61 | 79.90% | 8.38 | 4.13 |
| `phase` | `lru` | OK | 7,133,839,000 | 1.0000x | 0.3957 | 5,645,998 | 14,372 | 136,899 | 24.25 | 90.50% | 8.36 | 4.13 |
| `phase` | `lru-stream` | OK | 6,966,952,500 | **1.0240x** | 0.4052 | 5,645,998 | 17,877 | 133,395 | 23.63 | 88.18% | 8.14 | 3.92 |
| `phase` | `srrip` | OK | 7,027,481,500 | 1.0000x | 0.4017 | 5,645,998 | 14,052 | 137,220 | 24.30 | 90.71% | 8.38 | 4.13 |
| `phase` | `srrip-stream` | OK | 6,968,577,000 | **1.0085x** | 0.4051 | 5,645,998 | 17,880 | 133,392 | 23.63 | 88.18% | 8.14 | 3.94 |

- **Geometric Mean Speedup (3 whole-program microbenchmarks)**:
  - `lru-stream` vs `lru`: **1.0295x**
  - `srrip-stream` vs `srrip`: **1.0143x**

## 3. Stream Detector Statistics & Counter Consistency

All 6 augmented runs satisfy exact counter invariants (`packetFills == disabledFills + ineligibleFills + eligibleFills` and `eligibleFills == missingPcFills + trainedFills`) with **100.00% PC coverage** (`missingPcFills == 0`).

| Benchmark | Policy | `packetFills` | `ineligibleFills` | `eligibleFills` | `trainedFills` | PC Coverage | `streamOverrides` | `overrides / trained` | `overrides / packetFills` | `tableAllocations` | `collisions` | Collision Rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `stream` | `lru-stream` | 192,536 | 64,039 | 128,497 | 128,497 | 100.00% | 127,870 | 99.51% | 66.41% | 213 | 76 | 0.059% |
| `stream` | `srrip-stream` | 192,543 | 64,043 | 128,500 | 128,500 | 100.00% | 127,864 | 99.51% | 66.41% | 213 | 76 | 0.059% |
| `mixed` | `lru-stream` | 202,422 | 66,058 | 136,364 | 136,364 | 100.00% | 133,403 | 97.83% | 65.90% | 228 | 89 | 0.065% |
| `mixed` | `srrip-stream` | 202,528 | 66,057 | 136,471 | 136,471 | 100.00% | 133,413 | 97.76% | 65.87% | 228 | 89 | 0.065% |
| `phase` | `lru-stream` | 198,787 | 66,153 | 132,634 | 132,634 | 100.00% | 131,916 | 99.46% | 66.36% | 222 | 75 | 0.056% |
| `phase` | `srrip-stream` | 198,790 | 66,159 | 132,631 | 132,631 | 100.00% | 131,919 | 99.46% | 66.36% | 221 | 74 | 0.056% |

## 4. Key Architectural Observations

1. **Policy wiring and PC propagation work in real gem5 timing simulation**:
   - `trainedFills / eligibleFills = 100%` (`missingPcFills = 0`) across all 6 stream-guided runs, confirming PC metadata survives L1 -> LLC misses and fills in this gem5 revision.
   - Table collisions remain very low (`74-89` out of `128k-136k` trained fills, ~0.06%).
2. **`mixed` shows clear cache-pollution protection**:
   - `srrip-stream` vs `srrip`: LLC demand hits rise **+75.2%** (`19,710 -> 34,523`), misses drop **-9.74%** (`152,045 -> 137,231`), miss rate drops **8.62 pp** (`88.52% -> 79.90%`), DRAM read traffic drops **-9.7%** (`9.28 -> 8.38 MiB`), yielding **1.0250x** whole-program speedup.
   - `lru-stream` vs `lru`: LLC demand hits rise **+68.8%** (`20,517 -> 34,630`), misses drop **-9.33%** (`151,238 -> 137,125`), DRAM read traffic drops **-9.3%** (`9.23 -> 8.37 MiB`), yielding **1.0387x** whole-program speedup.
3. **Whole-program initialization dilutes speedup and explains the extra hits in `stream` and `phase`**:
   - Initializing a 4 MiB array (`65,536` cache lines) contributes roughly half of total LLC misses (~65k write-allocate misses) and ~4 MiB of DRAM writes in these whole-program runs. Measuring ROI-only (`GEM5_ROI`) will isolate the true kernel speedup.
   - In `stream`, `+stream` increases LLC hits from `33 -> ~3,556` because low-priority stream insertions avoid evicting the ~256 KiB tail of the array left resident in LLC from initialization.
   - In `phase`, the 128 KiB `hot` array is already warm in LLC after initialization. During Phase 1 (4 MiB scan), `+stream` avoids evicting `hot`, allowing Phase 2's 8 reuse passes to hit in LLC (`14,052 -> 17,880` hits under SRRIP). Because LLC hits do not reach the fill-trained detector, no misclassification regression occurs under this warm-hot setup.

## 5. Required Next Steps (from `IMPLEMENTATION_PLAN.md`)

- **Stage 6B**: Run the 6 disabled control runs (`--disable-stream`) and verify exact equivalence against plain `lru` and `srrip`.
- **Stage 6D**: Build `libm5.a` and `-DGEM5_ROI` binaries to measure clean kernel-only ROI statistics.
- **Stage 6E**: Add `BIPRP` and `SHiPPCRP` baselines, explicit RNG seeding, and real application workloads (**SPEC CPU2000** with fast-forward + warmup + fixed-instruction detailed windows).
