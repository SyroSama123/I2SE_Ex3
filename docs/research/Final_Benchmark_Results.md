# Final benchmark results

27 December 2026

## Purpose

The final comparison brings together the most useful controllers from the earlier experiments: the original FIFO-style allocator, classical LOOK and standby LOOK, the two fixed hybrid policies, a rule-based adaptive selector, two learned selectors, and the two soft age-priority variants. The aim is to choose a practical allocation method using a larger, common set of requests, rather than tuning another controller to an individual building.

The experimental design is described in [Final_Benchmark.md](Final_Benchmark.md). Earlier experiments and their limitations are documented separately; this report does not repeat them. The final suite is a comparison of ten selected algorithms, not a retest of every mode that exists in the repository.

The principal findings are that soft-age adaptive has the lowest overall mean waiting and journey times, traffic-aware learning does particularly well on several tail measures, and ordinary directional LOOK remains a strong choice when a single elevator is heavily loaded. The differences among the leading hybrid and adaptive algorithms are small compared with the difference between them and the original baseline.

## Experimental setup

The results are from the supplied `final_benchmark.zip`, containing the complete `sessions/final_benchmark/` study. All requests were generated on the PC, with the local native C++ allocator; the ESP32 was not involved in this experiment.

The default design consists of ten buildings, six workload conditions and three seeds (64, 65 and 66). Each condition generates requests for 1,800 simulated seconds, followed by draining all pending passengers, at a fixed 0.05-second integration step. The recorded stop time is approximately 1,800.05 s in every run because the floating-point simulation clock crosses the requested boundary by one step.

There are 180 comparison sessions, with ten independent simulations per comparison. All ten algorithms receive the same request sequence within each session. In total, each algorithm handles 29,170 requests, equivalent to 291,700 completed passenger journeys across the study. The metadata timestamps span approximately 8 hours and 15 minutes from the start of the first comparison to the start of the last; this does not include the time required to finish the final comparison.

### Buildings

The elevator capacities listed here are the effective passenger limits under the modeled passenger weight (75 kg, capped by the elevator's weight limit), accounting for both person and weight limits.

| Fixture | Building | Floors | Elevators | Effective capacities |
| --- | --- | ---: | ---: | --- |
| `tower` | Ariel Tower | 23 | 2 | 13, 20 |
| `compact` | Compact office | 11 | 2 | 6, 8 |
| `zoned` | Zoned office | 19 | 3 | 8, 12, 5 |
| `terraced` | Terraced mixed-use building | 8 | 2 | 4, 7 |
| `residential_single` | Single-elevator residential building | 9 | 1 | 6 |
| `hotel_twin` | Hotel with asymmetric elevator pair | 17 | 2 | 4, 14 |
| `hospital_three` | Hospital with unequal service zones | 14 | 3 | 18, 12, 8 |
| `office_four` | Office with four full-service elevators | 28 | 4 | 8, 12, 16, 20 |
| `highrise_zoned` | High-rise with local and express elevators | 43 | 5 | 10, 14, 16, 18, 22 |
| `split_level_sparse` | Split-level mixed-use building | 9 | 3 | 5, 9, 10 |

The fixtures include full-service, zoned and express elevators, basements, and nonconsecutive floor numbers. These are synthetic buildings. Several were used in earlier experiments or in the learning workflow; fresh seeds do not make the entire building set an unseen-building holdout.

### Workloads

Mixed traffic uses the historical time-dependent lobby weighting; uniform traffic samples feasible origin–destination pairs uniformly. The peak modes concentrate approximately 80% of requests on trips originating from or destined for the configured lobby, respectively. The generator allows only pairs that at least one elevator serves directly. The actual demand in each condition is shown below (30 comparisons per row).

| Pattern | Rate (req/s) | Requests | Requests per seed (observed counts) | From lobby | To lobby |
| --- | ---: | ---: | --- | ---: | ---: |
| `mixed` | 0.04 | 2,270 | 71, 72, 84 | 21.2% | 20.4% |
| `mixed` | 0.08 | 4,320 | 123, 144, 165 | 19.3% | 19.3% |
| `mixed` | 0.18 | 9,620 | 313, 317, 332 | 18.4% | 21.1% |
| `uniform` | 0.08 | 4,320 | 123, 144, 165 | 8.1% | 8.3% |
| `up_peak` | 0.08 | 4,320 | 123, 144, 165 | 79.5% | 2.0% |
| `down_peak` | 0.08 | 4,320 | 123, 144, 165 | 1.9% | 80.2% |

The 180 complete request CSVs are distinct, but there are only nine distinct arrival-time sequences (three rates by three seeds). The generator preserves interarrival random draws while changing the feasible origin–destination distribution. The same arrival sequences are therefore exercised across buildings and patterns. This is useful for paired comparisons and reduces one source of variation, but the 180 sessions should not be treated as 180 independent random samples.

The experiment varies arrival rate under mixed traffic and varies the origin–destination distribution at 0.08 requests/s. It is not a full factorial experiment across all rates and patterns. The same absolute arrival rate is applied to every building, so it represents different levels of load relative to the available elevator service.

## Validation of the recorded results

The study index contains precisely the expected 180 unique building/pattern/rate/seed combinations. Every comparison and all ten individual runs are marked complete. The archive's integrity check found no corrupt entries.

The recorded provenance is consistent across the entire study:

- Git commit: `cf8097a0fd5731a04c203d225c41f526325620d9`; all metadata records a clean tracked working tree.
- Native executable SHA-256: `c08dc119fb4ca9c0eb105d2dbaac31008f3ea036738382229f5a421a76126046`.
- The source, building fixture and benchmark-runner hashes match the supplied project snapshot. All recorded effective configurations match the corresponding fixture and seed.

The executable hash identifies the binary used by the study; the binary itself is not included in the results archive, so the relationship between the compiled executable and recorded source cannot be independently established from these files.

Validation against the actual CSVs found that:

- Every individual run has a byte-identical request CSV to its parent comparison.
- Every passenger has exactly one assignment, one pickup and one dropoff, in chronological order and on the same compatible elevator. The pickup floor and destination agree with the request.
- The occupancy reconstructed from logged pickup and dropoff events never exceeds the modeled effective capacity, and every car finishes with zero logged passengers onboard.
- The individual benchmark files agree with the comparison benchmark. Waiting, riding, journey, total waiting, total journey, maximum and p95 waiting times independently recomputed from the passenger event logs agree with the reported values within numerical tolerance (1 microsecond absolute or 1e-10 relative).
- All diagnostics files and all 1,260 expected hybrid/adaptive policy statistic files are present.

These checks establish service completion and consistency of the recorded passenger events. They are not a proof of correctness of every internal simulator state or the mechanical behavior of a real elevator system. The diagnostics were not used to infer energy use or exact travel distances. No new simulation, compilation or unit test was run for this report.

## Performance metrics

All passenger-service times are simulated seconds. Waiting time is request generation to pickup; riding time is pickup to dropoff; journey time is their sum. The p95 is the nearest-rank 95th percentile of the passenger waits in a run. A duration includes the request-generation period and subsequent drain.

Two aggregations are reported:

- **Session mean:** the arithmetic mean of each session's metric, with each of the 180 workloads given equal weight. The experimental grid is balanced for this calculation. Mean p95 and mean maximum refer to averages of session percentiles or maxima.
- **Pooled passengers:** calculate the metric over all 29,170 passengers served by one algorithm. Busier sessions contribute more passengers. Pooled p95 and pooled maximum are calculated directly from all passenger waiting times, not from the session summaries.

A lower result is better for all time metrics. Ties in comparisons are treated as equal within 1e-6 s; two values printed to two decimal places may not be tied at full precision.

## Overall results

The equal-weight session means, ordered by average journey time (AJT), are:

| Algorithm | AWT | Ride | AJT | Mean p95 wait | Mean max wait | Mean duration |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `alg_soft_age_adaptive` | 42.53 | 22.74 | 65.27 | 111.45 | 185.03 | 1,873.89 |
| `alg_adaptive` | 42.63 | 22.78 | 65.41 | 114.15 | 192.16 | 1,874.55 |
| `alg_nn_adaptive` | 43.29 | 22.73 | 66.02 | 114.57 | 198.09 | 1,878.13 |
| `alg_soft_age_look` | 44.03 | 22.30 | 66.33 | 115.36 | 177.33 | 1,876.07 |
| `alg_nn_traffic` | 43.25 | 23.12 | 66.37 | 108.74 | 173.95 | 1,877.06 |
| `alg_hybrid_look` | 44.10 | 22.42 | 66.52 | 117.24 | 182.18 | 1,876.30 |
| `alg_standby_look` | 51.13 | 23.68 | 74.81 | 150.29 | 238.93 | 1,900.41 |
| `alg_look` | 56.71 | 24.73 | 81.44 | 174.88 | 279.44 | 1,912.01 |
| `alg_hybrid_insertion` | 69.82 | 21.90 | 91.72 | 155.64 | 224.19 | 1,938.96 |
| `alg_1` | 280.98 | 16.75 | 297.72 | 554.07 | 614.05 | 2,363.58 |

Soft-age adaptive has the lowest AWT (42.53 s) and AJT (65.27 s). Relative to `alg_1`, it reduces these metrics by 84.86% and 78.08%, respectively. Against the more meaningful classical LOOK baseline, the improvements are 25.00% in AWT and 19.86% in AJT. It has the lowest mean AJT when the 60 comparisons for each seed are summarized separately (74.80, 63.82 and 57.19 s for seeds 64, 65 and 66, respectively).

The six leading algorithms are tightly grouped: their mean AJTs range from 65.27 to 66.52 s. Ordinary adaptive comes within 0.14 s of the best result, and fixed Hybrid LOOK comes within 1.25 s. That is a more important practical observation than the exact ordering of the six.

The original baseline has the shortest mean riding time (16.75 s), but this is achieved at the cost of very long waiting times. Its mean AJT is 297.72 s. A fast trip once boarded is not enough if passengers spend several minutes waiting for the elevator.

### Passenger-weighted results and long waits

The following table uses the original passenger event rows. Counts are the numbers of passengers waiting strictly longer than the specified thresholds.

| Algorithm | Pooled AWT | Pooled AJT | Pooled p95 | Worst wait | Wait >300 s | Wait >600 s | Share >600 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `alg_soft_age_adaptive` | 58.74 | 83.97 | 198.62 | 2,245.42 | 750 | 390 | 1.34% |
| `alg_adaptive` | 58.87 | 84.14 | 197.33 | 2,245.42 | 800 | 403 | 1.38% |
| `alg_nn_adaptive` | 60.13 | 85.29 | 202.71 | 2,144.01 | 830 | 417 | 1.43% |
| `alg_soft_age_look` | 60.23 | 85.10 | 184.55 | 2,245.42 | 743 | 399 | 1.37% |
| `alg_nn_traffic` | 60.33 | 86.10 | 201.57 | 1,771.01 | 865 | 465 | 1.59% |
| `alg_hybrid_look` | 60.38 | 85.41 | 187.45 | 2,245.42 | 783 | 401 | 1.37% |
| `alg_standby_look` | 70.51 | 96.75 | 246.20 | 2,175.60 | 1,158 | 552 | 1.89% |
| `alg_look` | 75.84 | 103.09 | 273.21 | 2,135.37 | 1,307 | 587 | 2.01% |
| `alg_hybrid_insertion` | 110.46 | 134.02 | 557.64 | 2,681.26 | 2,374 | 1,376 | 4.72% |
| `alg_1` | 438.53 | 455.39 | 1,979.73 | 6,789.39 | 9,178 | 6,364 | 21.82% |

Soft-age adaptive also leads the passenger-weighted AWT and AJT (58.74 and 83.97 s). Its 390 waits over 600 s are the fewest in the study, compared with 403 for ordinary adaptive, 465 for NN Traffic, 587 for LOOK and 6,364 for the original baseline.

The tail measures do not all identify the same winner:

- NN Traffic has the lowest mean session p95 (108.74 s), lowest mean session maximum (173.95 s), and lowest single worst observed wait (1,771.01 s).
- Soft-age LOOK has the lowest pooled p95 (184.55 s) and fewest waits exceeding 300 s (743).
- Soft-age adaptive has the fewest waits exceeding 600 s (390). Its single worst wait equals ordinary adaptive's (2,245.42 s), and is greater than classical LOOK's worst wait (2,135.37 s).

Thus a reduction in the worst individual wait, or in an average of session p95s, is not evidence that an algorithm reduces every type of long wait. Even the leading approaches have some passengers waiting over ten minutes in the most demanding conditions.

## Effect of traffic and arrival rate

The table below shows equal-weight mean AJT over ten buildings and three seeds for each scenario (30 comparisons per column).

| Algorithm | Mixed 0.04 | Mixed 0.08 | Mixed 0.18 | Uniform 0.08 | Up-peak 0.08 | Down-peak 0.08 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `alg_soft_age_adaptive` | 32.54 | 50.29 | 151.90 | 51.06 | 54.78 | 51.05 |
| `alg_adaptive` | 32.54 | 49.96 | 152.06 | 50.54 | 54.94 | 52.42 |
| `alg_nn_adaptive` | 32.49 | 50.30 | 155.36 | 52.05 | 53.84 | 52.06 |
| `alg_soft_age_look` | 33.08 | 51.91 | 153.04 | 53.25 | 52.31 | 54.39 |
| `alg_nn_traffic` | 32.64 | 50.43 | 158.30 | 51.16 | 55.15 | 50.56 |
| `alg_hybrid_look` | 33.06 | 51.47 | 154.02 | 52.69 | 52.45 | 55.44 |
| `alg_standby_look` | 39.25 | 58.84 | 177.57 | 60.03 | 52.70 | 60.49 |
| `alg_look` | 37.89 | 60.03 | 179.05 | 61.35 | 67.47 | 82.88 |
| `alg_hybrid_insertion` | 32.49 | 57.24 | 295.37 | 55.29 | 54.57 | 55.39 |
| `alg_1` | 45.40 | 189.68 | 1,044.41 | 189.25 | 96.37 | 221.22 |

| Scenario | Lowest AWT (s) | Lowest AJT (s) | Lowest mean p95 (s) |
| --- | --- | --- | --- |
| `mixed` / 0.04 | `alg_soft_age_adaptive` (15.51) | `alg_hybrid_insertion`, `alg_nn_adaptive` (32.49) | `alg_adaptive` (38.51) |
| `mixed` / 0.08 | `alg_adaptive` (29.08) | `alg_adaptive` (49.96) | `alg_nn_traffic` (76.96) |
| `mixed` / 0.18 | `alg_soft_age_adaptive` (118.23) | `alg_soft_age_adaptive` (151.90) | `alg_nn_traffic` (301.00) |
| `uniform` / 0.08 | `alg_adaptive` (30.21) | `alg_adaptive` (50.54) | `alg_nn_traffic` (80.27) |
| `up_peak` / 0.08 | `alg_nn_adaptive` (29.39) | `alg_soft_age_look` (52.31) | `alg_hybrid_insertion` (70.36) |
| `down_peak` / 0.08 | `alg_nn_traffic` (29.88) | `alg_nn_traffic` (50.56) | `alg_nn_traffic` (80.50) |

Under light mixed traffic, fixed insertion and NN Adaptive tie for lowest mean AJT (32.49 s). The differences among the hybrid controllers are very small. Insertion can be a good choice when the pending queue is short.

At 0.18 requests/s, always using insertion becomes a liability: the mean AJT rises to 295.37 s, compared with 154.02 s for fixed Hybrid LOOK and 151.90 s for soft-age adaptive. The adaptive controllers can select directional routing when demand is higher. This contrast explains why insertion can win many light-load sessions while having a worse overall mean. Across all 180 comparisons, fixed insertion beats fixed Hybrid LOOK on AWT in 124 sessions, but its session-mean AWT is still 25.72 s greater because the adverse workloads have much larger delays.

The traffic distribution matters even at the same rate. NN Traffic has the best mean AJT in down-peak traffic (50.56 s), while soft-age LOOK has the best in up-peak traffic (52.31 s). Adaptive leads under medium-rate mixed and uniform traffic. Standby LOOK also benefits from the peak distributions: it improves mean AJT compared with plain LOOK from 67.47 to 52.70 s in up-peak, and from 82.88 to 60.49 s in down-peak. At low mixed load, however, standby LOOK is slightly worse than ordinary LOOK.

These comparisons show why the choice should depend on workload rather than on one global ranking.

## Effect of building configuration

For each building, average the same 18 comparisons across the six conditions and three seeds. The winning algorithms and their scores are shown below. Where a metric is tied, both algorithms are listed.

| Building | Lowest AWT (s) | Lowest AJT (s) | LOOK AJT | Original AJT |
| --- | --- | --- | ---: | ---: |
| `tower` | `alg_nn_traffic` (47.84) | `alg_nn_traffic` (78.40) | 96.24 | 440.31 |
| `compact` | `alg_nn_traffic` (24.21) | `alg_nn_traffic` (43.28) | 58.73 | 205.03 |
| `zoned` | `alg_nn_traffic` (23.97) | `alg_nn_traffic` (43.13) | 47.92 | 138.91 |
| `terraced` | `alg_nn_adaptive` (25.39) | `alg_nn_adaptive` (45.45) | 53.44 | 219.72 |
| `residential_single` | `alg_look` (155.04) | `alg_look` (185.63) | 185.63 | 1,199.34 |
| `hotel_twin` | `alg_nn_traffic` (42.69) | `alg_nn_traffic` (68.09) | 132.92 | 339.44 |
| `hospital_three` | `alg_nn_traffic` (27.69) | `alg_adaptive` (50.60) | 75.84 | 138.41 |
| `office_four` | `alg_adaptive` (17.37) | `alg_adaptive` (37.61) | 66.60 | 80.30 |
| `highrise_zoned` | `alg_hybrid_insertion`, `alg_nn_adaptive` (18.64) | `alg_hybrid_insertion`, `alg_nn_adaptive` (36.85) | 42.14 | 65.27 |
| `split_level_sparse` | `alg_nn_adaptive` (23.86) | `alg_soft_age_adaptive` (47.10) | 55.00 | 150.50 |

NN Traffic leads average journey time in four buildings (tower, compact, zoned and hotel twin). Adaptive leads in hospital and office four. NN Adaptive leads in terraced and ties fixed insertion in the high-rise zoned fixture. Soft-age adaptive leads in the sparse split-level fixture, whereas classical LOOK is best in the single-elevator residential building.

The mean results therefore represent a trade-off among buildings with materially different service capacity and routing opportunities. In particular, the slow single-car building carries much of the extreme waiting-time tail. The following additional breakdown retains the full study as the primary result and examines that difficult condition on its own.

### Single-elevator residential building at the highest rate

The three residential mixed 0.18 comparisons contain 962 requests per algorithm. The configured car has a six-passenger maximum. Results in this subset are:

| Algorithm | AWT | AJT | Mean duration (s) | Wait >600 s |
| --- | ---: | ---: | ---: | ---: |
| `alg_look` | 519.93 | 557.81 | 2,892.32 | 373 |
| `alg_standby_look` | 519.93 | 557.81 | 2,892.32 | 373 |
| `alg_soft_age_adaptive` | 557.73 | 595.26 | 2,958.88 | 384 |
| `alg_soft_age_look` | 560.16 | 597.63 | 2,958.80 | 388 |
| `alg_adaptive` | 563.95 | 601.40 | 2,972.02 | 388 |
| `alg_hybrid_look` | 564.45 | 601.91 | 2,968.23 | 390 |
| `alg_nn_adaptive` | 576.28 | 614.12 | 2,983.70 | 398 |
| `alg_nn_traffic` | 635.26 | 674.76 | 3,117.88 | 460 |
| `alg_hybrid_insertion` | 1,267.13 | 1,301.34 | 4,280.37 | 755 |
| `alg_1` | 3,325.42 | 3,342.33 | 8,422.05 | 875 |

All ten methods eventually drain the requests, but these are clearly demanding workloads. LOOK and standby LOOK produce byte-identical event logs in these three comparisons, with the shortest mean AJT (557.81 s) and 373 waits over ten minutes. The original allocator takes a mean 8,422 s of simulated time to finish the 1,800 s generation workload. Fixed insertion also accumulates a large queue.

For NN Traffic, 464 of its 465 waits over 600 s in the full study originate from the residential building; 460 are from the three heavy mixed residential runs. Its worst individual wait is still lower than the other methods' worst individual waits. This illustrates how a policy can reduce one extreme while more passengers cross a fixed threshold.

As a sensitivity calculation, averaging over the other nine buildings gives mean AJT 50.26 s for NN Traffic, 50.51 s for adaptive and 50.60 s for soft-age adaptive. These are still close. The residential sessions remain in the primary overall results: they are not invalid observations, and removing them from the main comparison would hide a real failure mode.

## Paired algorithm comparisons

Because each comparison uses a common input stream, the number of better, tied and worse sessions is informative alongside aggregate means. The table compares specific policy changes. A negative AJT difference means the first algorithm is better on average. The counts are shown as better / tied / worse for the first algorithm.

| Comparison | AWT: better / tied / worse | AJT: better / tied / worse | Mean AJT difference (s) | Byte-identical event logs |
| --- | --- | --- | ---: | ---: |
| `alg_standby_look` vs `alg_look` | 118 / 12 / 50 | 115 / 12 / 53 | -6.631 | 12 |
| `alg_adaptive` vs `alg_look` | 161 / 0 / 19 | 161 / 0 / 19 | -16.035 | 0 |
| `alg_adaptive` vs `alg_hybrid_look` | 131 / 1 / 48 | 117 / 1 / 62 | -1.112 | 1 |
| `alg_nn_adaptive` vs `alg_adaptive` | 45 / 97 / 38 | 45 / 98 / 37 | +0.608 | 97 |
| `alg_nn_traffic` vs `alg_adaptive` | 61 / 76 / 43 | 51 / 76 / 53 | +0.964 | 76 |
| `alg_soft_age_adaptive` vs `alg_adaptive` | 21 / 139 / 20 | 23 / 139 / 18 | -0.141 | 139 |
| `alg_soft_age_look` vs `alg_hybrid_look` | 50 / 76 / 54 | 56 / 76 / 48 | -0.192 | 76 |
| `alg_hybrid_insertion` vs `alg_hybrid_look` | 124 / 0 / 56 | 110 / 0 / 70 | +25.202 | 0 |

NN Traffic has the lowest AJT outright in 36 of the 180 sessions and is tied for or outright best in 72, more than any other algorithm. It also has the lowest mean AJT (alone or tied) in 20 out of 60 building/pattern/rate groups when the three seeds are averaged. Soft-age adaptive, by contrast, has the lowest overall mean AJT but is tied for or outright best in 53 individual sessions. Winning a large number of sessions is not equivalent to reducing the magnitude of delays in the hardest sessions.

### Learned selectors

The two neural controllers were trained offline; they do not learn from the final benchmark while it runs. The initial network selects insertion or LOOK; the traffic-aware network can override the rule-based adaptive choice.

The policy statistic files count nonempty stop decisions, not transported passengers. Summing the counters across all cars and sessions gives:

| Algorithm | Insertion | LOOK | Insertion share | NN overrides | Soft-age comparisons | Soft-age switches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `alg_hybrid_insertion` | 45,582 | 0 | 100.00% | — | — | — |
| `alg_hybrid_look` | 0 | 45,446 | 0.00% | — | — | — |
| `alg_adaptive` | 37,787 | 7,221 | 83.96% | — | — | — |
| `alg_nn_adaptive` | 42,135 | 2,639 | 94.11% | — | — | — |
| `alg_nn_traffic` | 38,012 | 7,065 | 84.33% | 2,730 | — | — |
| `alg_soft_age_adaptive` | 37,767 | 7,255 | 83.89% | — | 444 | 69 |
| `alg_soft_age_look` | 0 | 45,403 | 0.00% | — | 2,124 | 254 |

NN Adaptive selects insertion more often than the heuristic (94.11% vs 83.96% of decisions). It produces byte-identical logs to ordinary adaptive in 97 sessions. Its overall AWT and AJT are slightly worse than those of the heuristic; the final results do not justify describing the first network as an overall improvement.

NN Traffic overrides the heuristic on 2,730 of 45,077 decisions (6.06%), with at least one override in 142 comparisons. Its overall insertion fraction remains close to the heuristic. It improves the mean session p95 by 4.74% and the mean session maximum by 9.48% relative to adaptive; the worst individual wait is 21.13% smaller. On the other hand, its overall AJT is 1.47% greater, its pooled p95 is 2.15% greater, and 62 more passengers wait over 600 s. It produces identical event logs to adaptive in 76 sessions. The learned override is useful in particular workloads, but this study does not show a universal improvement.

### Soft-age priority

The soft-age controllers use a bounded age-aware preference only when an empty car considers alternative LOOK directions. This is intentionally different from the hard age-based overrides evaluated earlier.

Soft-age adaptive chooses the age-preferred alternative 69 times out of 444 eligible comparisons (15.54%); those switches occur in 41 of the 180 sessions. The soft-age LOOK variant chooses that alternative 254 times out of 2,124 comparisons (11.96%), across 104 sessions. These numbers are counts of routing choices, not numbers of passengers.

Comparing with their respective baselines, the adaptive variant reduces average AJT by 0.14 s (0.22%) and mean session p95 by 2.70 s (2.37%). The LOOK variant reduces average AJT by 0.19 s (0.29%) and mean session p95 by 1.88 s (1.60%). The number of very long waits decreases by 13 for the adaptive variant and by two for the LOOK variant. There is no reduction in the worst individual wait for either variant. Soft-age adaptive reproduces the ordinary adaptive event log in 139 sessions; soft-age LOOK reproduces fixed Hybrid LOOK's log in 76.

These small, mixed improvements are consistent with the earlier soft-age experiment. The mechanism is less disruptive than a hard override, but it offers only a modest overall benefit. The study supports retaining it as an option rather than claiming that the additional scoring formula makes a large difference.

## Interpretation and choice of algorithm

The following choices are supported by this specific test suite:

| Objective | Candidate | Reason |
| --- | --- | --- |
| Minimize overall mean waiting and journey time | `alg_soft_age_adaptive` | Best under both aggregation methods; fewest waits exceeding 600 s |
| Prefer a simpler general-purpose selector | `alg_adaptive` | Within 0.14 s in mean AJT of the best and does not depend on a trained model |
| Minimize the mean session p95 or maximum | `alg_nn_traffic` | Best on both session-level tail summaries, and lowest observed worst individual wait |
| Prioritize pooled waiting-time percentile or simple directional routing | `alg_soft_age_look` | Lowest pooled p95 and fewest waits exceeding 300 s |
| Serve the tested heavily loaded single-car building | `alg_look` or `alg_standby_look` | Best results in the high-demand residential subset |

For the general-purpose implementation, ordinary adaptive is a reasonable default because its mean performance is almost indistinguishable from soft-age adaptive and its decision mechanism is simpler. Soft-age adaptive is the empirical winner if mean passenger service time is the primary objective. The neural models remain valuable research comparisons, particularly for traffic patterns with predictable lobby flows and for reducing some extreme waits, rather than an automatically superior replacement for conventional heuristics.

The adaptive family relies on bounded insertion planning, which was more computationally expensive than directional planning in the small earlier ESP32 benchmark (see [ESP32_Benchmark_Results.md](ESP32_Benchmark_Results.md)). That benchmark established feasibility for a limited trace, not an upper bound on execution time or memory under these heavier workloads. Fixed Hybrid LOOK and soft-age LOOK are useful alternatives when allocator computation is an important constraint. The current PC study measures simulated passenger service, **not** ESP32 resource usage or native algorithm CPU time. A small reproducible PC/ESP32 route discrepancy was also documented earlier and remains unresolved.

## Limitations and conclusion

This is a broad comparison within the project's synthetic building and request-generator model. Travel parameters, boarding and unloading times and capacity are simulated. The test uses three new seeds, but common arrival sequences and repeated buildings limit independent sampling. No statistical significance or general optimality is established by these descriptive comparisons. Real traffic involves parties, schedule-driven arrivals, elevator outages and other effects that are outside the current generator. Rates are not normalized by car capacity. The suite does not compare energy consumption, actual power usage, maximum sustainable arrival rate, or controller runtime under peak hardware conditions.

The largest observed improvement is between the original FIFO-style allocator and the methods that can serve multiple compatible requests along a route. This comparison does not isolate the effects of assignment, boarding and route selection. The adaptive methods avoid the particularly poor high-load results of fixed insertion, although they do not consistently outperform directional LOOK in every building. Standby positioning can help at appropriate times, learning can improve decisions in selected traffic conditions, and soft age-priority can reduce some long waits. None dominates every building and metric.

The final benchmark provides sufficient evidence to compare the selected methods and choose a default for this simulator. Further development should be motivated by the remaining documented weaknesses, especially prolonged waits under heavy demand in the single-elevator configuration and the small cross-platform route discrepancy, rather than treating a difference of a few tenths of a simulated second as proof that a more complex controller is better.

## Subsequent hardware validation

The selected controller was later evaluated on the physical ESP32 in four
additional workloads. See [Soft_Age_ESP32_Validation.md](Soft_Age_ESP32_Validation.md).
Those measurements are separate from the 180 PC comparisons above.

For theoretical costs of the compared controllers, see the
[complexity analysis](../algorithms/Complexity_Analysis.md). It complements,
rather than replaces, these empirical passenger-service comparisons.
