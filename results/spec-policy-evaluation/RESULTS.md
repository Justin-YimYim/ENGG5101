# Stream guidance on SPEC CPU2017 test windows

**Revision 2: Fig. 2(b), Fig. 4 and Table V.** These are gem5 instruction windows with test inputs, seed 1. They are not official SPEC scores. This build uses corrected SHiP training. Keep the original measurements in [Table II / Fig. 3](../FINAL_REPORT_SUMMARY.md) separate: even plain SRRIP on `lbm` has 433,058 LLC demand misses in the original window and 60,276 here. A cross-build difference cannot isolate the effect of the SHiP correction.

[Window counters](windows.csv) · [Unrounded paired and SRRIP comparisons](comparison.csv) · [Validation and calculation](VALIDATION.md)

The 78 cases comprise 45 single-core windows, 27 shared runs and six solo references. **77 passed the raw cycle check.** For LRU on `lbm+omnetpp` the reported WS uses elapsed ROI cycles after trace reconciliation. The original check remains failed. A diagnostic replay contributes no observation.

Fill-only stream guidance (SG) increased weighted speedup (WS) over the corresponding base policy in 12 of 12 two-core comparisons. The gains were largest on lbm+omnetpp. SHiP-PC benefited most from SG (+11.91% geometric mean), but it started below SRRIP. Guided LRU had the highest geometric mean against a common SRRIP baseline (+9.33%). It did not win every mix. For example, on lbm+omnetpp, guided SRRIP with hit feedback (HF) reached 1.92147 WS vs 1.89912 for guided LRU.

![Fig. 4: paired two-core WS changes](../revision-2/figures/fig4.png)

## How to read the comparisons

Single-core speed factor = reference ticks / candidate ticks. For two cores, WS = sum of each core’s inclusive committed instructions per elapsed cycle divided by that workload’s solo SRRIP IPC for this mix. Speed factor = candidate WS / reference WS. Entries are 100 × (factor − 1); GM uses unrounded factors with equal weight per window. Wins/losses/ties compare unrounded factors to 1. HF is incremental to fill-only SG in the paired tables. Units are simulated performance, not host running time.

One seed (1), 2 GHz O3, private 32 KiB L1I/D, 256 KiB 8-way LLC; singles 16 MSHRs and 2 GiB memory, dual and matched solo 32 MSHRs and 4 GiB. Nominal fast-forward for the dual mixes in column order: 150M, 500M, 160M. Core 0 triggers the switch, so the solos match nominal windows, not exact traces. After 5M warmup per core, both must reach at least 20M measured instructions; the faster core continues. Stop counts exclude NOPs/prefetches, IPC uses inclusive commits.

### Two-core WS — incremental change

| Candidate / reference | lbm+omnetpp | lbm+mcf | lbm+xz | GM | W/L/T |
|---|---:|---:|---:|---:|---:|
| lru-stream / lru | +21.4791% | +2.7832% | +3.2525% | +8.8365% | 3/0/0 |
| srrip-stream / srrip | +20.8871% | +1.9694% | +4.1168% | +8.6735% | 3/0/0 |
| bip-stream / bip | +5.6931% | +0.3128% | +0.1094% | +2.0061% | 3/0/0 |
| ship-pc-stream / ship-pc | +29.6293% | +2.8112% | +5.1734% | +11.9137% | 3/0/0 |
| srrip-stream-hf / srrip-stream | +0.1918% | +0.0007% | -0.1524% | +0.0133% | 2/1/0 |

### Two-core WS — common SRRIP baseline

| Candidate / reference | lbm+omnetpp | lbm+mcf | lbm+xz | GM | W/L/T |
|---|---:|---:|---:|---:|---:|
| srrip / srrip | +0.0000% | +0.0000% | +0.0000% | +0.0000% | 0/0/3 |
| lru / srrip | -1.4560% | +2.0627% | +0.7768% | +0.4506% | 2/1/0 |
| bip / srrip | +11.0863% | -4.0663% | +2.8348% | +3.0996% | 2/1/0 |
| ship-pc / srrip | -7.6461% | -2.2448% | -1.2643% | -3.7598% | 0/3/0 |
| lru-stream / srrip | +19.7104% | +4.9032% | +4.0546% | +9.3270% | 3/0/0 |
| srrip-stream / srrip | +20.8871% | +1.9694% | +4.1168% | +8.6735% | 3/0/0 |
| srrip-stream-hf / srrip | +21.1189% | +1.9700% | +3.9582% | +8.6879% | 3/0/0 |
| bip-stream / srrip | +17.4105% | -3.7662% | +2.9472% | +5.1679% | 2/1/0 |
| ship-pc-stream / srrip | +19.7177% | +0.5033% | +3.8437% | +7.7059% | 3/0/0 |

### Single-core speed — incremental change

| Candidate / reference | 505.mcf_r | 520.omnetpp_r | 531.deepsjeng_r | 519.lbm_r | 557.xz_r | GM | W/L/T |
|---|---:|---:|---:|---:|---:|---:|---:|
| lru-stream / lru | +0.4086% | +0.0925% | +1.6915% | -0.0583% | +0.0254% | +0.4299% | 4/1/0 |
| srrip-stream / srrip | +0.4787% | +0.0142% | -0.3728% | -0.0149% | +0.0654% | +0.0338% | 3/2/0 |
| bip-stream / bip | +0.1772% | -0.1486% | +0.2002% | -0.0805% | +0.0397% | +0.0375% | 3/2/0 |
| ship-pc-stream / ship-pc | +0.5938% | +0.1366% | -0.6002% | -0.1022% | +0.0054% | +0.0059% | 3/2/0 |
| srrip-stream-hf / srrip-stream | -0.3758% | -0.0216% | -0.0013% | -0.0517% | -0.0259% | -0.0953% | 0/5/0 |

### Single-core speed — common SRRIP baseline

| Candidate / reference | 505.mcf_r | 520.omnetpp_r | 531.deepsjeng_r | 519.lbm_r | 557.xz_r | GM | W/L/T |
|---|---:|---:|---:|---:|---:|---:|---:|
| srrip / srrip | +0.0000% | +0.0000% | +0.0000% | +0.0000% | +0.0000% | +0.0000% | 0/0/5 |
| lru / srrip | +1.0677% | -0.2834% | -2.0295% | +0.1215% | +0.0507% | -0.2197% | 3/2/0 |
| bip / srrip | -3.2800% | -0.2749% | -0.4810% | +0.3081% | -0.0690% | -0.7678% | 1/4/0 |
| ship-pc / srrip | -0.0514% | -0.0319% | +0.8155% | -0.0666% | +0.0341% | +0.1394% | 2/3/0 |
| lru-stream / srrip | +1.4807% | -0.1911% | -0.3723% | +0.0631% | +0.0761% | +0.2092% | 3/2/0 |
| srrip-stream / srrip | +0.4787% | +0.0142% | -0.3728% | -0.0149% | +0.0654% | +0.0338% | 3/2/0 |
| srrip-stream-hf / srrip | +0.1012% | -0.0074% | -0.3741% | -0.0665% | +0.0395% | -0.0616% | 2/3/0 |
| bip-stream / srrip | -3.1086% | -0.4231% | -0.2817% | +0.2273% | -0.0294% | -0.7306% | 1/4/0 |
| ship-pc-stream / srrip | +0.5421% | +0.1047% | +0.2104% | -0.1687% | +0.0395% | +0.1453% | 4/1/0 |

## Interpretation and limits

On the five single-core windows, all four SG variants had at least one loss. The largest own-base GM improvement was +0.43% for guided LRU. Additional HF changed guided SRRIP by +0.0133% across mixes and −0.0953% across singles. These samples do not show a consistent additional gain from HF. Nor does improving one's own baseline imply beating all other policies: guided SRRIP was 0.0914% below plain LRU on lbm+mcf. BIP's randomization was sampled at one seed. These are not significance tests, official SPEC scores, estimates of hardware cost, or a controlled cross-build patch comparison.
