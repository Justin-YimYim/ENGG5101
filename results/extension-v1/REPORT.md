# Single-core stream insertion: four microbenchmarks and two PolyBench kernels

**Revision 2, Table IV and Figs. 2(a), 5(a).** Each cell is baseline ROI ticks divided by guided ROI ticks for that column's policy, paired at the same seed, then geometrically averaged over seeds 0–4. Values below one indicate slowdown.

| Workload | LRU | SRRIP | BIP | SHiP-PC |
|---|---:|---:|---:|---:|
| stream | 1.0669 | 1.0611 | 1.0249 | 1.0086 |
| mixed | 1.1504 | 1.1554 | 1.0020 | 1.1036 |
| phase | 1.0604 | 1.0595 | 0.9882 | 0.9635 |
| cyclic | 0.3937 | 0.4051 | 0.8036 | 0.7443 |
| gemm | 1.1756 | 1.1654 | 1.0068 | 1.1545 |
| jacobi-2d | 1.0021 | 0.9949 | 1.0002 | 0.9943 |

A 2 GHz X86 O3 core uses private 32 KiB L1I/L1D, a 256 KiB eight-way LLC with 16 MSHRs and 512 MiB of memory. Initialization warms the caches and predictors. Statistics are reset at kernel entry without flushing that state. Use the first complete ROI stats block, excluding program exit. This is the earlier single-core build with corrected SHiP training. The [comparison notes](../RESULTS_COMPARISON.md) explain how it differs from the original runs.

The 240 rows cover six workloads, eight policies and five seeds. All 120 base/guided pairs match in committed instructions. Two completed calibration runs were reused; a timed-out GEMM attempt was excluded. Only BIP varies across seeds. The repeated deterministic cells do not increase workload diversity.

- [ROI counters](counters.csv): divide baseline ticks by guided ticks for the same workload and seed. Use `llc_demand_misses / llc_demand_accesses` for the demand miss rate.
- Four microbenchmarks: [per-seed pairs](micro-pairs.csv) and [summary](micro-summary.csv).
- PolyBench/C MEDIUM: [per-seed pairs](medium-pairs.csv) and [summary](medium-summary.csv). These are measured kernel windows; the gem5 setup script does not build the external PolyBench kernels.

`miss_delta` is guided minus baseline. A classified stream fill can leave an already low-priority insertion unchanged. The pair files keep classifications and actual insertion changes separate.

The detector helps on GEMM and hurts all four policies on the reusable cyclic scan. On Jacobi-2D at seed 0, SRRIP+stream reduces demand misses by 11.33% while simulated time increases by 0.51%.
