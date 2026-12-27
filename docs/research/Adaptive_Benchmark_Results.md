# Adaptive scheduling benchmark

## Purpose

The first neural controller was trained to choose between bounded insertion and directional routing. The initial training results were obtained from closed synthetic snapshots with no future arrivals. This experiment tests whether those results translate into better performance when requests arrive continuously in the full simulator. The original insertion and LOOK implementations were retained as baselines. The fixed hybrid policies and the heuristic adaptive controller share the same assignment rule and passenger-state representation as the neural controller, making those comparisons more directly relevant to the policy selection mechanism.

## Experimental setup

- Platform: PC, default Ariel Tower configuration (23 floors, -2 to 20; two heterogeneous elevators).
- Nominal arrival rates: 0.08, 0.12 and 0.18 requests per simulated second.
- Request generation period: 1,800 simulated seconds per session; simulations continued until every request was completed.
- Seeds: 42, 43, 44, 45 and 46 at every rate.
- Six algorithms, 15 paired comparison sessions, 90 individual simulations.
- Source archives: `session_54.zip`, `session_55.zip`, `session_56.zip` (seed 42) and `sessions_1-12.zip` (seeds 43–46). The session numbers in the new archive restart at 1.

The metadata records the same building, platform, reported source hashes and Git revision in every session. Each run reports a dirty working tree; the recorded hashes identify reported source files, not the compiled executable. The request CSVs are identical across algorithms within each comparison. All six algorithms completed every request in every session. The event logs were checked for one assignment, pickup and drop-off per request, matching elevator identifiers, correct pickup/drop-off floors and nondecreasing event timestamps. Across the 15 comparisons there were 3,417 generated request records, yielding 20,502 completed journeys across the six algorithms.

The tables below average each session-level metric over the five seeds with equal weight. They are not pooled passenger-level averages or percentiles. Standard deviations are sample standard deviations across the five sessions. Policy selection percentages are computed from the summed decision counts, not the mean of the per-session percentages.

## Average journey time

Values in seconds, mean ± sample standard deviation.

| Algorithm | 0.08 | 0.12 | 0.18 |
|---|---:|---:|---:|
| `alg_insertion` | 88.21 ± 16.12 | 232.35 ± 55.47 | 498.72 ± 75.85 |
| `alg_look` | 83.65 ± 14.66 | 124.12 ± 20.71 | 195.03 ± 28.03 |
| `alg_hybrid_insertion` | 65.22 ± 8.38 | 158.99 ± 63.28 | 512.84 ± 102.55 |
| `alg_hybrid_look` | 68.43 ± 7.27 | 118.10 ± 16.21 | 192.86 ± 20.06 |
| `alg_adaptive` | 64.89 ± 7.06 | 117.88 ± 15.02 | 188.60 ± 19.17 |
| `alg_nn_adaptive` | 65.22 ± 8.38 | 125.70 ± 18.29 | 202.59 ± 15.66 |

The heuristic adaptive controller has the lowest mean journey time at all three rates. The difference from the fixed hybrid insertion policy is small under light traffic (64.89 vs. 65.22 seconds), and the difference from fixed hybrid LOOK is small at 0.12 (117.88 vs. 118.10 seconds). The heuristic controller wins four of five sessions at 0.18. The neural controller ties fixed hybrid insertion in all five light-traffic sessions and is slower than the heuristic controller in every session at 0.12 and 0.18. Relative to the heuristic controller, its mean journey time is 6.64% greater at 0.12 and 7.42% greater at 0.18.

## Average waiting time

| Algorithm | 0.08 | 0.12 | 0.18 |
|---|---:|---:|---:|
| `alg_insertion` | 66.72 | 193.93 | 434.18 |
| `alg_look` | 56.71 | 85.71 | 140.62 |
| `alg_hybrid_insertion` | 41.07 | 126.49 | 477.57 |
| `alg_hybrid_look` | 43.57 | 82.07 | 138.15 |
| `alg_adaptive` | 40.18 | 80.65 | 134.40 |
| `alg_nn_adaptive` | 41.07 | 90.79 | 149.06 |

## Long waits

The values are averages of session maximum waits and of session 95th-percentile waits. A lower average journey time does not necessarily imply better service for the longest-waiting passengers.

| Algorithm | Mean maximum (0.08) | Mean maximum (0.12) | Mean maximum (0.18) | Mean p95 (0.08) | Mean p95 (0.12) | Mean p95 (0.18) |
|---|---:|---:|---:|---:|---:|---:|
| `alg_insertion` | 192.60 | 517.61 | 1130.62 | 146.21 | 382.55 | 875.73 |
| `alg_look` | 178.10 | 275.66 | 538.61 | 149.81 | 219.92 | 336.92 |
| `alg_hybrid_insertion` | 233.34 | 447.99 | 1214.22 | 116.14 | 287.80 | 1056.15 |
| `alg_hybrid_look` | 170.00 | 242.73 | 363.43 | 114.17 | 191.94 | 304.26 |
| `alg_adaptive` | 187.76 | 435.34 | 425.08 | 125.89 | 206.56 | 308.56 |
| `alg_nn_adaptive` | 233.34 | 523.17 | 609.45 | 116.14 | 230.40 | 334.09 |

Fixed hybrid LOOK has the lowest average session maximum wait at all three tested rates, and the lowest average session p95 waiting time at all three rates. At 0.18, the heuristic controller obtains a lower mean waiting time (134.40 s) than fixed hybrid LOOK (138.15 s), but a higher average session maximum (425.08 s vs. 363.43 s). The neural controller has an even higher average session maximum of 609.45 s. The longest observed wait for each of these three controllers at 0.18 was:
- `alg_hybrid_look`: 390.61 s.
- `alg_adaptive`: 553.02 s.
- `alg_nn_adaptive`: 881.93 s.

## Policy selection

| Rate | Algorithm | Insertion decisions | LOOK decisions | LOOK share |
|---:|---|---:|---:|---:|
| 0.08 | `alg_adaptive` | 1,221 | 54 | 4.24% |
| 0.08 | `alg_nn_adaptive` | 1,268 | 0 | 0.00% |
| 0.12 | `alg_adaptive` | 976 | 651 | 40.01% |
| 0.12 | `alg_nn_adaptive` | 1,381 | 234 | 14.49% |
| 0.18 | `alg_adaptive` | 344 | 1,594 | 82.25% |
| 0.18 | `alg_nn_adaptive` | 825 | 1,098 | 57.10% |

The neural controller is responsive to traffic conditions, but its preferences differ from those of the heuristic. It selects LOOK much less frequently at the two higher rates. At 0.08 it never selects LOOK in any of the five seeds, and the five corresponding output CSV files are byte-for-byte identical to those of the fixed hybrid insertion controller. Thus the light-traffic result does not demonstrate an advantage due to learning.

## Per-session mean journey time

The following table retains the individual paired results. All times are in seconds.

| Rate | Seed | Session | Passengers | Insertion | LOOK | Hybrid insertion | Hybrid LOOK | Adaptive | Neural adaptive |
|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 0.08 | 42 | session_54 | 127 | 68.60 | 70.88 | 54.81 | 61.83 | 57.01 | 54.81 |
| 0.08 | 43 | session_1 | 162 | 103.91 | 79.05 | 78.02 | 72.21 | 75.49 | 78.02 |
| 0.08 | 44 | session_4 | 157 | 92.26 | 101.23 | 63.75 | 67.84 | 62.77 | 63.75 |
| 0.08 | 45 | session_7 | 135 | 74.15 | 70.02 | 63.06 | 61.57 | 61.40 | 63.06 |
| 0.08 | 46 | session_10 | 145 | 102.14 | 97.07 | 66.46 | 78.73 | 67.79 | 66.46 |
| 0.12 | 42 | session_55 | 193 | 161.41 | 101.90 | 108.14 | 99.85 | 104.03 | 115.16 |
| 0.12 | 43 | session_2 | 235 | 292.45 | 149.19 | 254.58 | 134.53 | 135.24 | 152.95 |
| 0.12 | 44 | session_5 | 237 | 283.83 | 142.92 | 193.04 | 135.62 | 132.96 | 134.73 |
| 0.12 | 45 | session_8 | 198 | 202.38 | 111.52 | 115.74 | 107.28 | 106.45 | 106.86 |
| 0.12 | 46 | session_11 | 201 | 221.68 | 115.06 | 123.44 | 113.22 | 110.72 | 118.82 |
| 0.18 | 42 | session_56 | 309 | 438.99 | 175.42 | 382.36 | 182.60 | 176.84 | 204.08 |
| 0.18 | 43 | session_3 | 351 | 573.15 | 239.86 | 592.79 | 220.78 | 213.39 | 220.21 |
| 0.18 | 44 | session_6 | 354 | 583.31 | 204.84 | 627.05 | 206.49 | 203.55 | 215.22 |
| 0.18 | 45 | session_9 | 295 | 418.89 | 173.13 | 438.72 | 172.20 | 167.45 | 185.07 |
| 0.18 | 46 | session_12 | 318 | 479.26 | 181.88 | 523.27 | 182.24 | 181.79 | 188.37 |

## Paired comparison of the adaptive controllers

| Rate | Neural wins | Ties | Heuristic wins | Mean neural minus heuristic (s) |
|---:|---:|---:|---:|---:|
| 0.08 | 2 | 0 | 3 | +0.33 |
| 0.12 | 0 | 0 | 5 | +7.83 |
| 0.18 | 0 | 0 | 5 | +13.99 |

## Interpretation and next experiment

The new heuristic is a useful reference: in these data it has the lowest mean waiting and journey times at each rate, though fixed hybrid LOOK provides better tail-wait statistics. The learned policy is not the best controller overall. Its high insertion selection rate is consistent with the possibility that the training teacher favors decisions that clear existing queues, rather than routing decisions that account for continued arrivals. The synthetic-state distribution, limited input features and differences between approximate teacher timings and simulator timings may also contribute. The present data do not isolate these effects.

A natural follow-up is to retain the existing model and train another selector on states generated by simulation. Candidate policies should be evaluated under matched future request streams, using a finite lookahead or an explicit drain period with a cost that includes unfinished passengers. A recent arrival-rate estimate and normalized workload may help the model distinguish transient queues from sustained load. These changes should be tested separately where practical. Longer waiting times should be reported alongside averages, and their impact on the training objective should be considered.

The current set of 15 sessions describes one building and five seeds, and has already informed model development. Use it for regression testing and comparison, not as untouched test data for a new model. Evaluate future models on additional seeds and building configurations not used to train or tune them. The comparison does not establish a universal switching threshold, statistical significance, or real-board resource performance. Subsequent studies are linked in the [research guide](../../research/README.md#research-reports).
