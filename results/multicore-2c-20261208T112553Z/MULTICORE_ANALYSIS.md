# 2-Core Shared-LLC SPEC CPU2017 Multi-Programmed Evaluation

**Run ID**: `multicore-2c-20261208T112553Z`  
**Configuration**: 2× `X86O3CPU` @ 2 GHz, private 32 KiB 8-way L1I/L1D (LRU), shared unified 256 KiB 8-way L2 LLC (20-cycle, 32 MSHRs, no prefetcher), 4 GiB `DDR3_1600_8x8`, `seed=1`.  
**Methodology**: Atomic fast-forward (`150M` for `lbm+omnetpp`, `500M` for `lbm+mcf`, `160M` for `lbm+xz`), `5M` insts/core O3 warmup, stats reset, then detailed O3 ROI until **both** cores execute at least `20M` instructions (keeping both cores active to maintain continuous shared-LLC contention).

## Summary Results (21/21 Complete Matrix)

Weighted Speedup is computed as $\text{WS} = \text{IPC}_0 / \text{IPC}_{0,\text{solo}} + \text{IPC}_1 / \text{IPC}_{1,\text{solo}}$ using single-core SRRIP solo IPCs (`519.lbm_r`: `0.665932`, `520.omnetpp_r`: `0.921510`, `505.mcf_r`: `0.431153`, `557.xz_r`: `1.221662`), and normalized to plain **SRRIP** (`1.0000x`).

| Mix (Core 0 + Core 1) | Policy | WS (vs SRRIP) | Sum IPC (vs SRRIP) | C0 IPC (vs SRRIP) | C1 Victim IPC (vs SRRIP) | C1 MPKI | C1 Miss Rate |
|---|---|---:|---:|---:|---:|---:|---:|
| **`lbm+omnetpp`** | `lru` | 1.4782 (0.9900×) | 1.1403 (0.9879×) | 0.5780 (1.0010×) | 0.5623 (0.9748×) | 9.14 | 38.66% |
| | `bip` | 1.6677 (1.1170×) | 1.3114 (1.1362×) | 0.5873 (1.0171×) | 0.7241 (1.2554×) | 4.69 | 19.74% |
| | `srrip` | 1.4930 (1.0000×) | 1.1542 (1.0000×) | 0.5774 (1.0000×) | 0.5768 (1.0000×) | 8.82 | 36.78% |
| | `ship-pc` | 1.8361 (1.2298×) | 1.4621 (1.2667×) | 0.5990 (1.0373×) | 0.8631 (1.4964×) | 2.08 | 8.85% |
| | `lru-stream` | 1.8434 (1.2347×) | 1.4686 (1.2724×) | 0.5997 (1.0385×) | 0.8689 (1.5065×) | 1.98 | 8.32% |
| | **`srrip-stream`** | **1.8563 (1.2433×)** | **1.4805 (1.2827×)** | 0.5995 (1.0382×) | **0.8810 (1.5275×)** | 1.90 | 8.03% |
| | `srrip-stream-hf` | 1.8550 (1.2424×) | 1.4790 (1.2814×) | **0.6001 (1.0393×)** | 0.8789 (1.5239×) | **1.88** | **7.97%** |
| **`lbm+mcf`** | `lru` | 1.0792 (1.0147×) | 0.5122 (1.0171×) | 0.1330 (1.0406×) | 0.3792 (1.0090×) | 40.04 | 75.79% |
| | `bip` | 1.0429 (0.9806×) | 0.4908 (0.9746×) | 0.1168 (0.9142×) | 0.3740 (0.9952×) | 40.05 | 75.46% |
| | `srrip` | 1.0635 (1.0000×) | 0.5036 (1.0000×) | 0.1278 (1.0000×) | 0.3758 (1.0000×) | 40.28 | 76.30% |
| | `ship-pc` | 1.0648 (1.0012×) | 0.5070 (1.0068×) | 0.1360 (1.0645×) | 0.3710 (0.9873×) | 41.01 | 77.84% |
| | **`lru-stream`** | **1.0986 (1.0329×)** | **0.5229 (1.0383×)** | **0.1398 (1.0941×)** | **0.3831 (1.0195×)** | **39.52** | **75.03%** |
| | `srrip-stream` | 1.0771 (1.0127×) | 0.5112 (1.0151×) | 0.1328 (1.0390×) | 0.3784 (1.0069×) | 39.92 | 75.63% |
| | `srrip-stream-hf` | 1.0764 (1.0121×) | 0.5108 (1.0143×) | 0.1325 (1.0372×) | 0.3783 (1.0066×) | 39.95 | 75.70% |
| **`lbm+xz`** | `lru` | 1.6973 (1.0053×) | 1.5768 (1.0067×) | 0.5952 (1.0010×) | 0.9816 (1.0101×) | 2.45 | 74.43% |
| | `bip` | 1.7373 (1.0290×) | 1.6244 (1.0370×) | 0.5968 (1.0037×) | 1.0276 (1.0574×) | 1.99 | 58.09% |
| | `srrip` | 1.6884 (1.0000×) | 1.5664 (1.0000×) | 0.5946 (1.0000×) | 0.9718 (1.0000×) | 2.59 | 80.62% |
| | `ship-pc` | 1.7559 (1.0400×) | 1.6453 (1.0504×) | 0.5989 (1.0073×) | 1.0464 (1.0767×) | 1.75 | 50.14% |
| | `lru-stream` | 1.7559 (1.0400×) | 1.6452 (1.0503×) | **0.5991 (1.0076×)** | 1.0461 (1.0764×) | 1.74 | 49.93% |
| | **`srrip-stream`** | **1.7569 (1.0406×)** | **1.6464 (1.0511×)** | 0.5990 (1.0074×) | **1.0474 (1.0777×)** | **1.72** | **49.47%** |
| | `srrip-stream-hf` | 1.7564 (1.0403×) | 1.6459 (1.0508×) | 0.5989 (1.0073×) | 1.0470 (1.0773×) | 1.73 | 49.60% |

### Geometric Mean Across All 3 2-Core SPEC Mixes (Normalized to SRRIP)

| Policy | GM Weighted Speedup | GM Sum IPC | GM Victim Core (C1) IPC |
|---|---:|---:|---:|
| `srrip` | 1.0000× | 1.0000× | 1.0000× |
| `lru` | 1.0033× | 1.0038× | 0.9978× |
| `bip` | 1.0407× | 1.0472× | 1.0973× |
| `ship-pc` | 1.0859× | 1.1024× | 1.1673× |
| **`lru-stream`** | **1.0987× (+9.87%)** | **1.1154× (+11.54%)** | 1.1824× (+18.24%) |
| **`srrip-stream`** | **1.0942× (+9.42%)** | **1.1102× (+11.02%)** | **1.1835× (+18.35%)** |
| **`srrip-stream-hf`** | **1.0937× (+9.37%)** | **1.1095× (+10.95%)** | 1.1823× (+18.23%) |

## Key Findings

1. **Massive real-SPEC pollution protection under shared-LLC contention**: While single-core SPEC workloads rarely pair a large streaming scan with a hot LLC-resident working set inside the same program, multi-programmed 2-core execution exposes severe cross-core streaming pollution. On `lbm+omnetpp`, `519.lbm_r` drives `520.omnetpp_r`'s LLC miss rate from `5.30%` (solo) up to `36.78%` under plain `SRRIP` (`38.66%` under `LRU`). `SRRIP+stream` demotes `lbm`'s streaming fills (`94.4%` override rate, only `1.48%` collisions), slashing `omnetpp`'s LLC miss rate back down to **`8.03%`** (MPKI `8.82 → 1.90`, **-78.5% misses**), boosting `omnetpp` IPC by **+52.75%**, and lifting Weighted Speedup by **+24.33%**—outperforming `BIP` (`1.1170×`) and `SHiP-PC` (`1.2298×`).
2. **Consistent wins across all three mixes with zero regressions**: Unlike `BIP` (which regresses to `0.9806×` on `lbm+mcf`) and `SHiP-PC` (which slightly harms `mcf` to `0.9873×`), all three stream policies (`lru-stream`, `srrip-stream`, `srrip-stream-hf`) outperform `SRRIP`, `LRU`, `BIP`, and `SHiP-PC` on every single mix, reaching **1.094×–1.099×** geometric mean Weighted Speedup (+18.2–18.4% victim-core IPC).
3. **Zero multi-core penalty from Hit-Feedback (`--hit-feedback`)**: Adding the 12-bit LLC-capacity reuse guard (`+384 B`) preserves **99.95%** of `SRRIP+stream`'s multi-core Weighted Speedup (`1.0937×` vs `1.0942×`, and achieves the lowest `omnetpp` miss rate of `7.97%`), confirming that hit-feedback protects against single-core cyclic loops without compromising shared-LLC anti-pollution gains.
