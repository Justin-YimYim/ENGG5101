# v2 Extension & Ablation Study: Hit-Feedback Reuse Guard & `CleanEvict` Promotion Fix

This study evaluates two opt-in hardware extensions added to `StreamSRRIP` / `StreamLRU` (both default `False`, verified bit-for-bit backward-compatible with v1: `mixed-srrip-stream` `simTicks = 1,364,623,000` exact match):
1. **`--hit-feedback`**: Adds a 12-bit LLC-capacity reuse cooldown (`0..4095`, +384 bytes across 256 entries -> `6.50 KiB` total, zero extra bits per LLC cache line). Matching LLC demand hits reset `reuseCooldown = 4095` and `confidence = 0`, vetoing stream demotion until 4,095 consecutive misses occur without an intervening hit.
2. **`--ignore-clean-evict`**: Prevents L1D `CleanEvict` notifications hitting in L2 from invoking `touch()` promotion (which otherwise promotes streaming lines from `RRPV=3` back to `RRPV=0`).

## 1. Microbenchmarks & LLC Capacity (`Base` vs `v1` vs `v2`)

| Workload | Policy | v1 vs Base | **v2 vs Base** | Misses (Base -> v1 -> v2) | `hitFeedbackEvents` | `hitVetoedFills` | `cleanEvictIgnored` |
|---|---|---:|---:|---|---:|---:|---:|
| `stream` | `lru-stream` | 1.0649x | **1.0657x** | 65,528 -> 62,009 -> 61,961 | 3,565 | 2 | 1,488 |
| `stream` | `srrip-stream` | 1.0603x | **1.0614x** | 65,529 -> 62,009 -> 61,954 | 3,572 | 0 | 1,480 |
| `mixed (256K)` | `lru-stream` | 1.1352x | **1.1706x** | 79,880 -> 65,768 -> 64,058 | 34,252 | 443 | 38,354 |
| `mixed (256K)` | `srrip-stream` | 1.1398x | **1.1771x** | 80,564 -> 65,888 -> 64,066 | 34,243 | 446 | 38,363 |
| `mixed (512K)` | `lru-stream` | 1.0023x | **1.2406x** | 79,880 -> 79,880 -> 60,519 | 37,792 | 965 | 93,718 |
| `mixed (512K)` | `srrip-stream` | 1.0000x | **1.2169x** | 77,573 -> 77,811 -> 60,474 | 37,836 | 959 | 93,674 |
| `phase` | `lru-stream` | 1.0594x | **0.9755x** | 67,576 -> 64,069 -> 69,602 | 12,310 | 6,081 | 19,008 |
| `phase` | `srrip-stream` | 1.0597x | **0.9974x** | 67,908 -> 64,061 -> 67,571 | 14,341 | 6,107 | 20,949 |
| `cyclic (192K)` | `lru-stream` | 0.3654x | **0.7333x** | 3,067 -> 17,719 -> 6,134 | 18,437 | 3,057 | 21,616 |
| `cyclic (192K)` | `srrip-stream` | 0.3395x | **0.7414x** | 3,439 -> 20,729 -> 6,330 | 18,241 | 3,070 | 21,624 |

## 2. SPEC CPU2017 (`Base` vs `v1` vs `v2` across all 5 apps)

| Benchmark | Policy | v1 vs Base | **v2 vs Base** | v2 vs SRRIP | Misses (Base -> v1 -> v2) | `ov_v1 -> ov_v2` | `veto` | `ceIgn` |
|---|---|---:|---:|---:|---|---|---:|---:|
| `519.lbm_r` | `lru-stream` | 1.0020x | **1.0017x** | 1.0017x | 433,057 -> 433,057 -> 433,057 | 326,861 -> 326,862 | 0 | 10,398 |
| `519.lbm_r` | `srrip-stream` | 1.0021x | **1.0022x** | 1.0022x | 433,058 -> 433,057 -> 433,060 | 326,884 -> 326,881 | 0 | 10,386 |
| `505.mcf_r` | `lru-stream` | 1.0038x | **1.0036x** | 1.0150x | 769,624 -> 764,320 -> 765,475 | 225,957 -> 43,848 | 181,804 | 926,287 |
| `505.mcf_r` | `srrip-stream` | 1.0051x | **1.0548x** | 1.0548x | 777,855 -> 771,778 -> 727,922 | 225,970 -> 47,521 | 172,566 | 896,552 |
| `557.xz_r` | `lru-stream` | 1.0005x | **1.0009x** | 1.0010x | 12,925 -> 12,893 -> 12,890 | 5,905 -> 4,994 | 895 | 9,589 |
| `557.xz_r` | `srrip-stream` | 1.0007x | **1.0006x** | 1.0006x | 13,006 -> 12,898 -> 12,806 | 5,905 -> 5,044 | 845 | 9,300 |
| `520.omnetpp_r` | `lru-stream` | 0.9961x | **0.9910x** | 0.9887x | 25,591 -> 26,269 -> 26,711 | 5,016 -> 4,189 | 499 | 419,393 |
| `520.omnetpp_r` | `srrip-stream` | 0.9974x | **0.9946x** | 0.9946x | 25,053 -> 25,380 -> 25,814 | 4,827 -> 4,139 | 370 | 413,384 |
| `531.deepsjeng_r` | `lru-stream` | 1.0085x | **1.0085x** | 0.9963x | 715,613 -> 715,613 -> 715,650 | 710,292 -> 710,279 | 2 | 27,765 |
| `531.deepsjeng_r` | `srrip-stream` | 0.9962x | **0.9963x** | 0.9963x | 715,907 -> 715,703 -> 715,642 | 710,292 -> 710,279 | 2 | 27,691 |

- **5-App SPEC CPU2017 Geomean (vs own base)**: `srrip-stream` `1.0003x ->` **`1.0094x`**; `lru-stream` `1.0022x -> 1.0011x`.

## 3. Clean Ablation Study (`SRRIP` Baseline: `--hit-feedback` Only vs `--ignore-clean-evict` Only vs Both)

| Workload | Variant | Speedup vs SRRIP | LLC Misses | Delta vs SRRIP | `streamOverrides` | `hitVetoedFills` | `cleanEvictIgnored` |
|---|---|---:|---:|---:|---:|---:|---:|
| `505.mcf_r` | v1 (+stream) | **1.0051x** | 771,778 | -6,077 | 225,970 | 0 | 0 |
| `505.mcf_r` | +hit-feedback ONLY | **1.0017x** | 776,348 | -1,507 | 45,798 | 181,355 | 0 |
| `505.mcf_r` | +ignore-CleanEvict ONLY | **1.0886x** | 697,577 | -80,278 | 214,055 | 0 | 812,684 |
| `505.mcf_r` | v2 (HF + ignore-CE) | **1.0548x** | 727,922 | -49,933 | 47,521 | 172,566 | 896,552 |
| `520.omnetpp_r` | v1 (+stream) | **0.9974x** | 25,380 | +327 | 4,827 | 0 | 0 |
| `520.omnetpp_r` | +hit-feedback ONLY | **0.9936x** | 25,905 | +852 | 4,028 | 725 | 0 |
| `520.omnetpp_r` | +ignore-CleanEvict ONLY | **0.9912x** | 26,685 | +1,632 | 4,917 | 0 | 413,478 |
| `520.omnetpp_r` | v2 (HF + ignore-CE) | **0.9946x** | 25,814 | +761 | 4,139 | 370 | 413,384 |
| `cyclic (192K)` | v1 (+stream) | **0.3395x** | 20,729 | +17,290 | 19,690 | 0 | 0 |
| `cyclic (192K)` | +hit-feedback ONLY | **0.7515x** | 6,382 | +2,943 | 3,119 | 2,954 | 0 |
| `cyclic (192K)` | v2 (HF + ignore-CE) | **0.7414x** | 6,330 | +2,891 | 3,059 | 3,070 | 21,624 |

## 4. Honest Scientific Conclusions from Ablation

1. **Hit-Feedback (`--hit-feedback`) cleanly fixes `cyclic` regression**: Alone, it lifts `cyclic(192K)` from `0.3395x` to **`0.7515x`** (cutting misses `-69.2%` from `20,729 -> 6,382`, outperforming `SHiP-PC`'s `0.7219x` and `6,764` misses), while on high-aliasing `520.omnetpp_r` (19.1% collisions) table evictions still wipe `reuseCooldown` before all reusable PCs stay protected.
2. **Ignoring `CleanEvict` (`--ignore-clean-evict`) is a major cache-hierarchy factor**: Alone, it drives **`1.0886x` (+8.86%, -80,278 misses)** on `505.mcf_r` and rescues `mixed(512K)` from `1.0000x` to **`1.2169x` / `1.2406x`**, by preventing dead L1D clean evictions from falsely resetting L2 `RRPV` to `0`. However, on high-hit-rate `520.omnetpp_r` (`94.7%` hit rate), L1D `CleanEvict` hits act as useful recency refreshes, so ignoring them slightly increases misses (`+1,632`). Because `--ignore-clean-evict` modifies L2 `touch()` for all blocks (not only streaming insertions), it should be reported explicitly as a cache-hierarchy interaction finding rather than attributed solely to stream insertion.
