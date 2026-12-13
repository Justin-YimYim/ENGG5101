# Two-core micro study

57 validated cells; raw per-seed values in summary.csv.

Sampled steady-workload windows: both-ready gating, then >=1M warm and >=5M measured instructions per core. Faster cores stay active; entry is not simultaneous. IPC = inclusive committed instructions / cycles. Stop counters (totalInsts/numInstsNotNOP) exclude NOP/prefetch, so quotas also guarantee the inclusive minimum. WS uses matching measured solo SRRIP IPC. Shared SRRIP normalization uses the same mix, seed 0.

## Paired WS ratios by mix

BIP uses matched seeds 0–4; all other primary comparisons use seed 0. GM/min/max describe seed variation, not independent workloads or significance. HF is a separate comparator. No averages across incompatible cohorts.

| Mix | Pair | Seeds | GM ratio | Min | Max |
|---|---|---|---:|---:|---:|
| stream+mixed | lru-stream / baseline | 0 | 1.0708098 | 1.0708098 | 1.0708098 |
| stream+mixed | srrip-stream / baseline | 0 | 1.040381 | 1.040381 | 1.040381 |
| stream+mixed | bip-stream / baseline | 0,1,2,3,4 | 1.028888 | 1.0260451 | 1.0319016 |
| stream+mixed | ship-pc-stream / baseline | 0 | 1.0549684 | 1.0549684 | 1.0549684 |
| stream+cyclic | lru-stream / baseline | 0 | 1.6976907 | 1.6976907 | 1.6976907 |
| stream+cyclic | srrip-stream / baseline | 0 | 1.0018288 | 1.0018288 | 1.0018288 |
| stream+cyclic | bip-stream / baseline | 0,1,2,3,4 | 1.0032194 | 1.0031043 | 1.0033316 |
| stream+cyclic | ship-pc-stream / baseline | 0 | 1.0015908 | 1.0015908 | 1.0015908 |
| mixed+mixed | lru-stream / baseline | 0 | 1.0056526 | 1.0056526 | 1.0056526 |
| mixed+mixed | srrip-stream / baseline | 0 | 1.0450454 | 1.0450454 | 1.0450454 |
| mixed+mixed | bip-stream / baseline | 0,1,2,3,4 | 1.0316851 | 1.0259716 | 1.0439845 |
| mixed+mixed | ship-pc-stream / baseline | 0 | 1.0480786 | 1.0480786 | 1.0480786 |

## HF comparator (seed 0)

| Mix | HF / fill-only SRRIP-stream WS |
|---|---:|
| stream+mixed | 1.00306027198 |
| stream+cyclic | 0.999904510406 |
| mixed+mixed | 0.992222243267 |

## SRRIP determinism diagnostics

| Mix | seed 1 / seed 0 WS | Raw counters equal |
|---|---:|---|
| stream+mixed | 1 | True |
| stream+cyclic | 1 | True |
| mixed+mixed | 1 | True |
