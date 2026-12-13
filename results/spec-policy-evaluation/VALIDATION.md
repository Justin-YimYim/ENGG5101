# How to check the sampled windows

[Results](RESULTS.md) · [Window counters](windows.csv) · [Comparison factors](comparison.csv)

The four base policies and their fill-only variants plus SRRIP+stream with hit feedback give nine configurations. Each has five standalone windows and three shared windows. Six additional SRRIP solos supply the two IPC denominators per mix. Each row in `windows.csv` is identified by `window` and `policy`. The `c0_solo` and `c1_solo` keys point to the matching solo rows. An empty field is inapplicable.

1. For the standalone panel, run `run_gem5.py` with the licensed static binary, test inputs and guest arguments for each benchmark. Use 2 GiB memory and 16 LLC MSHRs. Fast-forward in millions of instructions: mcf 500, lbm 100, omnetpp 150, deepsjeng 150, xz 150. Single-core ratio = reference ticks / candidate ticks.
2. For the two-core panel, use `run_gem5_multicore.py` with lbm on Core 0. Use 4 GiB memory and 32 LLC MSHRs, also for the matching single-core SRRIP references. For omnetpp, mcf and xz as the second program, fast-forward **both solo references for that mix** by 150M, 500M and 160M respectively. Core 0 triggers the shared switch; the dynamic instruction streams can differ. Use these solos rather than the historical constants in `run_multicore_suite.py`.
3. Both panels use a 2 GHz O3 core per program, 32 KiB private L1I and L1D, 256 KiB eight-way LLC, seed 1, 5M warmup and a 20M instruction stop target per core. The faster core keeps running. `stop` excludes NOPs and prefetches; use **committed** instructions for IPC. Elapsed cycles = `roi_ticks / ticks_per_cycle`. For each core divide IPC by the corresponding solo IPC, then sum to get WS. Shared ratio = candidate WS / reference WS.
4. For each `comparison.csv` group, take the geometric mean of unrounded ratios over five or three workloads. `own` pairs each guided policy with its base; the HF row compares to fill-only SRRIP+stream. The common-reference rows compare to plain SRRIP. Percentage change is 100 × (ratio − 1). The CSV includes both views of the same windows.

## LRU on lbm+omnetpp

The strict check requires each raw cycle count to equal elapsed cycles. One of the 78 cases failed. A diagnostic replay matched the configuration, phase markers and 3,270 non-host statistics. Core 1 went idle at tick 151332939000, the ROI reset at 151332998500, and the core woke at 151333012500. The wake credited 146 idle cycles, of which 27 fell inside the ROI. The difference, 119 cycles, preceded the reset.

- The same denominator for all cores is (end tick − reset tick) / clock period, independently checked against simTicks. Here 18,578,464,000 / 500 = 37,156,928 cycles. Raw values were 37,156,928 and 37,157,047; subtracting the witnessed pre-reset contribution on core 1 reconciles the latter exactly. All 105 core counts reconcile with no tolerance. No raw file, simulator or production validator was changed.
- Committed counts 20,000,000 and 23,314,610 yield IPC 0.538258 and 0.627463. With local solo IPCs 0.571475 and 1.009664, LRU WS = 1.563332 (raw-counter sensitivity: 1.563330). Guided LRU WS = 1.899122. The paired gain is +21.4791%; the adjustment changes it by less than 0.00016 percentage points. It is an accounting correction, not a performance change.


The table uses the same elapsed-cycle formula for every run. The failed initial single-core lbm HF launch is excluded; only the completed retry contributes. These CSVs retain aggregate simulation counters for checking the arithmetic. They do not include trace logs, local paths, guest binaries, datasets or licensed inputs.
