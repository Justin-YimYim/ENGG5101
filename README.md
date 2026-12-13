# Augmenting SRRIP with Lightweight Hardware-Inferred Stream Information

**CUHK CENG5410–ENGG5101 Final Project (Fall 2026)**  
**Authors:** Chak Kwan Tse (1155192082), Ching Wai Justin Yim (1155270965)
This project tests whether a PC-indexed stride detector can protect reusable lines in a shared last-level cache. The detector uses 256 entries (6.125 KiB of logical metadata) and adds no per-line tag bits. It changes insertion priority on eligible fills. The optional 12-bit hit-feedback guard adds 384 B across the table.

**[Revision 2: figures, appendix tables and data sources](results/revision-2/README.md)** · [Results summary](results/FINAL_REPORT_SUMMARY.md) · [Build and run guide](REPRODUCING.md)

![Hardware architecture](results/figures/fig0_architecture.png)

## What changes with stream insertion?

- On the original `mixed` run, SRRIP+stream reaches **1.1398×** over SRRIP. Total LLC demand misses fall from 80,564 to 65,888 (18.2%). The counters do not separate hot-set misses from streaming misses.
- On the original two-core SPEC mixes, LRU+stream and SRRIP+stream reach **1.0987×** and **1.0942×** geometric mean weighted speedup (WS) relative to shared SRRIP. On `lbm+mcf`, however, plain LRU (1.0147×) beats SRRIP+stream (1.0127×).
- A reusable `cyclic` scan exposes a failure mode. The original SRRIP+stream run falls to **0.3395×**. Hit feedback cuts misses by 69.2% and raises performance to 0.7515×, still below SRRIP. On the three shared mixes the guard reduces geomean WS by 0.053% relative to fill-only SRRIP+stream.

## Four-policy comparison · separate build

The following results use **each policy's own baseline**, with the same workload and seed. All four policies benefit on all three two-core SPEC mixes. SHiP-PC gains the most relative to itself. With a common SRRIP reference, LRU+stream has the highest geomean WS (1.0933×). Single-core gains are small and each policy loses on at least one SPEC window.

![Fig. 4. Paired WS gain by policy and workload mix](results/revision-2/figures/fig4.png)

| Policy | Single-core SPEC speedup, GM of 5 | Two-core SPEC WS gain, GM of 3 | Single-core cyclic speedup, GM of seeds 0–4 |
|---|---:|---:|---:|
| LRU | 1.0043× | +8.84% | 0.3937× |
| SRRIP | 1.0003× | +8.67% | 0.4051× |
| BIP | 1.0004× | +2.01% | 0.8036× |
| SHiP-PC | 1.0001× | +11.91% | 0.7443× |

SPEC CPU2017 measurements use sampled `test` input windows at seed 1, not official benchmark scores. Among 78 cases, 77 passed the raw cycle check. For LRU on `lbm+omnetpp`, trace replay identified 119 pre-ROI idle cycles; the analysis uses elapsed ROI cycles. The raw check remains failed. [Window counters and validation](results/spec-policy-evaluation/VALIDATION.md).

| Additional experiments | Data and interpretation |
|---|---|
| Four microbenchmarks, GEMM and Jacobi-2D | [240 single-core runs, 120 matched pairs](results/extension-v1/REPORT.md) · [comparison with the original build](results/RESULTS_COMPARISON.md) |
| Five single-core SPEC windows and three two-core mixes | [Results](results/spec-policy-evaluation/RESULTS.md) · [ratios](results/spec-policy-evaluation/comparison.csv) · [per-window counters](results/spec-policy-evaluation/windows.csv) |
| Two-core microbenchmarks | [51 comparison runs, three solos and three seed checks](results/multicore-micro-20261211T171453Z/REPORT.md) · [per-case counters](results/multicore-micro-20261211T171453Z/summary.csv) |

## Original experiments · SRRIP reference

These are the original measurements used in Table II and Fig. 3, with the historical SHiP implementation. The separate study uses corrected SHiP training and different solo measurements. Even plain SRRIP misses differ between builds on `lbm` (433,058 vs. 60,276). The comparison does not isolate the effect of the patch. Do not combine the two sets of measurements.

### 1. Single-Core Pure-ROI Microbenchmarks & SPEC CPU2017 (256 KiB 8-Way LLC)

[Original single-core plot](results/figures/fig1_speedup.png) · [Detailed results and sensitivity studies](results/FINAL_REPORT_SUMMARY.md)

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

![Two-Core Shared-LLC SPEC](results/revision-2/figures/fig3.png)

| Mix (Core 0 + Core 1) | `LRU` | `BIP` | `SHiP-PC` | `LRU+stream` | `SRRIP+stream` | `SRRIP+str+HF` | Victim (C1) MR: `SRRIP → +str` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `lbm+omnetpp` | 0.9900× | 1.1170× | 1.2298× | 1.2347× | **1.2433×** | 1.2424× | **36.78% → 8.03%** (`7.97%` w/ HF) |
| `lbm+mcf` | 1.0147× | 0.9806× | 1.0012× | **1.0329×** | 1.0127× | 1.0121× | 76.30% → 75.63% (`75.03%` LRU+str) |
| `lbm+xz` | 1.0053× | 1.0290× | 1.0400× | 1.0400× | **1.0406×** | 1.0403× | **80.62% → 49.47%** |
| **Geomean WS (vs SRRIP)** | 1.0033× | 1.0407× | 1.0859× | **1.0987×** | **1.0942×** | **1.0937×** | — |

## Implementation and reproduction

| Component | Files |
|---|---|
| Detector, packet filtering and counters | [Stride detector](stream-policies/stream_detector.hh) · [training](stream-policies/stream_training.cc) · [SimObjects](stream-policies/StreamPolicies.py) |
| Insertion policies | [LRU](stream-policies/stream_lru_rp.cc) · [SRRIP](stream-policies/stream_srrip_rp.cc) · [BIP](stream-policies/stream_bip_rp.cc) · [SHiP-PC](stream-policies/stream_ship_pc_rp.cc) |
| Shared SHiP correction | [Patch](patches/ship-pr3781.patch): credit the stored insertion signature on hits and detrain lines that saw no reuse. Both SHiP-PC variants use this patch. |
| Simulation | [Setup](setup_and_run.sh) · [kernels](microbenchmarks/) · [single-core](run_gem5.py) · [two-core](run_gem5_multicore.py) · [suite](run_multicore_suite.py) · [tests](tests/) |

BIP+stream and SHiP-PC+stream support fill-only guidance. Hit feedback and the `CleanEvict` ablation are options for guided LRU and SRRIP. `streamOverrides` counts classifications; `actualInsertionChanges` counts changes to insertion priority.

To check the runner and print the default 21-case plan without downloading gem5 or running workloads:

```bash
mkdir -p .work/publish/non-spec
python3 -m unittest discover -s tests -p 'test_*.py'
python3 run_multicore_suite.py --dry-run
```

See [REPRODUCING.md](REPRODUCING.md) for the gem5 build, nine-policy plan and two-core microbenchmark stages. SPEC source, binaries and input datasets are not distributed. The default SPEC summary uses the historical solo IPCs. For the separate build, use [measured solo IPCs at matching fast-forward settings](results/spec-policy-evaluation/VALIDATION.md).
