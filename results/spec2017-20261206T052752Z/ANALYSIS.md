# SPEC CPU2017 6-Policy Evaluation & Analysis (`spec2017-20261206T052752Z`)

## 1. Methodology & Configuration

- **Suite**: SPEC CPU2017 v1.0.5 (C `*_r` benchmarks compiled statically with `gcc 14.3.0 -O2 -static`).
- **System**: Single-core `X86O3CPU` @ 2 GHz, 32 KiB 8-way L1I/L1D (LRU), 256 KiB 8-way unified LLC, `DDR3_1600_8x8` (`--mem-size 2GiB`), prefetchers disabled, `--seed 1`.
- **Sampling**: Fast-forward on `X86AtomicSimpleCPU` -> `m5.switchCpus` to `X86O3CPU` -> **5M** timing warmup insts -> `m5.stats.reset()` -> **20M** detailed O3 ROI insts -> `m5.stats.dump()`.
- **Workloads (`test` inputs)**:
  - `519.lbm_r` (`ff=100M`): 3D Lattice Boltzmann fluid dynamics (heavy streaming stencil, MPKI ~21.65).
  - `505.mcf_r` (`ff=500M`): Combinatorial optimization (very high MPKI ~38.5, mixed pointer-chasing + array sweeps).
  - `557.xz_r` (`ff=150M`): LZMA compression (cache-friendly general-purpose workload, MPKI ~0.65).

## 2. Performance, LLC & Memory Traffic Summary (18 Runs)

| Benchmark | Policy | ROI `simTicks` | vs Own Base | vs SRRIP | ROI IPC | LLC Misses | LLC Hits | Demand MPKI | Miss Rate | DRAM Read (MiB) | DRAM Write (MiB) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `519.lbm_r` | `lru` | 15,016,033,000 | - | 1.0000x | 0.6660 | 433,057 | 4 | 21.65 | 100.00% | 26.43 | 6.71 |
| `519.lbm_r` | `bip` | 14,976,830,500 | - | 1.0027x | 0.6677 | 433,060 | 2 | 21.65 | 100.00% | 26.43 | 6.72 |
| `519.lbm_r` | `srrip` | 15,016,551,500 | - | 1.0000x | 0.6659 | 433,058 | 3 | 21.65 | 100.00% | 26.43 | 6.71 |
| `519.lbm_r` | `ship-pc` | 14,988,873,500 | - | 1.0018x | 0.6672 | 433,060 | 2 | 21.65 | 100.00% | 26.43 | 6.51 |
| `519.lbm_r` | `lru-stream` | 14,986,362,000 | **1.0020x** | 1.0020x | 0.6673 | 433,057 | 4 | 21.65 | 100.00% | 26.43 | 6.50 |
| `519.lbm_r` | `srrip-stream` | 14,985,488,000 | **1.0021x** | 1.0021x | 0.6673 | 433,057 | 4 | 21.65 | 100.00% | 26.43 | 6.50 |
| `505.mcf_r` | `lru` | 22,933,611,000 | - | 1.0113x | 0.4360 | 769,624 | 285,644 | 38.48 | 72.93% | 46.97 | 2.13 |
| `505.mcf_r` | `bip` | 23,995,495,500 | - | 0.9666x | 0.4167 | 805,012 | 250,308 | 40.25 | 76.28% | 49.13 | 1.30 |
| `505.mcf_r` | `srrip` | 23,193,637,500 | - | 1.0000x | 0.4312 | 777,855 | 277,377 | 38.89 | 73.71% | 47.48 | 2.02 |
| `505.mcf_r` | `ship-pc` | 23,142,348,500 | - | 1.0022x | 0.4321 | 774,011 | 281,302 | 38.70 | 73.34% | 47.24 | 1.38 |
| `505.mcf_r` | `lru-stream` | 22,847,095,000 | **1.0038x** | 1.0152x | 0.4377 | 764,320 | 290,930 | 38.22 | 72.43% | 46.65 | 2.01 |
| `505.mcf_r` | `srrip-stream` | 23,076,691,000 | **1.0051x** | 1.0051x | 0.4333 | 771,778 | 283,457 | 38.59 | 73.14% | 47.11 | 1.90 |
| `557.xz_r` | `lru` | 8,185,049,500 | - | 1.0001x | 1.2217 | 12,925 | 23,775 | 0.65 | 35.22% | 0.79 | 0.55 |
| `557.xz_r` | `bip` | 8,184,132,500 | - | 1.0002x | 1.2219 | 13,014 | 23,708 | 0.65 | 35.44% | 0.79 | 0.56 |
| `557.xz_r` | `srrip` | 8,185,570,000 | - | 1.0000x | 1.2217 | 13,006 | 23,692 | 0.65 | 35.44% | 0.79 | 0.55 |
| `557.xz_r` | `ship-pc` | 8,180,702,500 | - | 1.0006x | 1.2224 | 12,939 | 23,771 | 0.65 | 35.25% | 0.79 | 0.55 |
| `557.xz_r` | `lru-stream` | 8,180,576,000 | **1.0005x** | 1.0006x | 1.2224 | 12,893 | 23,826 | 0.64 | 35.11% | 0.79 | 0.55 |
| `557.xz_r` | `srrip-stream` | 8,179,820,500 | **1.0007x** | 1.0007x | 1.2225 | 12,898 | 23,766 | 0.64 | 35.18% | 0.79 | 0.55 |

- **Geometric Mean Speedup (3 SPEC CPU2017 benchmarks)**: `lru-stream` vs `lru` = **1.0021x**, `srrip-stream` vs `srrip` = **1.0026x**.

## 3. Stream Detector Statistics

| Benchmark | Policy | `packetFills` | `trainedFills` | PC Coverage | `streamOverrides` | `overrides / trained` | `collisions` | Collision Rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `519.lbm_r` | `lru-stream` | 433,059 | 433,022 | 100.00% | 326,861 | 75.48% | 11 | 0.00% |
| `519.lbm_r` | `srrip-stream` | 448,115 | 433,022 | 100.00% | 326,884 | 75.49% | 11 | 0.00% |
| `505.mcf_r` | `lru-stream` | 764,637 | 764,320 | 100.00% | 225,957 | 29.56% | 290 | 0.04% |
| `505.mcf_r` | `srrip-stream` | 773,448 | 771,778 | 100.00% | 225,970 | 29.28% | 315 | 0.04% |
| `557.xz_r` | `lru-stream` | 14,783 | 12,690 | 100.00% | 5,905 | 46.53% | 1,920 | 15.13% |
| `557.xz_r` | `srrip-stream` | 15,042 | 12,700 | 100.00% | 5,905 | 46.50% | 1,917 | 15.09% |

## 4. Key Architectural Insights

1. **`505.mcf_r` (mixed pointer-chasing + array sweeps)**:
   - **`lru-stream` is the fastest policy overall (`1.0152x` vs SRRIP, `1.0038x` vs LRU)**, cutting LLC misses to `764,320` (9,691 fewer misses than `ship-pc` and 40,692 fewer than `bip`).
   - **`srrip-stream` (`1.0051x` vs SRRIP)** outperforms `ship-pc` (`1.0022x`) using only 256 detector entries vs SHiP-PC's 16,384-entry SHCT, while `bip` **regresses to `0.9666x` (-3.34%)** because indiscriminate low-priority insertion evicts reusable pointer-chasing lines.
   - The detector selectively demotes **29.3%** of fills (the regular array sweeps inside MCF), avoiding damage to irregular reusable nodes.
2. **`519.lbm_r` (pure streaming stencil)**:
   - Working set (~26 MiB) vastly exceeds the 256 KiB LLC with near-100% miss rate across all policies; `+stream` identifies **75.5%** of fills as streaming, yields a modest **+0.21%** speedup, and trims DRAM write traffic by **3.1%** (`6.71 -> 6.50 MiB`).
3. **`557.xz_r` (cache-friendly general-purpose compression, zero regression + hardware table insight)**:
   - Both `lru-stream` (`1.0005x`) and `srrip-stream` (`1.0007x`) avoid any regression and achieve the lowest miss counts across all 6 policies.
   - Notably, `557.xz_r` exhibits a **15.1% PC-table collision rate** (`1,917 / 12,700` trained fills) due to its larger instruction footprint competing in the 256-entry direct-mapped table—providing direct empirical evidence of finite-table aliasing in real general-purpose code.
