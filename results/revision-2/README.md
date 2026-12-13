# Revision 2 · figures and appendix tables

The report compares two builds. **Original** rows use the archived six-policy study and its extensions. **Separate build** rows use paired comparisons with corrected SHiP training. A paired ratio of 1.10 means a 10% improvement over that policy without stream guidance. It does not rank the policy against other baselines. SPEC results are sampled test-input windows.

[Project and build instructions](../../README.md) · [Original results](../FINAL_REPORT_SUMMARY.md) · [Build comparison](../RESULTS_COMPARISON.md)

## Report index

| Report item | Evidence and denominator |
|---|---|
| Fig. 1 · Table I | [Architecture](../figures/fig0_architecture.pdf), [detector](../../stream-policies/stream_detector.hh), [single-core](../../run_gem5.py) and [two-core](../../run_gem5_multicore.py) defaults and overrides. |
| Table II | Original [kernel ROI](../roi-20261206T045518Z-29936/summary.csv) and [five sampled windows](../spec2017-20261206T052752Z/summary.csv). Use within-workload SRRIP ticks as numerator, except for the parenthesized LRU comparison. |
| Table III | Original [hit-feedback ablation](../v2-hitfeedback-20261208T093521Z/V2_ABLATION_ANALYSIS.md). Use the `ablation-*-hf-only` runs, not the combined CleanEvict experiment. |
| Tables IV–VI | [Single-core and PolyBench](../extension-v1/REPORT.md), [sampled SPEC](../spec-policy-evaluation/RESULTS.md) and [shared microbenchmarks](../multicore-micro-20261211T171453Z/REPORT.md). See the full appendix tables below. |

## Figures

The PDF and TikZ files below are the report assets. PNGs are previews of those PDFs. To edit a plot, compile the corresponding `.tex` in `figures/` with pdfLaTeX and the standalone/TikZ packages. The older `results/figures/` filenames follow the original analysis, not the paper's figure numbers.

### Fig. 2. Single-core change by policy

![Single-core change by policy](figures/fig2.png)

[PDF](figures/fig2.pdf) · [TikZ](figures/fig2.tex) · Separate build: [microbenchmarks](../extension-v1/micro-summary.csv), seeds 0–4, and [five SPEC windows](../spec-policy-evaluation/comparison.csv), seed 1. Each bar shows 100 × (paired speedup − 1). The panels use different vertical scales. See Tables IV and V.

### Fig. 3. Original two-core SPEC windows

![Original two-core SPEC windows](figures/fig3.png)

[PDF](figures/fig3.pdf) · [TikZ](figures/fig3.tex) · [Original 21 configurations](../multicore-2c-20261208T112553Z/summary.csv). Left: WS change vs. shared SRRIP. Right: Core 1 demand misses divided by its demand hits plus misses, including instruction and data requests. Use the [original solo IPC constants](../multicore-2c-20261208T112553Z/MULTICORE_ANALYSIS.md). On `lbm+mcf`, plain LRU slightly exceeds guided SRRIP.

### Fig. 4. Stream guidance across policies

![Stream guidance across policies](figures/fig4.png)

[PDF](figures/fig4.pdf) · [TikZ](figures/fig4.tex) · [Separate build, seed 1](../spec-policy-evaluation/RESULTS.md). The 12 paired WS gains compare each policy to itself without guidance, using six measured solo references. [One failed raw cycle check](../spec-policy-evaluation/VALIDATION.md) was reconciled using a trace. The last column takes a geometric mean of ratios before converting to percentages.

### Fig. 5. Cyclic scan and LLC capacity

![Cyclic scan and LLC capacity](figures/fig5.png)

[PDF](figures/fig5.pdf) · [TikZ](figures/fig5.tex) · Left: four [paired cyclic slowdowns](../extension-v1/micro-summary.csv), separate build. Right: original [capacity runs](../regression-and-cap-20261207T185437Z/), `cap-{128,256,512}KiB-mixed-*`; each guided policy is compared with its own base at that size. The panels use different workloads.

### Fig. 6. Chunk size and PC table size

![Chunk size and PC table size](figures/fig6.png)

[PDF](figures/fig6.pdf) · [TikZ](figures/fig6.tex) · Original [sensitivity runs](../sensitivity-20261206T061307Z/). Left: `chunk-{64,256,512,1024}k-*`, relative to SRRIP at each size. Right: `100 × collisions / trainedFills` on `557.xz_r` at [256 entries](../spec2017-20261206T052752Z/) and 1,024 entries (`tablesize-xz-*-e1024`). No sweep for BIP or SHiP-PC is implied.

## Appendix · Additional experiments

### Table IV. Paired single-core speedup

[240 observations](../extension-v1/counters.csv) · For each seed divide base ticks by guided ticks, then take the geometric mean across seeds 0–4. The last two rows use PolyBench/C MEDIUM.

| Workload | LRU | SRRIP | BIP | SHiP-PC |
|---|---:|---:|---:|---:|
| stream | 1.0669 | 1.0611 | 1.0249 | 1.0086 |
| mixed | 1.1504 | 1.1554 | 1.0020 | 1.1036 |
| phase | 1.0604 | 1.0595 | 0.9882 | 0.9635 |
| cyclic | 0.3937 | 0.4051 | 0.8036 | 0.7443 |
| gemm | 1.1756 | 1.1654 | 1.0068 | 1.1545 |
| jacobi-2d | 1.0021 | 0.9949 | 1.0002 | 0.9943 |

### Table V. Paired single-core SPEC speedup

[Sampled windows](../spec-policy-evaluation/windows.csv) · Base ticks / guided ticks. Each benchmark has equal weight in the geometric mean. These rows are the source of Fig. 2(b), not additional runs.

| Workload | LRU | SRRIP | BIP | SHiP-PC |
|---|---:|---:|---:|---:|
| 505.mcf_r | 1.0041 | 1.0048 | 1.0018 | 1.0059 |
| 519.lbm_r | 0.9994 | 0.9999 | 0.9992 | 0.9990 |
| 520.omnetpp_r | 1.0009 | 1.0001 | 0.9985 | 1.0014 |
| 531.deepsjeng_r | 1.0169 | 0.9963 | 1.0020 | 0.9940 |
| 557.xz_r | 1.0003 | 1.0007 | 1.0004 | 1.0001 |
| Geomean | 1.0043 | 1.0003 | 1.0004 | 1.0001 |

### Table VI. Paired weighted speedup on two-core microbenchmarks

[57 cases](../multicore-micro-20261211T171453Z/summary.csv) · Guided WS / base WS. Use seed 0 except for BIP, where the table reports the geometric mean over matched seeds 0–4. Each kernel uses its measured solo SRRIP IPC.

| Mix | LRU | SRRIP | BIP | SHiP-PC |
|---|---:|---:|---:|---:|
| stream+mixed | 1.0708 | 1.0404 | 1.0289 | 1.0550 |
| stream+cyclic | 1.6977 | 1.0018 | 1.0032 | 1.0016 |
| mixed+mixed | 1.0057 | 1.0450 | 1.0317 | 1.0481 |

For `stream+cyclic`, the LRU result is driven by the cyclic core (IPC 0.2103 → 0.9839). The streaming core moves from 0.2103 to 0.2191. Table IV measures a finite scan after a background fill; Table VI samples repeated loops under interference. The difference cannot be attributed to core count alone.

The optional hit-feedback guard gives WS ratios of 1.0031, 0.9999 and 0.9922 in row order relative to fill-only SRRIP+stream. Those comparisons are separate from the four columns above.
