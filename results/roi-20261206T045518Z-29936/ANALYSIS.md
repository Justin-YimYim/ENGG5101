# Pure-ROI Microbenchmark Results & Disabled Verification (`roi-20261206T045518Z-29936`)

> **Scope**: Stage 6B (6 disabled equivalence controls) + Stage 6D (`-DGEM5_ROI` m5ops reset/dump, excluding startup and initialization) + Stage 6E (`bip` and `ship-pc` baselines).
> All stats are extracted from Block 0 (`m5_reset_stats(0, 0)` -> `m5_dump_stats(0, 0)`), verified with `simTicks == numCycles * 500` (2 GHz).

## 1. Stage 6B Disabled Control Equivalence (6 / 6 Exact Bit-for-Bit Match)

| Benchmark | Pair | Verification (`simTicks`, `simInsts`, `numCycles`, LLC hits/misses, DRAM read/write, `trainedFills==0`, `streamOverrides==0`) |
|---|---|---|
| `stream` | `lru` vs `lru-stream --disable-stream` | **EXACT MATCH** |
| `stream` | `srrip` vs `srrip-stream --disable-stream` | **EXACT MATCH** |
| `mixed` | `lru` vs `lru-stream --disable-stream` | **EXACT MATCH** |
| `mixed` | `srrip` vs `srrip-stream --disable-stream` | **EXACT MATCH** |
| `phase` | `lru` vs `lru-stream --disable-stream` | **EXACT MATCH** |
| `phase` | `srrip` vs `srrip-stream --disable-stream` | **EXACT MATCH** |

## 2. 6-Policy Pure-ROI Microbenchmark Results (18 Runs)

| Benchmark | Policy | ROI `simTicks` | vs Own Base | vs SRRIP | ROI IPC | LLC Misses | LLC Hits | Demand MPKI | Miss Rate | DRAM Read (MiB) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `stream` | `lru` | 1,223,784,500 | - | 0.9956x | 0.2142 | 65,528 | 0 | 124.98 | 100.00% | 4.00 |
| `stream` | `bip` | 1,187,263,000 | - | 1.0262x | 0.2208 | 64,170 | 1,359 | 122.39 | 97.93% | 3.92 |
| `stream` | `srrip` | 1,218,374,500 | - | 1.0000x | 0.2152 | 65,529 | 0 | 124.98 | 100.00% | 4.00 |
| `stream` | `ship-pc` | 1,149,078,000 | - | 1.0603x | 0.2281 | 61,998 | 3,528 | 118.25 | 94.62% | 3.78 |
| `stream` | `lru-stream` | 1,149,153,500 | **1.0649x** | 1.0602x | 0.2281 | 62,009 | 3,517 | 118.27 | 94.63% | 3.78 |
| `stream` | `srrip-stream` | 1,149,073,500 | **1.0603x** | 1.0603x | 0.2281 | 62,009 | 3,517 | 118.27 | 94.63% | 3.78 |
| `mixed` | `lru` | 1,547,087,000 | - | 1.0054x | 0.3284 | 79,880 | 18,433 | 78.62 | 81.25% | 4.88 |
| `mixed` | `bip` | 1,373,041,000 | - | 1.1328x | 0.3700 | 65,850 | 32,462 | 64.81 | 66.98% | 4.02 |
| `mixed` | `srrip` | 1,555,415,500 | - | 1.0000x | 0.3266 | 80,564 | 17,749 | 79.29 | 81.95% | 4.92 |
| `mixed` | `ship-pc` | 1,364,603,500 | - | 1.1398x | 0.3723 | 65,890 | 32,423 | 64.85 | 67.02% | 4.02 |
| `mixed` | `lru-stream` | 1,362,865,500 | **1.1352x** | 1.1413x | 0.3728 | 65,768 | 32,545 | 64.73 | 66.90% | 4.01 |
| `mixed` | `srrip-stream` | 1,364,623,000 | **1.1398x** | 1.1398x | 0.3723 | 65,888 | 32,424 | 64.85 | 67.02% | 4.02 |
| `phase` | `lru` | 1,306,660,000 | - | 1.0006x | 0.2508 | 67,576 | 14,336 | 103.10 | 82.50% | 4.12 |
| `phase` | `bip` | 1,412,403,000 | - | 0.9257x | 0.2320 | 75,700 | 6,213 | 115.50 | 92.42% | 4.62 |
| `phase` | `srrip` | 1,307,466,500 | - | 1.0000x | 0.2506 | 67,908 | 14,003 | 103.61 | 82.90% | 4.14 |
| `phase` | `ship-pc` | 1,374,973,500 | - | 0.9509x | 0.2383 | 71,847 | 10,065 | 109.62 | 87.71% | 4.39 |
| `phase` | `lru-stream` | 1,233,364,000 | **1.0594x** | 1.0601x | 0.2657 | 64,069 | 17,844 | 97.75 | 78.22% | 3.91 |
| `phase` | `srrip-stream` | 1,233,778,000 | **1.0597x** | 1.0597x | 0.2656 | 64,061 | 17,850 | 97.74 | 78.21% | 3.91 |

- **Geometric Mean Speedup (3 pure-ROI microbenchmarks)**: `lru-stream` vs `lru` = **1.0860x**, `srrip-stream` vs `srrip` = **1.0860x**.

## 3. Key Takeaways

- **`mixed` (cache pollution)**: Removing startup/init reveals **+13.98% speedup** for `srrip-stream` (`1.1398x`) and **+13.52%** for `lru-stream` (`1.1352x`), cutting hot-set pollution misses by **97.7%** (from 15,028 extra misses above the 65,536 compulsory stream misses down to 352) and matching `ship-pc` (`1.1398x`) while outperforming `bip` (`1.1328x`).
- **`phase` (shared-PC phase transition)**: Both `bip` (`0.9257x`) and `ship-pc` (`0.9509x`) regress significantly, while `srrip-stream` (`1.0597x`) and `lru-stream` (`1.0601x`) preserve the warm 128 KiB hot set across Phase 1 and achieve **+6.0%** speedup.
- **Detector accuracy**: 100% PC coverage (`missingPcFills == 0`) and exact counter invariants across all augmented runs; on `mixed`, `streamOverrides == 65,536` (matching the exact 4 MiB / 64 B stream array).
