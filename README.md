# Augmenting SRRIP with Lightweight Hardware-Inferred Stream Information

**CUHK CENG5410–ENGG5101 Final Project (Fall 2026)**  
**Authors:** Chak Kwan Tse (1155192082), Ching Wai Justin Yim (1155270965)

This repository contains the gem5 C++ implementation, simulation scripts, pure-ROI microbenchmarks, publication figures, and complete experimental artifacts for our investigation of **zero-tag-overhead, PC-indexed hardware stride detection** integrated into LLC replacement (`StreamSRRIP` and `StreamLRU`), evaluated against `LRU`, `BIP`, `SRRIP`, and `SHiP-PC` across single-core microbenchmarks, single-core SPEC CPU2017, and 2-core shared-LLC SPEC CPU2017 mixes.

![Hardware Architecture](results/figures/fig0_architecture.png)

---

## Key Highlights

- **Minimal, Zero-Tag-Overhead Hardware**: A 256-entry direct-mapped PC-indexed stride table (**6.125 KiB** uncompacted; **0 bits** added to LLC cache-line tags) demotes confirmed streaming fills ($\text{Conf} \ge 2$) to lowest insertion priority ($\text{RRPV}\leftarrow 3$ in SRRIP; LRU position in LRU), leaving hit promotion and victim selection untouched.
- **Strong Multi-Core Shared-LLC Real-SPEC Gains**: Across three 2-core shared-LLC SPEC CPU2017 mixes (`lbm+omnetpp`, `lbm+mcf`, `lbm+xz`), `SRRIP+stream` and `LRU+stream` deliver **1.094×** and **1.099×** geometric-mean Weighted Speedup—reaching **1.243×** on `lbm+omnetpp` (**+52.8%** victim-core IPC, cutting `520.omnetpp_r` miss rate from **36.8% → 8.0%**) and **outperforming `SRRIP`, `LRU`, `BIP`, and `SHiP-PC` on every mix**.
- **Single-Core Microbenchmarks & SPEC CPU2017**: Eliminates **97.7%** of hot-set pollution misses on `mixed` (**1.140×**, peaking at **1.152× / 1.259×** at 256 KiB chunk pressure), avoids `BIP` (`0.926×`) and `SHiP-PC` (`0.951×`) warm-up regressions on `phase`, and outperforms `SRRIP`, `BIP`, and `SHiP-PC` on single-core `505.mcf_r` (`1.005×` / `1.015×`).
- **Honest Failure-Mode Diagnosis & +384 B Hit-Feedback Guard**:
  - Exposes severe self-eviction on near-capacity cyclic reuse (`cyclic`, 192 KiB × 8 passes: `0.340×`), finite-table PC aliasing on `557.xz_r` (15.1%) and `520.omnetpp_r` (19.1%), and an L1D `CleanEvict` L2-promotion interaction at 512 KiB LLC.
  - Adding an opt-in **12-bit LLC-capacity hit-feedback reuse guard** (`--hit-feedback`, +384 B → **6.50 KiB**, still 0 LLC tag bits) cuts `cyclic` misses by **69.2%** (`0.340× → 0.752×`, beating `SHiP-PC` at `0.722×`) while retaining **99.95%** of 2-core shared-LLC speedup (`1.094×`).
- **Verification Rigor**: 6/6 bit-for-bit disabled equivalence controls (`--disable-stream`), exact fill-accounting invariants, deterministic re-run confirmation, and 3-seed stability checks on probabilistic `BIP` ($\sigma \le 0.0007$).

---

## Summary of Main Results

### 1. Single-Core Pure-ROI Microbenchmarks & SPEC CPU2017 (256 KiB 8-Way LLC)

![Single-Core Speedup](results/figures/fig1_speedup.png)

| Workload | `SRRIP` IPC / MPKI | `LRU` | `BIP` | `SHiP-PC` | `LRU+stream` (vs SRRIP) | `SRRIP+stream` | `SRRIP → +str` Miss Rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| `stream` (Micro) | 0.215 / 125.0 | 0.9956× | 1.0262× | 1.0603× | 1.0602× | **1.0603×** | 100.0% → 94.6% |
| `mixed` (Micro) | 0.327 / 79.3 | 1.0054× | 1.1328× | 1.1398× | **1.1413×** | **1.1398×** | 82.0% → 67.0% |
| `phase` (Micro) | 0.251 / 103.6 | 1.0006× | 0.9257× | 0.9509× | **1.0601×** | **1.0597×** | 82.9% → 78.2% |
| `519.lbm_r` (SPEC) | 0.666 / 21.7 | 1.0000× | 1.0027× | 1.0018× | 1.0020× | **1.0021×** | 100.0% → 100.0% |
| `505.mcf_r` (SPEC) | 0.431 / 38.9 | 1.0113× | 0.9666× | 1.0022× | **1.0152×** | **1.0051×** | 73.7% → 73.1% |
| `557.xz_r` (SPEC) | 1.222 / 0.65 | 1.0001× | 1.0002× | 1.0006× | 1.0006× | **1.0007×** | 35.4% → 35.2% |
| `520.omnetpp_r` (SPEC) | 0.922 / 1.25 | 0.9977× | 0.9961× | 0.9973× | 0.9938× | 0.9974× | 5.30% → 5.38% |
| `531.deepsjeng_r` (SPEC) | 0.158 / 35.8 | 0.9879× | 0.9952× | 0.9954× | 0.9963× | 0.9962× | 95.8% → 95.8% |
| **Geomean (All 8)** | — | 0.9998× | 1.0042× | 1.0172× | **1.0326×** | **1.0316×** | — |
| `cyclic` (192 KiB Reg.) | 0.748 / — | 1.0456× | 0.3955× | 0.7219× | 0.3821× | 0.3395× (`0.7515×` w/ HF) | 14.0% → 84.4% (`26.0%` w/ HF) |

### 2. Two-Core Shared-LLC SPEC CPU2017 Mixes (256 KiB 8-Way Shared LLC)

![Two-Core Shared-LLC SPEC](results/figures/fig7_multicore.png)

| Mix (Core 0 + Core 1) | `LRU` | `BIP` | `SHiP-PC` | `LRU+stream` | `SRRIP+stream` | `SRRIP+str+HF` | Victim (C1) MR: `SRRIP → +str` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `lbm+omnetpp` | 0.9900× | 1.1170× | 1.2298× | 1.2347× | **1.2433×** | 1.2424× | **36.78% → 8.03%** (`7.97%` w/ HF) |
| `lbm+mcf` | 1.0147× | 0.9806× | 1.0012× | **1.0329×** | 1.0127× | 1.0121× | 76.30% → 75.63% (`75.03%` LRU+str) |
| `lbm+xz` | 1.0053× | 1.0290× | 1.0400× | 1.0400× | **1.0406×** | 1.0403× | **80.62% → 49.47%** |
| **Geomean WS (vs SRRIP)** | 1.0033× | 1.0407× | 1.0859× | **1.0987×** | **1.0942×** | **1.0937×** | **+18.4% Victim IPC** |

---

## Repository Structure

```text
.
├── stream-policies/            # gem5 C++ & Python SimObject implementation
│   ├── StreamPolicies.py       # StreamSRRIPRP & StreamLRURP parameter definitions
│   ├── stream_detector.hh      # 256-entry PC-indexed stride detector + opt-in 12-bit hit-feedback
│   ├── stream_training.{hh,cc} # Packet eligibility filter, stats, and hit-feedback wiring
│   ├── stream_srrip_rp.{hh,cc} # StreamSRRIPRP (RRPV 2 -> 3 override on stream fills)
│   └── stream_lru_rp.{hh,cc}   # StreamLRURP (LRU insertion override on stream fills)
├── microbenchmarks/            # Standalone static C11 ROI kernels (stream, mixed, phase, cyclic)
├── run_gem5.py                 # Single-core gem5 SE runner (whole-prog, GEM5_ROI, or FF+warmup+ROI)
├── run_gem5_multicore.py       # Two-core shared-LLC gem5 SE runner (synchronized multi-core ROI)
├── run_multicore_suite.py      # Parallel driver for the 21-run 2-core SPEC CPU2017 matrix
├── setup_and_run.sh            # End-to-end build & microbenchmark automation helper
├── scripts/                    # Analysis and publication plotting scripts
└── results/
    ├── FINAL_REPORT_SUMMARY.md # Consolidated single-core, sensitivity, v2, and 2-core summary
    ├── figures/                # Vector PDF + PNG figures (fig0..fig7)
    ├── roi-*/                  # Pure-ROI microbenchmark stats and 6/6 disabled controls
    ├── spec2017-*/             # Single-core SPEC CPU2017 (5 apps × 6 policies) stats
    ├── regression-and-cap-*/   # Cyclic regression & 128/256/512 KiB LLC capacity sweep
    ├── sensitivity-*/          # Chunk size, detector table size (256 vs 1024), BIP multi-seed
    ├── v2-hitfeedback-*/       # Opt-in 12-bit hit-feedback and CleanEvict ablation results
    └── multicore-2c-*/         # 2-core shared-LLC SPEC CPU2017 (21/21 runs + MULTICORE_ANALYSIS.md)
```

> **Note on SPEC CPU2017 Licensing:** Per SPEC licensing rules, no SPEC CPU2017 source code, binaries, or input datasets are stored in this repository. Only our simulation scripts, configuration metadata, and aggregated gem5 statistics are committed.

---

## Reproducing Experiments

1. **Build gem5 with `stream-policies/`** (tested on gem5 commit `71544177`, GCC 14.3.0, Python 3.11.9, SCons 4.11.1):
   ```bash
   ./setup_and_run.sh
   ```
2. **Run a single-core microbenchmark (pure ROI)**:
   ```bash
   .work/gem5/build/X86/gem5.opt --outdir=m5out/mixed-srrip-stream \
     run_gem5.py --benchmark mixed --policy srrip-stream --binary .work/bin-roi/mixed
   ```
   Add `--hit-feedback` to enable the 12-bit reuse cooldown guard, or `--disable-stream` for bit-for-bit control verification.
3. **Run the 2-core shared-LLC SPEC CPU2017 suite** (requires locally compiled static SPEC binaries under `.work/spec2017/`):
   ```bash
   python3 run_multicore_suite.py
   ```
