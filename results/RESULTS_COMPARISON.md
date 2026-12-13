# Numerical results: shared historical runs and local corrected evaluation

Prepared 2026-12-09 (UTC). Documentation-only reconciliation; no new simulations.

Configuration update: the suite's `lbm+xz` fast-forward
is now 160M to match the saved actual run. The 150M source versus 160M saved-run
discrepancy was present at `5ad0da8` and is now resolved. Numerical tables remain
historical results; no simulations were rerun for this update.

## 1. What is being compared?

**The broad trends are consistent, but the numerical values are not an exact reproduction. These are different execution cohorts, not a controlled SHiP-patch A/B.**

- **Historical**: the collaborator's committed microbenchmark, single-core SPEC, hit-feedback and two-core results, inspected at repository commit `c4a78e9db9c44ffbf77c551f5bd73164f82a09e0`. The historical SHiP executable's exact patch state has not been established from the available build evidence; do not automatically label it “buggy SHiP.”
- **Local**: the earlier rebuilt, corrected-SHiP single-core evaluation: **240 cells = 160 microbenchmark + 80 PolyBench MEDIUM**, six workloads, eight policies, seeds **0–4**. All **120 base/stream pairs** have equal committed ROI instruction counts within their pair. These runs used the implementation based on `316be213236dd516f880dc0a134dee3f90bd377e`, before integration of the newer hit-feedback/two-core main.
- **Current integrated branch**: implementation commit `9b45ff45d5383c26610362602f11c174ff1494e9` passed build/regression and short single-/two-core smoke checks. **The 240-cell performance panel was not rerun on that commit.** Its smoke checks are not new SPEC or policy-performance measurements.

This note covers the principal four microbenchmarks, local GEMM/Jacobi results, the five historical single-core SPEC workloads, all three historical two-core mixes, and one illustrative cyclic HF ablation. It is not an exhaustive catalog of capacity/table-size/CleanEvict sweeps. SG means fill-based stream guidance; HF means the separate hit-feedback reuse guard. **SHiP+SG is not SRRIP+SG+HF.**

### Metric conventions

- Single-core normalized speedup: `simTicks(SRRIP) / simTicks(policy)`, using **the same cohort and workload**. Higher than 1 means faster; this is modeled time, not host wall-clock time.
- Local incremental SG speedup: `simTicks(base) / simTicks(base+SG)`, paired by workload and seed, then geometric mean (GM) across five seeds. Different columns have different base policies; they are not an absolute ranking.
- Historical ordinary microbenchmarks are single recorded runs without an explicit seed argument; the BIP logs explicitly report default seed **5489**. Historical cyclic uses seed **1**. Local tables aggregate seeds **0–4** unless explicitly marked seed 0. This is not a seed-matched cross-cohort comparison.
- Raw local and historical micro metrics below use the **first complete kernel-ROI statistics block**, excluding post-ROI exit work. SPEC/two-core metrics use the final complete detailed-ROI block. Demand misses include the unified LLC's demand classes, not just detector-eligible fills.
- Ratios are rounded to four decimals; calculations use unrounded saved counters. Repeating a deterministic policy over seeds does not create independent workload samples or establish a confidence interval.

## 2. Single-core microbenchmarks: direct numerical comparison

### 2.1 Six common policies, normalized to each cohort's own SRRIP

Historical rows use their recorded run; local rows are five-seed GMs. The local SHiP-PC timing values are identical across these five seeds for each of the four workloads, so their changes below are not explained by averaging those seeds.

| Workload | Cohort | LRU | BIP | SRRIP | SHiP-PC | LRU+SG | SRRIP+SG |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| stream | Historical | 0.9956 | 1.0262 | 1.0000 | 1.0603 | 1.0602 | 1.0603 |
| stream | Local | 0.9946 | 1.0262 | 1.0000 | 1.0416 | 1.0611 | 1.0611 |
| mixed | Historical | 1.0054 | 1.1328 | 1.0000 | 1.1398 | 1.1413 | 1.1398 |
| mixed | Local | 1.0069 | 1.1476 | 1.0000 | 1.0565 | 1.1583 | 1.1554 |
| phase | Historical | 1.0006 | 0.9257 | 1.0000 | 0.9509 | 1.0601 | 1.0597 |
| phase | Local | 0.9997 | 0.9244 | 1.0000 | 0.9397 | 1.0601 | 1.0595 |
| cyclic | Historical | 1.0456 | 0.3955 | 1.0000 | 0.7219 | 0.3821 | 0.3395 |
| cyclic | Local | 1.0299 | 0.4391 | 1.0000 | 0.4756 | 0.4054 | 0.4051 |

Both cohorts support benefits on stream/mixed and a serious cyclic-reuse failure for fill-only stream guidance. Exact rankings and magnitudes need not agree: for example, historical mixed SHiP-PC and SRRIP+SG are nearly tied, while local SRRIP+SG is faster than local corrected SHiP-PC. Corrected SHiP-PC still beats local SRRIP on stream/mixed but loses on phase/cyclic. A correctness fix is not a promise of universal performance improvement.

### 2.2 Selected raw counters behind the differences

Local entries in this table are **seed 0**, not a synthetic average run. All tick counts are simulated ticks.

| Workload | Policy | Historical ticks | Local ticks (seed 0) | Historical LLC misses | Local LLC misses (seed 0) |
| --- | ---: | ---: | ---: | ---: | ---: |
| stream | srrip | 1,218,374,500 | 1,219,021,000 | 65,529 | 65,529 |
| stream | ship-pc | 1,149,078,000 | 1,170,340,500 | 61,998 | 63,182 |
| stream | srrip-stream | 1,149,073,500 | 1,148,856,500 | 62,009 | 62,001 |
| mixed | srrip | 1,555,415,500 | 1,534,269,000 | 80,564 | 80,525 |
| mixed | ship-pc | 1,364,603,500 | 1,452,211,500 | 65,890 | 74,530 |
| mixed | srrip-stream | 1,364,623,000 | 1,327,913,500 | 65,888 | 65,920 |
| phase | srrip | 1,307,466,500 | 1,306,751,000 | 67,908 | 67,852 |
| phase | ship-pc | 1,374,973,500 | 1,390,676,000 | 71,847 | 74,170 |
| phase | srrip-stream | 1,233,778,000 | 1,233,341,500 | 64,061 | 64,077 |
| cyclic | srrip | 131,400,500 | 146,014,000 | 3,439 | 3,397 |
| cyclic | ship-pc | 182,024,000 | 306,988,000 | 6,764 | 14,970 |
| cyclic | srrip-stream | 387,066,000 | 360,455,500 | 20,729 | 18,793 |

The paired local baseline/SG runs have equal ROI instruction counts, but historical and local cohorts do not always match:

| Workload | Historical committed ROI instructions | Local committed ROI instructions |
| --- | ---: | ---: |
| stream | 524,304 | 524,302 |
| mixed | 1,016,024 | 1,016,024 |
| phase | 655,420 | 655,412 |
| cyclic | 196,665 | 196,657 |

Crucially, unchanged plain SRRIP on cyclic moves from **131,400,500 to 146,014,000 ticks** (**11.12% longer**). Therefore a cross-cohort SHiP difference cannot simply be assigned to the SHiP patch. A small instruction-count difference is evidence that execution is not perfectly matched; it does **not**, by itself, explain the size of the timing/miss difference.

## 3. Local eight-policy panel: incremental effect of stream guidance

Five-seed geometric mean of base ticks divided by SG ticks. GEMM and Jacobi-2D use PolyBench/C **MEDIUM**; all cells in this section are single-core. The local panel did **not** enable the newer HF/CleanEvict extensions.

| Workload | LRU+SG / LRU | BIP+SG / BIP | SRRIP+SG / SRRIP | SHiP-PC+SG / SHiP-PC |
| --- | ---: | ---: | ---: | ---: |
| stream | 1.0669 | 1.0249 | 1.0611 | 1.0086 |
| mixed | 1.1504 | 1.0020 | 1.1554 | 1.1036 |
| phase | 1.0604 | 0.9882 | 1.0595 | 0.9635 |
| cyclic | 0.3937 | 0.8036 | 0.4051 | 0.7443 |
| gemm | 1.1756 | 1.0068 | 1.1654 | 1.1545 |
| jacobi-2d | 1.0021 | 1.0002 | 0.9949 | 0.9943 |

- All four SG combinations help stream/mixed in this panel; all four regress on cyclic.
- BIP+SG and SHiP-PC+SG also regress on phase. BIP already usually inserts at low priority, so additional demotion often changes little; this is an implementation-consistent interpretation, not a causal ablation.
- GEMM supplies an additional numerical-kernel result, not a SPEC application score. Jacobi changes are small; fewer misses do not guarantee faster execution. Predictor latency, energy and PC-transport costs are not modeled.
- BIP is seed-sensitive: local phase BIP+SG/BIP ranges **0.9839–0.9964**, and cyclic **0.7990–0.8083**, across the five observed seeds. These are observed ranges, not confidence intervals.

## 4. Historical SPEC and hit-feedback results — no matched local rerun

### 4.1 Single-core SPEC: speedup relative to SRRIP

These are the collaborator's recorded test-input windows, seed 1, 5M warmup instructions and approximately 20M detailed instructions; fast-forward is workload-specific. Integer stopping boundaries can overshoot slightly. **No corrected local SPEC performance panel exists**, so there is no corresponding local column.

| SPEC workload | LRU | BIP | SRRIP | SHiP-PC | LRU+SG | SRRIP+SG |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 505.mcf_r | 1.0113 | 0.9666 | 1.0000 | 1.0022 | 1.0152 | 1.0051 |
| 519.lbm_r | 1.0000 | 1.0027 | 1.0000 | 1.0018 | 1.0020 | 1.0021 |
| 520.omnetpp_r | 0.9977 | 0.9961 | 1.0000 | 0.9973 | 0.9938 | 0.9974 |
| 531.deepsjeng_r | 0.9879 | 0.9952 | 1.0000 | 0.9954 | 0.9963 | 0.9962 |
| 557.xz_r | 1.0001 | 1.0002 | 1.0000 | 1.0006 | 1.0006 | 1.0007 |

### 4.2 Two-core SPEC: normalized Weighted Speedup

`WS(policy) = IPC_0(policy) / IPC_0(solo SRRIP) + IPC_1(policy) / IPC_1(solo SRRIP)`.
The table reports `WS(policy) / WS(shared SRRIP)`, **not a single-core speedup or simply a ratio of total simulated times**. Shared-run IPC is independently recomputed as committed instructions divided by cycles for each core. Historical recorded solo IPC constants are lbm **0.665932**, omnetpp **0.921510**, mcf **0.431153**, xz **1.221662**. Last-digit differences from other summaries can arise from using printed rounded IPC rather than integer counters; these constants are retained here to preserve the historical metric definition, not certified as matched references for a new runtime.

Two O3 cores at 2 GHz share a 256 KiB LLC with 32 MSHRs; each has private 32 KiB L1I/L1D. The saved runs use seed 1, 5M O3 warmup instructions/core, and stop the measured region after **both** cores reach at least 20M instructions while remaining active. Recorded fast-forward windows are 150M (`lbm+omnetpp`), 500M (`lbm+mcf`) and 160M (`lbm+xz`).

| Policy | lbm+omnetpp | lbm+mcf | lbm+xz | GM across three mixes |
| --- | ---: | ---: | ---: | ---: |
| lru | 0.9900 | 1.0147 | 1.0053 | 1.0033 |
| bip | 1.1170 | 0.9806 | 1.0290 | 1.0407 |
| srrip | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| ship-pc | 1.2298 | 1.0012 | 1.0400 | 1.0859 |
| lru-stream | 1.2347 | 1.0329 | 1.0400 | 1.0987 |
| srrip-stream | 1.2433 | 1.0127 | 1.0406 | 1.0942 |
| srrip-stream-hf | 1.2424 | 1.0121 | 1.0403 | 1.0937 |

**Local corrected two-core SPEC results: not run.** Do not fill this missing comparison with local single-core ratios or short startup smokes.

The historical table supports improvement over shared SRRIP in these three mixes, not every policy beating every baseline. For `lbm+mcf`, raw-derived WS is **1.07918648 for LRU** versus **1.07706973 for SRRIP+SG** under the constants above; LRU is slightly better. Keep that exception rather than claim universal dominance.

### 4.3 Historical cyclic HF-only ablation

| Historical cyclic variant | ROI ticks | LLC demand misses | Speedup vs historical SRRIP |
| --- | ---: | ---: | ---: |
| SRRIP | 131,400,500 | 3,439 | 1.0000 |
| SRRIP+SG | 387,066,000 | 20,729 | 0.3395 |
| SRRIP+SG+HF (HF-only ablation) | 174,858,500 | 6,382 | 0.7515 |

The retained HF-only row has **6,382 misses versus 20,729** for historical fill-only SG, or **69.21% fewer**. It still does not beat historical plain SRRIP on timing. This is historical ablation evidence, **not** a matched comparison against the local corrected-SHiP cohort, and does not establish that the new SHiP+SG variant has the same guard.

## 5. Why do the numerical results differ?

### Confirmed differences or unresolved provenance

| Factor | What the records establish | What that permits us to conclude |
|---|---|---|
| Rebuilt guest executables | The local receipt records GCC 13.3.0. The four microbenchmark C sources byte-match the earlier repository base; historical executable equivalence is not established. | Source equality is not executable equality. The old guest compiler is not independently verified; a reported simulator compiler version is not proof of the guest compiler. |
| Invocation and execution identity | Historical stream/mixed/phase use native default arguments; local runs pass the equivalent sizes explicitly. Executable paths differ. ROI instruction counts differ for stream/phase/cyclic. | Execution cohorts are not bit-for-bit matched. Equal workload sizes, or equal instruction counts for mixed, are not sufficient to establish identical execution/state. |
| Same cyclic explicit arguments | Both cyclic logs use `512 192 8`. | “We made the arguments explicit” cannot by itself explain the cyclic difference. |
| Seed protocol | Historical BIP ordinary-micro logs show default 5489, historical cyclic uses 1; local uses 0–4. | Seed choice can change randomized BIP insertion decisions. It is not a sufficient explanation for deterministic SHiP/SRRIP changes shown here. |
| SHiP implementation | The local build applies two corrections: dead/unreused lines receive negative training; hits credit the stored insertion signature rather than the current hit PC. The historical executable's patch state is unverified. | These semantics can affect learning, but neither the isolated performance effect nor its share of the cohort difference has been measured. |
| Algorithm/configuration cohort | The local 240-cell panel predates the main-branch HF/two-core integration. Single-core kernel ROIs, fixed-window SPEC and shared-LLC two-core runs are different experiments. | Do not pool these rows or treat HF-only and SHiP+SG as interchangeable methods. |
| Checked hardware control | The mixed SRRIP configs match in cache line size, 2 GHz clock, 512 MiB address range, LLC size/associativity/latencies and 16 MSHRs. | These checked geometry fields are not the cause of that control's difference; matching them does not establish identical binaries, PCs, warm state or entire configurations. |
| Recorded versus default window | Saved `lbm+xz` metadata and run log say **160M** fast-forward; the suite source at `5ad0da8` said **150M**. The source now uses **160M**. | This window discrepancy is resolved; matching the window alone does not establish an exact replay of the historical table. It was a separate multicore reproducibility issue, not an explanation of the earlier single-core micro differences. |

### Plausible mechanisms, not established causes

1. A different compiled binary can change instruction sequences and load PCs. PC-indexed SHiP/stream tables can then see different signatures, collisions or learning histories; code/data layout and cache mapping can also differ.
2. Different paths, `argv[0]`, explicit argument strings or environment can change the gem5 SE initial stack/layout. Initialization occurs before the kernel ROI with caches/predictors retained: resetting statistics does not flush that state. Thus identical logical arrays and ROI markers do not guarantee identical warm state.
3. Changed replacement training can change evictions and overlap of misses. More or fewer LLC misses do not map one-to-one to execution time because latency overlap, dependencies and contention matter.

None of these mechanisms has been isolated as the explanation for the observed cyclic discrepancy. The effects should not be assigned numerical percentages without a controlled experiment. Merely running on a faster/slower host is **not** a satisfactory explanation for different simulated counters when the deterministic runtime and complete simulated initial state are identical; host wall-clock duration is a separate quantity.

## 6. What can safely be said now?

- The local results **do not overturn the broad pollution-protection / cyclic-reuse trade-off** in the historical results. They do change some effect sizes and rankings.
- The local eight-policy comparisons are internally paired and retain negative outcomes. They do not establish cross-machine reproduction, patch-only causality, general application superiority or performance of the newly integrated main-based implementation.
- Do not replace only the historical SHiP bar in an old figure with a local value, mix single-core and Weighted Speedup denominators, or describe missing local SPEC results as ties/zero gains.

**Recommended next action: reproduce one unchanged baseline using shared, identical runtime and guest executables with matched inputs, seed, paths/argv/environment, resolved config and ROI/warm state on both machines.** The 150M/160M window discrepancy is now resolved by the explicit 160M configuration decision; historical two-core replay still requires the other controls above. Only after that gate should a patch-only A/B change just the two SHiP training lines; existing results should remain separate and preserved.

## 7. Sources, arithmetic and availability

Historical sources are committed and accessible at the pinned revision:

- [Original microbenchmark cohort](https://github.com/Justin-YimYim/ENGG5101/tree/c4a78e9db9c44ffbf77c551f5bd73164f82a09e0/results/roi-20261206T045518Z-29936): `{stream,mixed,phase}-{policy}/stats.txt`, corresponding `run.log`/`config.ini`, and `summary.csv`.
- [Cyclic cohort](https://github.com/Justin-YimYim/ENGG5101/tree/c4a78e9db9c44ffbf77c551f5bd73164f82a09e0/results/regression-and-cap-20261207T185437Z): `cyclic-192k-{policy}/stats.txt` and logs. Capacity-sweep rows are not pooled into the tables above.
- [Single-core SPEC cohort](https://github.com/Justin-YimYim/ENGG5101/tree/c4a78e9db9c44ffbf77c551f5bd73164f82a09e0/results/spec2017-20261206T052752Z): per-case raw stats, `summary.csv` and `metadata.json`.
- [Two-core SPEC cohort](https://github.com/Justin-YimYim/ENGG5101/tree/c4a78e9db9c44ffbf77c551f5bd73164f82a09e0/results/multicore-2c-20261208T112553Z): per-case raw stats/logs, `summary.csv`, `metadata.json`, and `MULTICORE_ANALYSIS.md` for historical metric/constants.
- [HF ablation](https://github.com/Justin-YimYim/ENGG5101/tree/c4a78e9db9c44ffbf77c551f5bd73164f82a09e0/results/v2-hitfeedback-20261208T093521Z/ablation-cyclic-hf-only): raw statistics and invocation.

Local source files are retained **locally, not uploaded by this documentation commit**:

- `results/extension-v1/micro.csv` (160 rows), `medium.csv` (80 rows), and their `*-pairs.csv` / `*-summary.csv` files.
- Each CSV row's `directory` resolves to its raw stats, run log, resolved configuration, execution/build records and preserved source snapshot under `.work/experiments/`. Most runs use `evaluation-micro-v1-*` / `evaluation-medium-v1-*`; two accepted MEDIUM calibration runs are reused, not counted twice.
- `benchmark-build.json` in the local run directory records the GCC toolchain; `source-overlay`, `source.patch`, `runner.py` and other receipts identify the historical local implementation. The current rebuilt simulator must not be mistaken for the executable used for those saved results.

For this note, all **240 local rows** were checked against raw first-ROI ticks/instructions/misses, all **120 local pairs** were checked for instruction-count equality, and their **24 GM effects** were recomputed and matched against saved summaries. All **24 historical micro cells**, **30 historical single-core SPEC cells**, **21 historical two-core cells**, and the selected HF cell were read from raw statistics. This verifies reported arithmetic and saved-counter consistency, **not** original executable equivalence or new experiment completion. The current note is a numerical summary, not a standalone binary/raw-data reproduction package.

Calculation recipe: for each matched local seed, divide baseline ticks by SG ticks, then compute `exp(mean(log(ratio)))`; for cross-policy local normalization, use that seed's SRRIP ticks instead. Historical ratios use the recorded SRRIP run. For each two-core case, reconstruct both IPCs from integer instruction/cycle counters, calculate WS using the historical solo constants above, then normalize against shared SRRIP for the same mix. Never divide ticks from one cohort by policy ticks from the other.
