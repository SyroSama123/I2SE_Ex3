# Generalization across building configurations: results

This experiment extends the previous traffic-aware learning comparisons to six
new building configurations. The configuration files, simulation protocol and
reproduction commands are described in `Building_Generalization.md`. The
allocator and both trained networks were unchanged.

## Experimental setup and validation

Sessions 18–53 were run on the PC using the six research algorithms, two
arrival rates (0.08 and 0.18 requests per second), three seeds (55–57),
and a generation duration of 1,800 simulated seconds. After generation
stopped, all passengers were delivered before the benchmark was finalized.
The new configurations were not part of the traffic-aware network's
training or model-selection dataset.

The uploaded archive contains all 36 expected building/rate/seed
combinations, or 216 individual simulations. Across these comparisons
there are 8,328 generated requests per algorithm (2,598 at the lower rate
and 5,730 at the higher rate). Across six algorithms, 49,968 passenger
journeys were completed and checked.

The shared and per-algorithm request CSVs are byte-identical within each
comparison, and the individual and combined benchmark records agree.
The output logs contain exactly one assignment, pickup and dropoff per
request, with a consistent compatible elevator, correct floors,
chronological passenger events and occupancy within capacity. Waiting,
riding, journey, maximum and p95 waiting times were recalculated from the
events and matched the reported values. Recorded source hashes, including
both trained model headers, match the building-experiments project.
These are source hashes rather than compiled executable hashes.

The same rate and seed give identical arrival timestamps across all six
buildings, but origin–destination choices depend on the available floors
and service zones. The three seeds are reused across configurations;
the 36 comparisons should not be treated as 36 independent random
traffic streams. The reported summaries are descriptive.

## Overall results

All numerical results below are equal-weight means of the corresponding
session-level metrics. In particular, the maximum and p95 columns are
means of session maxima and session percentiles, not global maxima or
pooled percentiles. The six buildings and two rates have equal weight.
The absolute arrival rates are the same for all buildings, but their
relative loads differ.

| Algorithm | AWT (s) | Ride (s) | AJT (s) | Mean max wait (s) | Mean p95 wait (s) | Mean duration (s) |
|---|---:|---:|---:|---:|---:|---:|
| `alg_adaptive` | 86.74 | 26.88 | 113.62 | 390.61 | 231.29 | 1978.76 |
| `alg_hybrid_look` | 87.72 | 27.00 | 114.72 | 344.12 | 230.13 | 1978.00 |
| `alg_nn_adaptive` | 89.47 | 27.40 | 116.87 | 390.30 | 238.71 | 1985.61 |
| `alg_nn_traffic` | 89.97 | 28.07 | 118.04 | 345.53 | 221.52 | 1983.79 |
| `alg_look` | 103.56 | 29.53 | 133.09 | 515.64 | 325.45 | 2034.57 |
| `alg_hybrid_insertion` | 173.86 | 25.20 | 199.07 | 478.77 | 372.92 | 2173.56 |

The adaptive heuristic achieves the lowest mean waiting and journey times.
Compared with the heuristic, the traffic-aware network increases AWT
by 3.73% and AJT by 3.89%. It reduces mean session maximum waiting time
by 11.54% and mean session p95 waiting time by 4.22%, however. Compared
with the original neural network, it increases AWT by 0.56% and AJT by
1.00%, while reducing mean maximum and p95 waiting times by 11.47%
and 7.20%, respectively.

In paired AJT comparisons against the heuristic, the traffic-aware model
wins 11 sessions, loses 19, and ties six. Against the original network,
it wins 17, loses 13, and ties six. A larger number of wins does not
necessarily imply a lower overall mean: the size of the differences
matters. Across all six algorithms, the adaptive heuristic is a sole
AJT winner in nine sessions and tied for best in seven; the traffic
network is a sole winner in nine and tied for best in five. The
remaining counts are listed below; tied session wins contribute to
every tied controller, so the shared-winner counts do not sum to 36.

| Algorithm | Sole AJT wins | Shared or sole AJT wins |
|---|---:|---:|
| `alg_look` | 6 | 6 |
| `alg_hybrid_insertion` | 0 | 9 |
| `alg_hybrid_look` | 1 | 1 |
| `alg_adaptive` | 9 | 16 |
| `alg_nn_adaptive` | 2 | 11 |
| `alg_nn_traffic` | 9 | 14 |

Ties are determined on unrounded metrics with an absolute tolerance of 1e-7 seconds.

## Results by building and arrival rate

Mean AJT in seconds across seeds 55–57. Bold marks the best unrounded group mean (including ties).

| Building | Rate | LOOK | Hybrid insertion | Hybrid LOOK | Adaptive | First NN | Traffic NN |
|---|---:|---:|---:|---:|---:|---:|---:|
| `residential_single` | 0.08 | **117.12** | 194.61 | 121.73 | 125.11 | 132.15 | 132.13 |
| `residential_single` | 0.18 | **513.01** | 1172.38 | 558.04 | 569.75 | 584.80 | 606.96 |
| `hotel_twin` | 0.08 | 76.92 | 62.25 | 63.01 | **62.03** | 62.63 | 63.71 |
| `hotel_twin` | 0.18 | 279.37 | 493.11 | 163.27 | **157.24** | 166.26 | 161.24 |
| `hospital_three` | 0.08 | 72.13 | **44.17** | 46.82 | **44.17** | **44.17** | 44.52 |
| `hospital_three` | 0.18 | 156.72 | 118.11 | 107.78 | **104.57** | 111.62 | 106.97 |
| `office_four` | 0.08 | 51.65 | **29.94** | 30.81 | **29.94** | **29.94** | **29.94** |
| `office_four` | 0.18 | 89.37 | 71.63 | 74.22 | **67.72** | 69.76 | 68.76 |
| `highrise_zoned` | 0.08 | 38.43 | 34.28 | 36.04 | 34.28 | 34.28 | **34.26** |
| `highrise_zoned` | 0.18 | 65.14 | **52.25** | 57.69 | 55.46 | **52.25** | 53.73 |
| `split_level_sparse` | 0.08 | 53.20 | 43.74 | 44.55 | **43.61** | 43.74 | 43.76 |
| `split_level_sparse` | 0.18 | 84.03 | 72.30 | 72.73 | **69.56** | 70.87 | 70.52 |


The residential building is the clearest failure case for the traffic-aware
controller in terms of mean journey time. LOOK wins every one of the six
residential sessions. At 0.18 requests per second, the network's AJT is
606.96 seconds versus 569.75 for the adaptive heuristic and 513.01 for
LOOK. Relative to the heuristic, the network's largest group AJT loss is
6.53%. Its mean session maximum waiting time is lower than the heuristic's
(1,511.29 versus 1,901.80 seconds), as is its mean p95, but average journey
time and the number of waits over 600 seconds are worse.

The high-rise is the exception for the heuristic comparison: the traffic
network narrowly wins at the lower rate and reduces AJT by 3.13% against
the adaptive heuristic at the higher rate. At the higher rate, however,
fixed hybrid insertion and the first neural model both do better than the
traffic-aware model. In the office at the lower rate, the network makes
no overrides; it exactly matches the heuristic, first network and fixed
insertion across all three seeds. The other buildings generally show only
small differences between the learned and heuristic controllers.

## Sensitivity to the single-elevator case

The residential configuration contributes 83.39% of the summed signed
AJT disadvantage of the traffic-aware model relative to the heuristic.
This does not mean the configuration should be discarded: it is a valid
building and an intentional overload stress test. For context, the
following descriptive sensitivity calculation uses only the other
five buildings (30 comparisons).

| Algorithm | AWT (s) | Ride (s) | AJT (s) | Mean max wait (s) | Mean p95 wait (s) | Mean duration (s) |
|---|---:|---:|---:|---:|---:|---:|
| `alg_adaptive` | 41.45 | 25.41 | 66.86 | 237.45 | 117.18 | 1889.33 |
| `alg_nn_traffic` | 41.58 | 26.16 | 67.74 | 225.39 | 119.32 | 1888.32 |
| `alg_nn_adaptive` | 43.07 | 25.48 | 68.55 | 242.81 | 122.07 | 1894.23 |
| `alg_hybrid_look` | 44.14 | 25.55 | 69.69 | 190.20 | 117.39 | 1892.27 |
| `alg_look` | 68.21 | 28.48 | 96.70 | 401.08 | 238.32 | 1967.77 |
| `alg_hybrid_insertion` | 78.90 | 23.28 | 102.18 | 301.14 | 202.90 | 1995.29 |

Without the single-elevator workload, the traffic-aware network is still
1.32% slower than the adaptive heuristic in average journey time, but
is 1.18% faster than the original neural network. The conclusion remains
that it does not consistently beat the heuristic. The single-elevator
results should remain part of the primary benchmark.

## Tail waiting and policy decisions

The traffic-aware network has the lowest mean session p95 waiting time
in the overall experiment, whereas fixed hybrid LOOK has the lowest
mean session maximum waiting time. Threshold counts provide a different
view: the new network has more passengers waiting over 300 or 600 seconds
than the heuristic across all 36 sessions, despite lower averages of
the tail metrics. Lower p95 or mean maxima therefore should not be
interpreted as fewer very long waits in every case.

| Algorithm | Waits > 300 s | Waits > 600 s | Largest observed wait (s) |
|---|---:|---:|---:|
| `alg_look` | 803 | 461 | 2199.56 |
| `alg_hybrid_insertion` | 1439 | 1057 | 2480.71 |
| `alg_hybrid_look` | 551 | 363 | 1967.22 |
| `alg_adaptive` | 567 | 369 | 2119.07 |
| `alg_nn_adaptive` | 604 | 381 | 2117.12 |
| `alg_nn_traffic` | 653 | 409 | 1608.22 |


All 409 waits over 600 seconds under the traffic-aware policy occurred
in the single-elevator residential building; the other five buildings
had none. The longest wait under that policy was 1,608.22 seconds in
session 23 (residential, rate 0.18, seed 57), for request R00000173
from floor 4 to floor 1. The longest wait under the heuristic was
2,119.07 seconds in the same session, for a different passenger.
These are different individual requests and should not be presented
as a paired passenger-level improvement.

The traffic network overrode the heuristic 1,128 times out of 11,843
recorded routing decisions (9.52%). At a rate of 0.08, the override
rate was 200/4,410 (4.54%); at 0.18, it was 928/7,433 (12.48%).
This is consistent with the network intervening more in the higher
workload, but override frequency does not establish that a decision
improved the schedule.

## Interpretation and next experiment

The results challenge the earlier conclusion based on Ariel Tower alone:
the traffic-aware model improves on the first neural network in several
settings, but neither network has a robust mean journey-time advantage
over the adaptive heuristic across the six new physical configurations.
The large differences in building size, service zones and load reinforce
the need to evaluate a controller across multiple configurations.

The current learned selector changes a routing choice between insertion
and LOOK; it does not learn an entirely new scheduling policy. The
single-car case removes most group-allocation effects, so it is a useful
case for isolating routing limitations. The teacher used in training
approximates future arrivals and boarding times rather than evaluating
all possible full-building schedules. It is plausible that a policy
trained on those local objectives will not generalize to overloaded
small cars, but these results alone do not identify a causal mechanism.

A reasonable next experiment is a configuration-driven age-sensitive
routing heuristic that considers accumulated waiting time when choosing
stops, including an explicit anti-starvation mechanism. This can be
compared against the existing heuristic, LOOK and the learned models
without changing the simulator or existing algorithms. The objective
should report both mean and tail waiting and journey time, rather than
optimizing only average wait. If the new heuristic is tuned using these
sessions, it must be evaluated using fresh seeds and configurations.
No model was retrained and no additional simulations were run for this
analysis. The proposed follow-up was later carried out; see
[hard age results](Age_Sensitive_Benchmark_Results.md) and
[soft age results](Soft_Age_Benchmark_Results.md).

## Individual results

Each row gives the six algorithms' average journey times in seconds.
Bold marks the best value before rounding; ties are shown explicitly.

| Session | Building | Rate | Seed | Requests | LOOK | Hybrid insertion | Hybrid LOOK | Adaptive | First NN | Traffic NN |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 18 | `residential_single` | 0.08 | 55 | 125 | **102.64** | 145.77 | 108.86 | 106.87 | 115.49 | 110.17 |
| 19 | `residential_single` | 0.08 | 56 | 160 | **132.49** | 241.63 | 139.50 | 142.88 | 144.73 | 158.04 |
| 20 | `residential_single` | 0.08 | 57 | 148 | **116.23** | 196.43 | 116.81 | 125.58 | 136.23 | 128.17 |
| 21 | `residential_single` | 0.18 | 55 | 312 | **439.38** | 1130.73 | 488.58 | 488.58 | 516.73 | 547.31 |
| 22 | `residential_single` | 0.18 | 56 | 309 | **525.21** | 1205.89 | 574.43 | 569.49 | 574.83 | 602.03 |
| 23 | `residential_single` | 0.18 | 57 | 334 | **574.44** | 1180.52 | 611.12 | 651.18 | 662.85 | 671.55 |
| 24 | `hotel_twin` | 0.08 | 55 | 125 | 68.57 | 50.77 | 50.10 | **49.87** | 50.77 | 54.05 |
| 25 | `hotel_twin` | 0.08 | 56 | 160 | 82.80 | 69.04 | 73.22 | 68.10 | **66.49** | 71.85 |
| 26 | `hotel_twin` | 0.08 | 57 | 148 | 79.41 | 66.93 | 65.71 | 68.14 | 70.61 | **65.23** |
| 27 | `hotel_twin` | 0.18 | 55 | 312 | 309.95 | 443.74 | 160.28 | **154.76** | 156.04 | 159.89 |
| 28 | `hotel_twin` | 0.18 | 56 | 309 | 272.29 | 494.22 | 163.62 | **158.71** | 165.75 | 161.18 |
| 29 | `hotel_twin` | 0.18 | 57 | 334 | 255.88 | 541.38 | 165.93 | **158.25** | 176.98 | 162.65 |
| 30 | `hospital_three` | 0.08 | 55 | 125 | 61.23 | 41.90 | 42.42 | 41.90 | 41.90 | **41.66** |
| 31 | `hospital_three` | 0.08 | 56 | 160 | 79.71 | **43.60** | 48.19 | **43.60** | **43.60** | 44.02 |
| 32 | `hospital_three` | 0.08 | 57 | 148 | 75.43 | **47.01** | 49.84 | **47.01** | **47.01** | 47.87 |
| 33 | `hospital_three` | 0.18 | 55 | 312 | 175.24 | 122.07 | 109.52 | **103.25** | 114.10 | 111.11 |
| 34 | `hospital_three` | 0.18 | 56 | 309 | 140.03 | 106.10 | 103.21 | 102.60 | 106.81 | **100.02** |
| 35 | `hospital_three` | 0.18 | 57 | 334 | 154.91 | 126.17 | 110.61 | **107.85** | 113.95 | 109.79 |
| 36 | `office_four` | 0.08 | 55 | 125 | 45.84 | 26.22 | **26.01** | 26.22 | 26.22 | 26.22 |
| 37 | `office_four` | 0.08 | 56 | 160 | 53.71 | **31.73** | 32.77 | **31.73** | **31.73** | **31.73** |
| 38 | `office_four` | 0.08 | 57 | 148 | 55.40 | **31.88** | 33.64 | **31.88** | **31.88** | **31.88** |
| 39 | `office_four` | 0.18 | 55 | 312 | 83.32 | 67.39 | 71.63 | 65.16 | 67.42 | **64.68** |
| 40 | `office_four` | 0.18 | 56 | 309 | 89.59 | 67.62 | 72.67 | **62.54** | 66.61 | 66.02 |
| 41 | `office_four` | 0.18 | 57 | 334 | 95.19 | 79.88 | 78.36 | 75.46 | **75.24** | 75.57 |
| 42 | `highrise_zoned` | 0.08 | 55 | 125 | 35.14 | **32.40** | 33.20 | **32.40** | **32.40** | **32.40** |
| 43 | `highrise_zoned` | 0.08 | 56 | 160 | 41.57 | 36.46 | 39.09 | 36.46 | 36.46 | **36.46** |
| 44 | `highrise_zoned` | 0.08 | 57 | 148 | 38.58 | 33.98 | 35.82 | 33.98 | 33.98 | **33.90** |
| 45 | `highrise_zoned` | 0.18 | 55 | 312 | 63.31 | 48.16 | 56.97 | 48.30 | 48.16 | **48.05** |
| 46 | `highrise_zoned` | 0.18 | 56 | 309 | 61.83 | **51.17** | 55.42 | 56.80 | **51.17** | 52.93 |
| 47 | `highrise_zoned` | 0.18 | 57 | 334 | 70.28 | **57.42** | 60.66 | 61.29 | **57.42** | 60.21 |
| 48 | `split_level_sparse` | 0.08 | 55 | 125 | 49.01 | **40.04** | 41.65 | **40.04** | **40.04** | **40.04** |
| 49 | `split_level_sparse` | 0.08 | 56 | 160 | 59.49 | 48.97 | 49.07 | **48.58** | 48.97 | 49.03 |
| 50 | `split_level_sparse` | 0.08 | 57 | 148 | 51.10 | **42.22** | 42.93 | **42.22** | **42.22** | **42.22** |
| 51 | `split_level_sparse` | 0.18 | 55 | 312 | 80.24 | 69.84 | 70.71 | 66.92 | 67.35 | **66.87** |
| 52 | `split_level_sparse` | 0.18 | 56 | 309 | 85.78 | 71.14 | 74.61 | 71.21 | 71.14 | **70.88** |
| 53 | `split_level_sparse` | 0.18 | 57 | 334 | 86.06 | 75.93 | 72.87 | **70.54** | 74.11 | 73.81 |

Source: user-provided `sessions_18-53.zip` (SHA-256: `c7b17e9d30072d9c5ad3cee3d275dd53a40fdd2c85d06c5185d61dbc0053964f`).
