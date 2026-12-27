# Preliminary experiments

The purpose of the initial experiments was to compare passenger journey times across allocation and route scheduling strategies. Journey time is measured from the recorded request timestamp (ASSIGN) to drop-off; waiting time is measured from that timestamp to pickup. The same request sequence is intended to be supplied to every algorithm within a comparison session.

The following values are transcribed from the previously reported session summaries, not newly extracted from the original archives in this revision. The configured rates and 1,800-second generation duration were not independently confirmed from the original run commands. These numbers are historical transcriptions, not a verified reanalysis of the early raw sessions. The building configuration and code revision used for those runs were not saved in the session metadata.

| Algorithm | Session 13 (83 requests) | Session 14 (164 requests) | Session 12 (309 requests) |
|---|---:|---:|---:|
| Original | 40.66 | 377.77 | 1427.46 |
| Nearest | 71.99 | 509.24 | 1543.26 |
| SCAN | 73.18 | 120.40 | 192.61 |
| LOOK | 47.68 | 87.47 | 175.42 |
| ETA | 42.82 | 404.14 | 1444.79 |
| Insertion | 37.83 | 124.10 | 438.99 |
| Standby greedy | 42.89 | 423.39 | 1490.44 |
| Standby linear | 41.41 | 419.54 | 1469.00 |
| Standby exponential | 40.63 | 419.54 | 1469.00 |
| Standby quadratic | 39.74 | 419.54 | 1469.00 |

Values are mean journey times in simulated seconds. The reported arrival rates are 0.05, 0.10 and 0.18 requests per second respectively. Insertion had the lowest mean journey time in session 13, whereas LOOK had the lowest in sessions 14 and 12. The standby variants did not improve on ETA in the two higher-demand sessions. The decay variants had identical reported outcomes in those sessions, but differed in session 13.

One possible explanation is that directional routing allows more passengers to share a trip when demand is high, whereas idle repositioning has more opportunities to help when demand is low. This is a hypothesis, not a causal result established by these aggregate metrics. The experiments do not establish a reliable switching threshold or general superiority. Repeat runs with different seeds and diagnostic records are needed.

## Follow-up experiments

Compare the original quadratic standby mode with the new door-free ETA standby mode, and compare LOOK with the new LOOK standby mode. The latter changes both idle repositioning and its interaction with directional service. Use the same configuration, duration, rate and seed within each comparison. Repeat at each rate with several seeds, retaining all runs rather than selecting only favorable outcomes. Record the executable and firmware revision used; source hashes alone cannot prove which binary was executed.

These preliminary experiments motivated the later adaptive scheduling work. See [Learning experiments](Learning_Experiments.md) and [Adaptive scheduling](../algorithms/adaptive.md) for the subsequent implementation and separate evaluation.
