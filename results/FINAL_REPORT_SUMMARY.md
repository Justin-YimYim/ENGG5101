# ENGG5101 Final Experimental Results & Report Summary

## Revision 2: where the additional results fit

[Figures 1–6, Table I–III sources and Appendix Tables IV–VI](revision-2/README.md) · [Single-core kernels](extension-v1/REPORT.md) · [Sampled SPEC windows](spec-policy-evaluation/RESULTS.md) · [Two-core microbenchmarks](multicore-micro-20261211T171453Z/REPORT.md)

The original build supplies Sections 1–8 below. Its ratios use plain SRRIP unless another reference is identified. The separate experiments compare each stream policy against **its own base in the same build**. The SPEC results use `test` inputs and seed 1, not official full-benchmark scores.

| Separate build: paired geomean | LRU | SRRIP | BIP | SHiP-PC |
|---|---:|---:|---:|---:|
| Five single-core windows, speed ratio | 1.0043× | 1.0003× | 1.0004× | 1.0001× |
| Three two-core mixes, WS gain | +8.84% | +8.67% | +2.01% | +11.91% |

The largest paired gain is for SHiP-PC, while LRU+stream leads relative to a common SRRIP reference (1.0933×). One raw LRU cycle check failed. The calculation uses trace-reconciled elapsed ROI cycles; see the [119-cycle accounting note](spec-policy-evaluation/VALIDATION.md). The original and separate builds also disagree on plain SRRIP misses for `lbm`, so this is not a SHiP-only ablation.

## Original study

The original experiments cover:
- **3 Core Pure-ROI Microbenchmarks** (`stream`, `mixed`, `phase`) + **1 Controlled Regression Microbenchmark** (`cyclic` 192 KiB reusable scan near 256 KiB LLC capacity)
- **5 SPEC CPU2017 C/C++ Benchmarks** (`519.lbm_r`, `505.mcf_r`, `557.xz_r`, `520.omnetpp_r`, `531.deepsjeng_r`)
- **6 LLC Replacement Policies** (`lru`, `bip`, `srrip`, `ship-pc`, `lru-stream`, `srrip-stream`)
- **Verification & Sensitivity Sweeps**: 6 disabled equivalence controls, deterministic re-run, BIP 3-seed variance, `mixed` chunk-size sweep (64–1024 KiB), `mixed` LLC-capacity sweep (128–512 KiB), and `557.xz_r` table-size sweep (256 vs 1024 entries).

The legacy plotting script writes the original figures and **overwrites this summary** and the original SPEC summary CSV. Run it only in a disposable checkout. For the report figures, use the linked TikZ sources above instead.
```bash
python3 scripts/analyze_and_plot.py
```

## 1. Main 8-Workload × 6-Policy Results (3 Core Microbenchmarks + 5 SPEC CPU2017)

![Speedup](figures/fig1_speedup.png)

| Workload | Policy | ROI `simTicks` | vs Own Base | vs SRRIP | ROI IPC | LLC Misses | LLC Hits | Demand MPKI | Miss Rate | DRAM Rd / Wr (MiB) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `stream` | `lru` | 1,223,784,500 | - | 0.9956x | 0.2142 | 65,528 | 0 | 124.98 | 100.00% | 4.00 / 0.25 |
| `stream` | `bip` | 1,187,263,000 | - | 1.0262x | 0.2208 | 64,170 | 1,359 | 122.39 | 97.93% | 3.92 / 0.21 |
| `stream` | `srrip` | 1,218,374,500 | - | 1.0000x | 0.2152 | 65,529 | 0 | 124.98 | 100.00% | 4.00 / 0.25 |
| `stream` | `ship-pc` | 1,149,078,000 | - | 1.0603x | 0.2281 | 61,998 | 3,528 | 118.25 | 94.62% | 3.78 / 0.06 |
| `stream` | `lru-stream` | 1,149,153,500 | **1.0649x** | 1.0602x | 0.2281 | 62,009 | 3,517 | 118.27 | 94.63% | 3.78 / 0.07 |
| `stream` | `srrip-stream` | 1,149,073,500 | **1.0603x** | 1.0603x | 0.2281 | 62,009 | 3,517 | 118.27 | 94.63% | 3.78 / 0.07 |
| `mixed` | `lru` | 1,547,087,000 | - | 1.0054x | 0.3284 | 79,880 | 18,433 | 78.62 | 81.25% | 4.88 / 0.12 |
| `mixed` | `bip` | 1,373,041,000 | - | 1.1328x | 0.3700 | 65,850 | 32,462 | 64.81 | 66.98% | 4.02 / 0.13 |
| `mixed` | `srrip` | 1,555,415,500 | - | 1.0000x | 0.3266 | 80,564 | 17,749 | 79.29 | 81.95% | 4.92 / 0.12 |
| `mixed` | `ship-pc` | 1,364,603,500 | - | 1.1398x | 0.3723 | 65,890 | 32,423 | 64.85 | 67.02% | 4.02 / 0.13 |
| `mixed` | `lru-stream` | 1,362,865,500 | **1.1352x** | 1.1413x | 0.3728 | 65,768 | 32,545 | 64.73 | 66.90% | 4.01 / 0.12 |
| `mixed` | `srrip-stream` | 1,364,623,000 | **1.1398x** | 1.1398x | 0.3723 | 65,888 | 32,424 | 64.85 | 67.02% | 4.02 / 0.12 |
| `phase` | `lru` | 1,306,660,000 | - | 1.0006x | 0.2508 | 67,576 | 14,336 | 103.10 | 82.50% | 4.12 / 0.25 |
| `phase` | `bip` | 1,412,403,000 | - | 0.9257x | 0.2320 | 75,700 | 6,213 | 115.50 | 92.42% | 4.62 / 0.23 |
| `phase` | `srrip` | 1,307,466,500 | - | 1.0000x | 0.2506 | 67,908 | 14,003 | 103.61 | 82.90% | 4.14 / 0.25 |
| `phase` | `ship-pc` | 1,374,973,500 | - | 0.9509x | 0.2383 | 71,847 | 10,065 | 109.62 | 87.71% | 4.39 / 0.28 |
| `phase` | `lru-stream` | 1,233,364,000 | **1.0594x** | 1.0601x | 0.2657 | 64,069 | 17,844 | 97.75 | 78.22% | 3.91 / 0.07 |
| `phase` | `srrip-stream` | 1,233,778,000 | **1.0597x** | 1.0597x | 0.2656 | 64,061 | 17,850 | 97.74 | 78.21% | 3.91 / 0.07 |
| `519.lbm_r` | `lru` | 15,016,033,000 | - | 1.0000x | 0.6660 | 433,057 | 4 | 21.65 | 100.00% | 26.43 / 6.71 |
| `519.lbm_r` | `bip` | 14,976,830,500 | - | 1.0027x | 0.6677 | 433,060 | 2 | 21.65 | 100.00% | 26.43 / 6.72 |
| `519.lbm_r` | `srrip` | 15,016,551,500 | - | 1.0000x | 0.6659 | 433,058 | 3 | 21.65 | 100.00% | 26.43 / 6.71 |
| `519.lbm_r` | `ship-pc` | 14,988,873,500 | - | 1.0018x | 0.6672 | 433,060 | 2 | 21.65 | 100.00% | 26.43 / 6.51 |
| `519.lbm_r` | `lru-stream` | 14,986,362,000 | **1.0020x** | 1.0020x | 0.6673 | 433,057 | 4 | 21.65 | 100.00% | 26.43 / 6.50 |
| `519.lbm_r` | `srrip-stream` | 14,985,488,000 | **1.0021x** | 1.0021x | 0.6673 | 433,057 | 4 | 21.65 | 100.00% | 26.43 / 6.50 |
| `505.mcf_r` | `lru` | 22,933,611,000 | - | 1.0113x | 0.4360 | 769,624 | 285,644 | 38.48 | 72.93% | 46.97 / 2.13 |
| `505.mcf_r` | `bip` | 23,995,495,500 | - | 0.9666x | 0.4167 | 805,012 | 250,308 | 40.25 | 76.28% | 49.13 / 1.30 |
| `505.mcf_r` | `srrip` | 23,193,637,500 | - | 1.0000x | 0.4312 | 777,855 | 277,377 | 38.89 | 73.71% | 47.48 / 2.02 |
| `505.mcf_r` | `ship-pc` | 23,142,348,500 | - | 1.0022x | 0.4321 | 774,011 | 281,302 | 38.70 | 73.34% | 47.24 / 1.38 |
| `505.mcf_r` | `lru-stream` | 22,847,095,000 | **1.0038x** | 1.0152x | 0.4377 | 764,320 | 290,930 | 38.22 | 72.43% | 46.65 / 2.01 |
| `505.mcf_r` | `srrip-stream` | 23,076,691,000 | **1.0051x** | 1.0051x | 0.4333 | 771,778 | 283,457 | 38.59 | 73.14% | 47.11 / 1.90 |
| `557.xz_r` | `lru` | 8,185,049,500 | - | 1.0001x | 1.2217 | 12,925 | 23,775 | 0.65 | 35.22% | 0.79 / 0.55 |
| `557.xz_r` | `bip` | 8,184,132,500 | - | 1.0002x | 1.2219 | 13,014 | 23,708 | 0.65 | 35.44% | 0.79 / 0.56 |
| `557.xz_r` | `srrip` | 8,185,570,000 | - | 1.0000x | 1.2217 | 13,006 | 23,692 | 0.65 | 35.44% | 0.79 / 0.55 |
| `557.xz_r` | `ship-pc` | 8,180,702,500 | - | 1.0006x | 1.2224 | 12,939 | 23,771 | 0.65 | 35.25% | 0.79 / 0.55 |
| `557.xz_r` | `lru-stream` | 8,180,576,000 | **1.0005x** | 1.0006x | 1.2224 | 12,893 | 23,826 | 0.64 | 35.11% | 0.79 / 0.55 |
| `557.xz_r` | `srrip-stream` | 8,179,820,500 | **1.0007x** | 1.0007x | 1.2225 | 12,898 | 23,766 | 0.64 | 35.18% | 0.79 / 0.55 |
| `520.omnetpp_r` | `lru` | 10,877,171,000 | - | 0.9977x | 0.9194 | 25,591 | 447,721 | 1.28 | 5.41% | 1.56 / 0.66 |
| `520.omnetpp_r` | `bip` | 10,893,959,000 | - | 0.9961x | 0.9179 | 26,072 | 447,914 | 1.30 | 5.50% | 1.59 / 0.67 |
| `520.omnetpp_r` | `srrip` | 10,851,753,500 | - | 1.0000x | 0.9215 | 25,053 | 448,030 | 1.25 | 5.30% | 1.53 / 0.66 |
| `520.omnetpp_r` | `ship-pc` | 10,881,642,000 | - | 0.9973x | 0.9190 | 25,035 | 451,080 | 1.25 | 5.26% | 1.53 / 0.68 |
| `520.omnetpp_r` | `lru-stream` | 10,919,732,500 | **0.9961x** | 0.9938x | 0.9158 | 26,269 | 445,883 | 1.31 | 5.56% | 1.60 / 0.68 |
| `520.omnetpp_r` | `srrip-stream` | 10,879,589,500 | **0.9974x** | 0.9974x | 0.9192 | 25,380 | 446,483 | 1.27 | 5.38% | 1.55 / 0.68 |
| `531.deepsjeng_r` | `lru` | 64,074,456,000 | - | 0.9879x | 0.1561 | 715,613 | 31,495 | 35.78 | 95.78% | 43.68 / 43.63 |
| `531.deepsjeng_r` | `bip` | 63,603,863,000 | - | 0.9952x | 0.1572 | 717,955 | 29,322 | 35.90 | 96.08% | 43.82 / 43.67 |
| `531.deepsjeng_r` | `srrip` | 63,301,217,500 | - | 1.0000x | 0.1580 | 715,907 | 31,193 | 35.80 | 95.82% | 43.70 / 43.62 |
| `531.deepsjeng_r` | `ship-pc` | 63,594,782,000 | - | 0.9954x | 0.1572 | 716,926 | 30,142 | 35.85 | 95.97% | 43.76 / 43.65 |
| `531.deepsjeng_r` | `lru-stream` | 63,534,123,500 | **1.0085x** | 0.9963x | 0.1574 | 715,613 | 31,492 | 35.78 | 95.78% | 43.68 / 43.66 |
| `531.deepsjeng_r` | `srrip-stream` | 63,541,354,500 | **0.9962x** | 0.9962x | 0.1574 | 715,703 | 31,396 | 35.79 | 95.80% | 43.68 / 43.66 |

### Geometric Mean Speedups (Equal-Weight Across Workloads)
- **Core Microbenchmarks (3 pure-ROI)**: `lru-stream` vs `lru` = **1.0860x**, `srrip-stream` vs `srrip` = **1.0860x**
- **SPEC CPU2017 (5 apps)**: `lru-stream` vs `lru` = **1.0022x**, `srrip-stream` vs `srrip` = **1.0003x**
- **All 8 Workloads Combined**: `lru-stream` vs `lru` = **1.0328x**, `srrip-stream` vs `srrip` = **1.0316x**

![LLC MPKI and Miss Rate](figures/fig2_llc_mpki_missrate.png)

![DRAM Traffic](figures/fig3_dram_traffic.png)

## 2. Stream Detector Activity & Counter Invariants (`SRRIP+stream`)

![Detector Behavior](figures/fig4_detector_behavior.png)

| Workload | `packetFills` | `trainedFills` | PC Coverage | `streamOverrides` | `overrides / trained` | `collisions` | Collision Rate | Invariants |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `stream` | 62,506 | 62,008 | 100.00% | 61,995 | 99.98% | 0 | 0.000% | OK |
| `mixed` | 65,889 | 65,882 | 100.00% | 65,536 | 99.47% | 1 | 0.002% | OK |
| `phase` | 64,559 | 64,060 | 100.00% | 64,018 | 99.93% | 0 | 0.000% | OK |
| `519.lbm_r` | 448,115 | 433,022 | 100.00% | 326,884 | 75.49% | 11 | 0.003% | OK |
| `505.mcf_r` | 773,448 | 771,778 | 100.00% | 225,970 | 29.28% | 315 | 0.041% | OK |
| `557.xz_r` | 15,042 | 12,700 | 100.00% | 5,905 | 46.50% | 1,917 | 15.094% | OK |
| `520.omnetpp_r` | 26,672 | 20,746 | 100.00% | 4,827 | 23.27% | 3,956 | 19.069% | OK |
| `531.deepsjeng_r` | 1,426,570 | 714,347 | 100.00% | 710,292 | 99.43% | 375 | 0.052% | OK |

## 3. When Stream Classification Causes Regressions (Controlled & SPEC CPU2017 Evidence)

![Regression and Capacity](figures/fig6_regression_and_capacity.png)

### (a) Controlled Failure Mode: `cyclic` (192 KiB Reusable Sequential Array × 8 Passes in 256 KiB LLC)

After filling the 256 KiB LLC with non-streaming background lines, scanning a reusable 192 KiB array 8 times with a regular `+64B` stride exposes the fundamental limitation of stride-only insertion without reuse/hit feedback:

| Policy | ROI `simTicks` | Speedup vs SRRIP | ROI IPC | LLC Misses | LLC Hits | Miss Rate | `streamOverrides` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `lru` | 125,667,000 | **1.0456x** | 0.7825 | 3,067 | 21,504 | 12.48% | - |
| `bip` | 332,280,000 | **0.3955x** | 0.2959 | 17,062 | 7,508 | 69.44% | - |
| `srrip` | 131,400,500 | **1.0000x** | 0.7483 | 3,439 | 21,132 | 14.00% | - |
| `ship-pc` | 182,024,000 | **0.7219x** | 0.5402 | 6,764 | 17,803 | 27.53% | - |
| `lru-stream` | 343,869,500 | **0.3821x** | 0.2860 | 17,719 | 6,853 | 72.11% | 16,094 |
| `srrip-stream` | 387,066,000 | **0.3395x** | 0.2540 | 20,729 | 3,843 | 84.36% | 19,690 |

- Plain `lru` (`12.48%` MR) and `srrip` (`14.00%` MR) cache all 192 KiB on pass 1 and hit passes 2–8.
- `srrip-stream` misclassifies **19,690 fills** as non-reusable streaming (`RRPV=3`), causing self-eviction against stale background lines (`RRPV=2`): misses jump **6.0x** (`3,439 -> 20,729`, `84.36%` MR) and performance collapses to **`0.3395x` (-66.0%)**—worse than `ship-pc` (`0.7219x`), which recovers via hit feedback.

### (b) Real-World SPEC CPU2017 Regressions (`520.omnetpp_r` & `531.deepsjeng_r`)

- **`520.omnetpp_r`** (high-reuse discrete-event network simulator, `94.7%` LLC hit rate): `srrip-stream` misclassifies **23.3%** of fills (`4,827 / 20,746`) with **19.1% PC-table aliasing** (`3,956` collisions), increasing LLC misses by **+327 (+1.31%, `25,053 -> 25,380`)** and yielding `0.9974x`.
- **`531.deepsjeng_r`** (high-MPKI chess search engine, `35.8` MPKI): **99.4%** of fills trigger `streamOverrides`, causing a **`0.9962x` (-0.38%)** execution-time regression under `srrip-stream`.

## 4. Rigor & Verification Checks

- **Stage 6B Disabled Equivalence (6/6 runs)**: `lru` vs `lru-stream --disable-stream` and `srrip` vs `srrip-stream --disable-stream` produce **bit-for-bit identical** `simTicks`, `simInsts`, `numCycles`, LLC hits/misses, and DRAM bytes across `stream`, `mixed`, and `phase` (`trainedFills == 0`, `streamOverrides == 0`).
- **Deterministic Reproducibility Check**: Independent re-run of `mixed-srrip-stream` (ROI) yielded **EXACT BIT-FOR-BIT MATCH** (`simTicks = 1,364,623,000` vs `1,364,623,000`).

### Probabilistic Baseline (`BIP`) Multi-Seed Variance (`--seed 1, 2, 3`)

| Workload | Seed | ROI `simTicks` | Speedup vs SRRIP | LLC Misses | Miss Rate |
|---|---:|---:|---:|---:|---:|
| `mixed` | 1 | 1,373,475,500 | 1.1325x | 65,872 | 67.00% |
| `mixed` | 2 | 1,371,789,000 | 1.1339x | 65,856 | 66.99% |
| `mixed` | 3 | 1,372,829,500 | 1.1330x | 65,863 | 66.99% |
| `mixed` *(summary)* | 1..3 | mean=1.1331x | std=0.0007 | range=[1.1325x, 1.1339x] | - |
| `505.mcf_r` | 1 | 23,995,495,500 | 0.9666x | 805,012 | 76.28% |
| `505.mcf_r` | 2 | 23,992,181,500 | 0.9667x | 804,976 | 76.28% |
| `505.mcf_r` | 3 | 23,993,689,500 | 0.9667x | 804,857 | 76.27% |
| `505.mcf_r` *(summary)* | 1..3 | mean=0.9667x | std=0.0001 | range=[0.9666x, 0.9667x] | - |

## 5. Sensitivity Studies

![Sensitivity](figures/fig5_sensitivity.png)

### (a) `mixed` Stream Chunk Size Sweep (`hot=128 KiB, stream=4096 KiB, LLC=256 KiB`)

| Chunk Size | `lru` (vs SRRIP) | `srrip` | `lru-stream` (vs LRU) | `srrip-stream` (vs SRRIP) | `srrip` Miss Rate -> `srrip-stream` Miss Rate |
|---:|---:|---:|---:|---:|---|
| 64 KiB | 1.0024x | 1.0000x | **1.0013x** | **1.0025x** | 20.17% -> **20.04%** |
| 256 KiB | 0.9156x | 1.0000x | **1.2585x** | **1.1520x** | 64.17% -> **50.39%** |
| 512 KiB | 1.0057x | 1.0000x | **1.1352x** | **1.1393x** | 81.95% -> **67.02%** |
| 1024 KiB | 1.0010x | 1.0000x | **1.0640x** | **1.0646x** | 87.72% -> **80.05%** |

### (b) `mixed` LLC Capacity Sweep (`128 KiB / 256 KiB / 512 KiB`, 8-way)

| LLC Size | Way Size | `lru-stream` vs `lru` | `srrip-stream` vs `srrip` | `srrip` -> `srrip-stream` Miss Rate | L2 `CleanEvict` MSHR Misses (`lru-stream`) |
|---|---:|---:|---:|---|---:|
| 128KiB | 16 KiB | **1.1460x** | **1.1343x** | 86.25% -> 71.29% | 65,589 |
| 256KiB | 32 KiB | **1.1352x** | **1.1398x** | 81.95% -> 67.02% | 60,489 |
| 512KiB | 64 KiB | **1.0023x** | **1.0000x** | 78.90% -> 79.15% | 808 |

- **Cache-Hierarchy Finding at 512 KiB LLC**: When LLC way size (`64 KiB`) exceeds L1D size (`32 KiB`), L1D evicts streaming lines while they are still resident in L2 and sends `CleanEvict` notifications that **hit in L2** (`CleanEvict` MSHR misses drop from `60,489` at 256 KiB to `808` at 512 KiB), invoking `touch()` and inadvertently promoting streaming lines from `RRPV=3` back to `RRPV=0` (`lastTouchTick=curTick`).

### (c) `557.xz_r` Detector Table Size Sensitivity (`256` vs `1024` Entries)

| Policy | Table Entries | Storage Estimate | `collisions` | Collision Rate | `streamOverrides` | ROI `simTicks` | LLC Misses |
|---|---:|---:|---:|---:|---:|---:|---:|
| `lru-stream` | 256 | 6.125 KiB | 1,920 | 15.13% | 5,905 | 8,180,576,000 | 12,893 |
| `lru-stream` | 1024 | 24.5 KiB | 522 | 4.11% | 5,964 | 8,179,425,000 | 12,894 |
| `srrip-stream` | 256 | 6.125 KiB | 1,917 | 15.09% | 5,905 | 8,179,820,500 | 12,898 |
| `srrip-stream` | 1024 | 24.5 KiB | 512 | 4.03% | 5,955 | 8,180,734,000 | 12,895 |

## 6. Hardware Overhead & Limitations

- **Logical Storage Estimate**: 196 bits/entry (`valid` 1 + `stride_valid` 1 + `PC` 64 + `last_block` 64 + `stride` 64 + `confidence` 2) × 256 entries = **6.125 KiB** (vs. SHiP-PC's 16,384-entry SHCT + per-block signature metadata). Enlarging to 1,024 entries costs **24.5 KiB**.
- **Modeling & Architectural Limitations**:
  1. **No hit/reuse feedback**: regular-but-reusable accesses near LLC capacity suffer severe self-eviction regression (demonstrated by `cyclic`: `0.3395x`, and mildly by `520.omnetpp_r`: `+1.31%` misses).
  2. **O3/DRAM fill-order reordering & pointer chasing**: limits stream coverage on irregular workloads like `505.mcf_r` (`29.3%` overrides).
  3. **Finite-table PC aliasing**: large code footprints (`557.xz_r`: `15.1%`, `520.omnetpp_r`: `19.1%`) experience direct-mapped collisions.
  4. **L1-to-L2 `CleanEvict` promotion**: when L2 way size exceeds L1D capacity (`512 KiB` LLC), `CleanEvict` hits in L2 can undo low-priority insertion unless `CleanEvict` is excluded from `touch()` promotion.
  5. **Other model simplifications**: detector lookup/update latency & energy are unmodeled; `ReadExResp` write-allocate proxy; no true LLC bypass; timestamp ties in `LRU+stream`.


---

## 7. Opt-In 12-Bit Hit-Feedback Extension (`--hit-feedback`, +384 B)

Adding a 12-bit LLC-capacity `reuseCooldown` counter (`0..4095`, +384 B total → **6.50 KiB**, zero LLC tag changes) to each detector entry mitigates `cyclic`'s self-eviction regression under gem5's default `CleanEvict` semantics (full ablation log in [`v2-hitfeedback-20261208T093521Z/V2_ABLATION_ANALYSIS.md`](v2-hitfeedback-20261208T093521Z/V2_ABLATION_ANALYSIS.md)):

| Workload | Policy Variant | Speedup vs SRRIP | LLC Misses | Hit-Vetoed Fills |
|---|---|---:|---:|---:|
| `cyclic` (192 KiB × 8) | `SHiP-PC` (16K SHCT) | 0.7219x | 6,764 | — |
| `cyclic` (192 KiB × 8) | `v1` (`srrip-stream`) | 0.3395x | 20,729 | 0 |
| `cyclic` (192 KiB × 8) | **`v1 + hit-feedback`** | **0.7515x** | **6,382 (-69.2%)** | 2,954 |
| `505.mcf_r` (1-core) | `v1` (`srrip-stream`) | 1.0051x | 771,778 | 0 |
| `505.mcf_r` (1-core) | `v1 + hit-feedback` | 1.0017x | 776,348 | 181,355 |
| `520.omnetpp_r` (1-core) | `v1` (`srrip-stream`) | 0.9974x | 25,380 | 0 |
| `520.omnetpp_r` (1-core) | `v1 + hit-feedback` | 0.9936x | 25,905 | 725 |

---

## 8. Two-Core Shared-LLC SPEC CPU2017 Evaluation (21/21 Complete Matrix)

![Two-Core Shared-LLC Results](figures/fig7_multicore.png)

Full per-run stats and analysis are archived in [`multicore-2c-20261208T112553Z/MULTICORE_ANALYSIS.md`](multicore-2c-20261208T112553Z/MULTICORE_ANALYSIS.md) and [`multicore-2c-20261208T112553Z/summary.csv`](multicore-2c-20261208T112553Z/summary.csv). Two `X86O3CPU` cores (private 32 KiB L1I/L1D, shared 256 KiB 8-way L2 LLC, 32 MSHRs, 4 GiB DRAM, `seed=1`) execute synchronized ROI windows ($\ge 20\text{M}$ insts/core under continuous contention):

| Mix (Core 0 + Core 1) | `LRU` | `BIP` | `SHiP-PC` | `LRU+stream` | `SRRIP+stream` | `SRRIP+str+HF` | Victim C1 MR (`SRRIP → +str`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `lbm+omnetpp` | 0.9900x | 1.1170x | 1.2298x | 1.2347x | **1.2433x** | 1.2424x | **36.78% → 8.03%** (`7.97%` w/ HF) |
| `lbm+mcf` | 1.0147x | 0.9806x | 1.0012x | **1.0329x** | 1.0127x | 1.0121x | 76.30% → 75.63% (`75.03%` LRU+str) |
| `lbm+xz` | 1.0053x | 1.0290x | 1.0400x | 1.0400x | **1.0406x** | 1.0403x | **80.62% → 49.47%** |
| **Geomean WS (vs SRRIP)** | 1.0033x | 1.0407x | 1.0859x | **1.0987x** | **1.0942x** | **1.0937x** | **+18.35% Victim IPC** |

- All three guided variants beat shared SRRIP on each original mix. On `lbm+mcf`, plain LRU (1.0147×) exceeds SRRIP+stream (1.0127×) and SRRIP+stream+HF (1.0121×). LRU+stream leads there at 1.0329×.
- With hit feedback, geometric mean WS relative to SRRIP changes from 1.0942× to 1.0937× (−0.053% relative to fill-only, using unrounded ratios). The Core 1 miss rate on `lbm+omnetpp` falls from 8.03% to 7.97%.
