# ENGG5101 Final Experimental Results & Report Summary

This report consolidates all verified gem5 experiments for **Stream-Guided Cache Insertion** across **3 Pure-ROI Microbenchmarks** (`stream`, `mixed`, `phase`) and **3 SPEC CPU2017 Benchmarks** (`519.lbm_r`, `505.mcf_r`, `557.xz_r`) over **6 LLC replacement policies** (`lru`, `bip`, `srrip`, `ship-pc`, `lru-stream`, `srrip-stream`), plus disabled equivalence controls, deterministic reproducibility checks, BIP multi-seed checks, and sensitivity sweeps.

All tables and figures can be regenerated directly from raw `stats.txt` files via:
```bash
python3 scripts/analyze_and_plot.py
```

## 1. Main 6-Workload × 6-Policy Results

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

### Geometric Mean Speedups (Equal-Weight Across Workloads)
- **Microbenchmarks (3 pure-ROI)**: `lru-stream` vs `lru` = **1.0860x**, `srrip-stream` vs `srrip` = **1.0860x**
- **SPEC CPU2017 (3 apps)**: `lru-stream` vs `lru` = **1.0021x**, `srrip-stream` vs `srrip` = **1.0026x**
- **All 6 Workloads Combined**: `lru-stream` vs `lru` = **1.0432x**, `srrip-stream` vs `srrip` = **1.0435x**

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

## 3. Rigor & Verification Checks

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

## 4. Sensitivity Studies

![Sensitivity](figures/fig5_sensitivity.png)

### (a) `mixed` Stream Chunk Size Sweep (`hot=128 KiB, stream=4096 KiB, LLC=256 KiB`)

| Chunk Size | `lru` (vs SRRIP) | `srrip` | `lru-stream` (vs LRU) | `srrip-stream` (vs SRRIP) | `srrip` Miss Rate -> `srrip-stream` Miss Rate |
|---:|---:|---:|---:|---:|---|
| 64 KiB | 1.0024x | 1.0000x | **1.0013x** | **1.0025x** | 20.17% -> **20.04%** |
| 256 KiB | 0.9156x | 1.0000x | **1.2585x** | **1.1520x** | 64.17% -> **50.39%** |
| 512 KiB | 1.0057x | 1.0000x | **1.1352x** | **1.1393x** | 81.95% -> **67.02%** |
| 1024 KiB | 1.0010x | 1.0000x | **1.0640x** | **1.0646x** | 87.72% -> **80.05%** |

### (b) `557.xz_r` Detector Table Size Sensitivity (`256` vs `1024` Entries)

| Policy | Table Entries | Storage Estimate | `collisions` | Collision Rate | `streamOverrides` | ROI `simTicks` | LLC Misses |
|---|---:|---:|---:|---:|---:|---:|---:|
| `lru-stream` | 256 | 6.125 KiB | 1,920 | 15.13% | 5,905 | 8,180,576,000 | 12,893 |
| `lru-stream` | 1024 | 24.5 KiB | 522 | 4.11% | 5,964 | 8,179,425,000 | 12,894 |
| `srrip-stream` | 256 | 6.125 KiB | 1,917 | 15.09% | 5,905 | 8,179,820,500 | 12,898 |
| `srrip-stream` | 1024 | 24.5 KiB | 512 | 4.03% | 5,955 | 8,180,734,000 | 12,895 |

## 5. Hardware Overhead & Limitations

- **Logical Storage Estimate**: 196 bits/entry (`valid` 1 + `stride_valid` 1 + `PC` 64 + `last_block` 64 + `stride` 64 + `confidence` 2) × 256 entries = **6.125 KiB** (vs. SHiP-PC's 16,384-entry SHCT). Enlarging to 1,024 entries costs **24.5 KiB**.
- **Modeling Limitations**: Lookup/update latency and energy of the detector table are not modeled; training occurs on eligible read-like LLC fill completions (subject to O3/memory fill reordering, `ReadExResp` write-allocate proxy, no hit feedback, finite-table PC aliasing as directly observed in `557.xz_r`, and timestamp ties in `LRU+stream`).
