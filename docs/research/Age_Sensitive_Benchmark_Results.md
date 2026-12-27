# Age-sensitive routing: benchmark results

The previous building experiments raised a question: could the allocation
algorithm reduce unusually long passenger waits by giving older requests
priority? The two age-sensitive variants were introduced to investigate this.
Both retain the existing hybrid elevator assignment rule and override the
normal routing policy when the oldest unresolved request reaches a threshold.

The threshold is the larger of 120 seconds and three estimated service
cycles for that elevator. The age is measured from the request timestamp,
including for an onboard passenger. The override directs the car toward
the oldest request's pickup or delivery, with dropoffs along the path and
capacity relief when necessary. It is a deterministic routing heuristic,
not a learned model. See `docs/algorithms/age_sensitive.md` for the policy
definition and the estimated cycle formula.

## Experimental setup

Sessions 54–71 in `sessions_54-71.zip` are the results of PC simulations
performed with eight algorithms. Each comparison uses a common generated
request stream. Passenger requests are generated for 1,800 simulated
seconds; the cars then continue until every passenger has been delivered.
The experiment uses arrival rates of 0.08 and 0.18 requests/s
(4.8 and 10.8 requests/minute), and seeds 58, 59 and 60.

| Building | Floors | Cars | Capacity (persons, by car) |
|---|---|---:|---|
| `residential_single` | -1 to 7 | 1 | 6 |
| `tower` | -2 to 20 | 2 | 13, 20 |
| `highrise_zoned` | -4 to 38 | 5 | 10, 14, 16, 18, 22 |

The high-rise has two lower-zone cars, two upper-zone cars serving
different floor ranges and the lobby, and an express car serving selected
floors. Each configuration retains its own motion, door and passenger
handling parameters. These rates represent different relative loads in
different buildings; the labels lower and higher rate do not imply equal
utilization across configurations.

All 18 expected building/rate/seed combinations are present (144 algorithm
runs). There are 4,284 passenger requests per algorithm: 1,359 at the
lower rate and 2,925 at the higher rate. In total, 34,272 passenger journeys
were completed. The request CSVs are identical across the algorithms
within each session. The combined and individual benchmark files agree.
Every request has one assignment, pickup and dropoff, using a compatible
elevator and the correct pickup and destination floors. Event ordering and
logged occupancy are consistent with the configured capacity limits.
Waiting, riding, journey, p95 and maximum waiting times recalculated from
the output logs agree with the benchmark values. Recorded source hashes
match the age-sensitive project sources, including the model headers.
This establishes source consistency, not the identity of the compiled
executables. No additional simulations were run to prepare this report.

Arrival timestamps are identical across buildings for each rate/seed pair,
but source/destination selections depend on the building. The experiment
therefore comprises six arrival-time sequences applied to three buildings,
rather than 18 independent traffic sequences.

## Overall results

The following values are equal-weight means of the 18 session metrics.
This gives each building and rate equal weight. The mean maximum and mean
p95 are averages of the respective session statistics, not a pooled
maximum or percentile. AWT is the elapsed time from request to pickup;
ride time is pickup to dropoff; AJT is the sum of these quantities. Duration
includes the drain period after generation ends. All time values are in
simulated seconds.

| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait | Duration |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 146.21 | 32.82 | 179.03 | 526.36 | 358.17 | 2089.07 |
| `alg_adaptive` | 151.50 | 31.67 | 183.17 | 527.22 | 370.11 | 2090.21 |
| `alg_hybrid_look` | 151.68 | 31.77 | 183.46 | 481.20 | 364.68 | 2087.49 |
| `alg_nn_adaptive` | 156.97 | 32.08 | 189.05 | 602.66 | 383.43 | 2100.61 |
| `alg_nn_traffic` | 160.44 | 32.92 | 193.36 | 472.21 | 361.57 | 2115.29 |
| `alg_hybrid_insertion` | 329.51 | 27.17 | 356.67 | 772.86 | 657.85 | 2486.71 |
| `alg_age_adaptive` | 346.13 | 30.46 | 376.59 | 810.07 | 717.16 | 2542.24 |
| `alg_age_look` | 346.35 | 31.10 | 377.45 | 788.17 | 716.12 | 2532.08 |


LOOK has the lowest average waiting and journey times in this particular
building mix. The earlier six-building experiment favored the adaptive
heuristic on these measures. The two experiments use different
configurations and seeds, so this is not evidence that the earlier
implementation regressed. Both should be retained as baselines.

The neural traffic selector has the lowest mean session maximum wait
(472.21 s), but it does not lead on average or p95 waiting time. No
algorithm dominates every metric.

## Paired comparison with the original policies

The appropriate comparison is between each new policy and its unchanged
baseline, because the age-aware adaptive and age-aware LOOK variants use
different original routing policies. A positive percentage here means an
increase in the measured time, which is undesirable.

| Metric | Age adaptive vs adaptive | Age LOOK vs hybrid LOOK |
| --- | ---: | ---: |
| AWT | +128.47% | +128.34% |
| Ride time | -3.81% | -2.12% |
| AJT | +105.60% | +105.74% |
| Mean max wait | +53.65% | +63.79% |
| Mean p95 wait | +93.77% | +96.37% |
| Duration | +21.63% | +21.30% |


Age adaptive more than doubles AJT and increases AWT by 128.47%.
Age LOOK produces a similar result. Both slightly reduce ride time,
but this comes at the expense of substantially longer waits before
boarding and longer completion times.

The following counts compare each variant to its own baseline session by
session. A win means a lower value, a tie means the values agree within
0.0000001 seconds.

| Metric | Age adaptive (win / loss / tie) | Age LOOK (win / loss / tie) |
| --- | ---: | ---: |
| AWT | 1 / 14 / 3 | 0 / 15 / 3 |
| AJT | 1 / 14 / 3 | 0 / 15 / 3 |
| Max wait | 3 / 12 / 3 | 0 / 15 / 3 |
| p95 wait | 0 / 14 / 4 | 0 / 15 / 3 |
| Duration | 0 / 15 / 3 | 1 / 14 / 3 |


## Long waits

The original motivation was to reduce very long waiting times. Counts
below are obtained from each passenger's actual request and pickup event,
not estimated from percentiles. Each algorithm has the same denominator
of 4,284 requests. The last column is the largest observed individual wait
across all 18 sessions, unlike the mean maxima above.

| Algorithm | Wait >300 s | Share >300 s | Wait >600 s | Share >600 s | Largest wait (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 636 | 14.85% | 416 | 9.71% | 1975.57 |
| `alg_adaptive` | 660 | 15.41% | 450 | 10.50% | 2062.62 |
| `alg_hybrid_look` | 640 | 14.94% | 447 | 10.43% | 2062.52 |
| `alg_nn_adaptive` | 701 | 16.36% | 451 | 10.53% | 2029.46 |
| `alg_nn_traffic` | 742 | 17.32% | 516 | 12.04% | 1655.36 |
| `alg_hybrid_insertion` | 1596 | 37.25% | 1069 | 24.95% | 2634.25 |
| `alg_age_adaptive` | 1739 | 40.59% | 1163 | 27.15% | 2283.56 |
| `alg_age_look` | 1688 | 39.40% | 1165 | 27.19% | 2283.56 |


The number of waits over ten minutes rises from 450 to 1,163 for the
adaptive pair, and from 447 to 1,165 for the LOOK pair. The average
session maxima and p95 waiting times also increase. This is not a case
where fairness improves in exchange for higher mean journey time: the
measured tails deteriorate as well.

## Results by building and arrival rate

Each row below averages three sessions, one for each seed. This makes it
possible to distinguish the effect of the override from differences in
building and demand. The full group tables are included later.

| Building | Rate | Adaptive AJT | Age adaptive AJT | Hybrid LOOK AJT | Age LOOK AJT |
| --- | ---: | ---: | ---: | ---: | ---: |
| `residential_single` | 0.08 | 122.78 | 286.34 | 120.61 | 281.26 |
| `residential_single` | 0.18 | 625.35 | 1097.50 | 624.39 | 1131.65 |
| `tower` | 0.08 | 70.77 | 131.01 | 74.39 | 110.73 |
| `tower` | 0.18 | 196.39 | 642.84 | 191.78 | 632.44 |
| `highrise_zoned` | 0.08 | 31.48 | 31.48 | 32.11 | 32.11 |
| `highrise_zoned` | 0.18 | 52.23 | 70.39 | 57.44 | 76.50 |


The residential building suffers at both rates. Under the higher rate,
the original LOOK has an AJT of 573.93 s, already indicating a large
backlog, but the age-sensitive modes exceed 1,097 s. Giving old requests
strict priority does not resolve insufficient service capacity.

In the tower, the largest relative deterioration occurs at the higher
rate: adaptive AJT increases from 196.39 to 642.84 s, and hybrid LOOK
from 191.78 to 632.44 s. Even the lower-rate means deteriorate.

In the zoned high-rise at the lower rate, both age variants exactly match
their corresponding baselines' benchmark metrics in all three sessions.
This is consistent with the override not changing their behavior,
although equal metrics alone do not prove it never activates.
At the higher rate, the mean waiting, journey and tail measures worsen,
but the absolute deterioration is smaller than in the residential
building or tower.

There are a few useful exceptions. In session 62 (tower, 0.08, seed 60),
age adaptive reduces AJT by 1.66 s and maximum wait by 30.81 s without
changing p95. Its maximum wait also improves in sessions 61 and 71, but
AJT and p95 increase in those sessions. Age LOOK never improves the
baseline's AJT, p95 or maximum wait in these comparisons.

## Interpretation

The results suggest that the hard override is too disruptive. LOOK
normally groups requests along a direction of travel, making useful
pickups and deliveries at several floors during a sweep. When the age
rule overrides that policy, the car may change direction earlier and
skip pickup opportunities, and relief or priority delivery stops admit
no new passengers. If the arrival rate keeps the queue old enough that
the override remains active, routing can increasingly resemble
oldest-request-first service rather than shared direction-based service.
This may reduce throughput and cause still more passengers to exceed
the priority threshold.

This is a plausible explanation based on the routing code, not a
measured breakdown of the actual decisions. The logged outputs do not
include the per-car priority activation counts for the age-sensitive
modes. The simulator's policy statistics allowlist omitted them, so
the frequency and duration of interventions are unknown. The allocator
also measures age against its latest observed simulation event time,
which may lag the simulator clock during gaps in events.
Consequently, the measurements establish poor performance of these
particular hard-priority implementations, but cannot establish which
individual rule caused the deterioration. The threshold is not a
guaranteed waiting-time bound, particularly when demand exceeds capacity.

## Conclusion and follow-up

Neither age-sensitive variant should replace its corresponding baseline.
The age of a request remains a potentially useful routing input, but
these results argue against overriding the complete route whenever
one request crosses a fixed threshold. The original policies, including
LOOK, hybrid LOOK and adaptive, remain stronger reference points.

A more promising alternative is a soft age-dependent preference inside
the existing routing decision. Older requests can receive increasing
weight, while distance, direction, predicted service time, capacity
and the cost of detouring other passengers still influence the choice.
For example, a direction-compatible pickup may get a bonus proportional
to a bounded function of its waiting age. This is an idea for a new
experiment, not a proven improvement. A separate mechanism may still
be needed to ensure progress for passengers who cannot be served along
the current direction.

Record both the policy decision counts and the age-related decisions
in the next experiment, and compare the new design with the original
baselines and hard-priority variants. Use new random seeds if parameters
are selected from the present results. The current benchmark contains
only three seeds, and the three buildings are a subset of the previous
building suite. All new results are from the PC; neither performance
nor resource usage of the new routing policies on a physical ESP32 is
established here. The proposed follow-up was completed in the
[soft age benchmark](Soft_Age_Benchmark_Results.md).

## Detailed group results

The tables below give equal-weight averages of AWT, AJT and waiting
tail metrics for each group of three seeds. Times are in seconds.


### residential_single, rate 0.08


| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 81.89 | 33.74 | 115.63 | 353.91 | 167.16 |
| `alg_adaptive` | 89.04 | 33.74 | 122.78 | 369.32 | 206.90 |
| `alg_hybrid_look` | 86.82 | 33.79 | 120.61 | 287.74 | 190.87 |
| `alg_nn_adaptive` | 101.88 | 37.53 | 139.41 | 535.61 | 245.61 |
| `alg_nn_traffic` | 82.44 | 36.14 | 118.58 | 318.16 | 202.06 |
| `alg_hybrid_insertion` | 149.54 | 33.02 | 182.56 | 401.05 | 294.45 |
| `alg_age_adaptive` | 253.38 | 32.95 | 286.34 | 577.01 | 503.78 |
| `alg_age_look` | 246.26 | 34.99 | 281.26 | 561.85 | 495.34 |


### residential_single, rate 0.18


| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 536.72 | 37.21 | 573.93 | 1836.04 | 1345.47 |
| `alg_adaptive` | 588.57 | 36.78 | 625.35 | 1842.82 | 1423.90 |
| `alg_hybrid_look` | 587.71 | 36.68 | 624.39 | 1855.61 | 1416.11 |
| `alg_nn_adaptive` | 596.69 | 36.64 | 633.33 | 1891.70 | 1445.80 |
| `alg_nn_traffic` | 649.25 | 38.60 | 687.84 | 1566.67 | 1378.19 |
| `alg_hybrid_insertion` | 1226.32 | 32.83 | 1259.15 | 2439.36 | 2298.70 |
| `alg_age_adaptive` | 1056.21 | 41.29 | 1097.50 | 2160.95 | 2003.35 |
| `alg_age_look` | 1090.57 | 41.08 | 1131.65 | 2197.48 | 2068.99 |


### tower, rate 0.08


| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 58.04 | 28.12 | 86.15 | 180.63 | 150.87 |
| `alg_adaptive` | 45.05 | 25.72 | 70.77 | 281.67 | 135.34 |
| `alg_hybrid_look` | 48.08 | 26.31 | 74.39 | 163.89 | 120.85 |
| `alg_nn_adaptive` | 45.66 | 25.48 | 71.14 | 272.82 | 138.69 |
| `alg_nn_traffic` | 47.35 | 26.52 | 73.87 | 217.17 | 146.21 |
| `alg_hybrid_insertion` | 45.06 | 25.34 | 70.40 | 252.17 | 130.72 |
| `alg_age_adaptive` | 106.19 | 24.82 | 131.01 | 323.82 | 255.36 |
| `alg_age_look` | 85.60 | 25.13 | 110.73 | 257.23 | 211.22 |


### tower, rate 0.18


| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 140.54 | 59.50 | 200.04 | 552.56 | 322.13 |
| `alg_adaptive` | 138.45 | 57.94 | 196.39 | 400.76 | 312.75 |
| `alg_hybrid_look` | 134.18 | 57.60 | 191.78 | 364.51 | 307.97 |
| `alg_nn_adaptive` | 149.30 | 57.66 | 206.97 | 652.78 | 328.14 |
| `alg_nn_traffic` | 135.40 | 60.20 | 195.61 | 455.42 | 305.19 |
| `alg_hybrid_insertion` | 508.33 | 36.51 | 544.84 | 1298.43 | 1081.91 |
| `alg_age_adaptive` | 593.94 | 48.91 | 642.84 | 1440.27 | 1306.35 |
| `alg_age_look` | 582.86 | 49.58 | 632.44 | 1358.80 | 1264.19 |


### highrise_zoned, rate 0.08


| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 19.06 | 16.06 | 35.13 | 80.70 | 55.80 |
| `alg_adaptive` | 16.27 | 15.21 | 31.48 | 91.81 | 47.37 |
| `alg_hybrid_look` | 16.46 | 15.66 | 32.11 | 73.81 | 50.97 |
| `alg_nn_adaptive` | 16.27 | 15.21 | 31.48 | 91.81 | 47.37 |
| `alg_nn_traffic` | 16.36 | 15.21 | 31.56 | 91.81 | 47.37 |
| `alg_hybrid_insertion` | 16.27 | 15.21 | 31.48 | 91.81 | 47.37 |
| `alg_age_adaptive` | 16.27 | 15.21 | 31.48 | 91.81 | 47.37 |
| `alg_age_look` | 16.46 | 15.66 | 32.11 | 73.81 | 50.97 |


### highrise_zoned, rate 0.18


| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 41.02 | 22.26 | 63.28 | 154.35 | 107.56 |
| `alg_adaptive` | 31.60 | 20.63 | 52.23 | 176.92 | 94.39 |
| `alg_hybrid_look` | 36.85 | 20.58 | 57.44 | 141.67 | 101.32 |
| `alg_nn_adaptive` | 32.02 | 19.94 | 51.96 | 171.26 | 94.95 |
| `alg_nn_traffic` | 31.84 | 20.86 | 52.70 | 184.04 | 90.42 |
| `alg_hybrid_insertion` | 31.52 | 20.09 | 51.61 | 154.32 | 93.96 |
| `alg_age_adaptive` | 50.79 | 19.60 | 70.39 | 266.55 | 186.77 |
| `alg_age_look` | 56.35 | 20.15 | 76.50 | 279.84 | 206.02 |


## Individual session journey times

These are the individual session AJT values underlying the group
averages. Column names omit the common `alg_` prefix.

| Session | Building | Rate | Seed | Passengers | look | adaptive | hybrid_look | nn_adaptive | nn_traffic | hybrid_insertion | age_adaptive | age_look |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 54 | `residential_single` | 0.08 | 58 | 158 | 122.11 | 139.74 | 124.57 | 156.24 | 136.37 | 252.40 | 357.79 | 297.41 |
| 55 | `residential_single` | 0.08 | 59 | 148 | 113.24 | 112.93 | 118.36 | 131.53 | 104.05 | 158.16 | 244.88 | 290.02 |
| 56 | `residential_single` | 0.08 | 60 | 147 | 111.54 | 115.68 | 118.91 | 130.48 | 115.31 | 137.12 | 256.33 | 256.33 |
| 57 | `residential_single` | 0.18 | 58 | 333 | 599.66 | 629.17 | 629.17 | 630.99 | 667.97 | 1361.19 | 1177.84 | 1177.84 |
| 58 | `residential_single` | 0.18 | 59 | 316 | 516.01 | 583.72 | 581.11 | 605.10 | 643.49 | 1171.78 | 1037.11 | 1091.85 |
| 59 | `residential_single` | 0.18 | 60 | 326 | 606.13 | 663.17 | 662.91 | 663.90 | 752.07 | 1244.49 | 1077.54 | 1125.26 |
| 60 | `tower` | 0.08 | 58 | 158 | 94.54 | 74.09 | 82.81 | 74.01 | 81.94 | 74.01 | 189.16 | 161.90 |
| 61 | `tower` | 0.08 | 59 | 148 | 77.12 | 68.54 | 66.83 | 74.69 | 71.50 | 72.46 | 135.87 | 92.75 |
| 62 | `tower` | 0.08 | 60 | 147 | 86.80 | 69.66 | 73.54 | 64.72 | 68.17 | 64.72 | 68.00 | 77.54 |
| 63 | `tower` | 0.18 | 58 | 333 | 205.27 | 202.48 | 193.29 | 214.55 | 197.81 | 585.30 | 646.86 | 626.39 |
| 64 | `tower` | 0.18 | 59 | 316 | 190.45 | 195.71 | 186.28 | 200.24 | 188.13 | 540.63 | 585.57 | 629.79 |
| 65 | `tower` | 0.18 | 60 | 326 | 204.40 | 190.98 | 195.78 | 206.11 | 200.89 | 508.60 | 696.10 | 641.13 |
| 66 | `highrise_zoned` | 0.08 | 58 | 158 | 36.27 | 33.31 | 34.11 | 33.31 | 33.55 | 33.31 | 33.31 | 34.11 |
| 67 | `highrise_zoned` | 0.08 | 59 | 148 | 35.29 | 31.11 | 31.94 | 31.11 | 31.11 | 31.11 | 31.11 | 31.94 |
| 68 | `highrise_zoned` | 0.08 | 60 | 147 | 33.81 | 30.03 | 30.29 | 30.03 | 30.03 | 30.03 | 30.03 | 30.29 |
| 69 | `highrise_zoned` | 0.18 | 58 | 333 | 60.41 | 53.75 | 58.32 | 54.88 | 54.60 | 53.83 | 89.93 | 93.15 |
| 70 | `highrise_zoned` | 0.18 | 59 | 316 | 66.99 | 52.84 | 59.66 | 51.15 | 53.21 | 51.15 | 70.01 | 77.28 |
| 71 | `highrise_zoned` | 0.18 | 60 | 326 | 62.43 | 50.09 | 54.34 | 49.84 | 50.29 | 49.84 | 51.24 | 59.08 |


Source archive SHA-256: `2b3987799bd5d5873712a5b72fbef4c26e18d849ad6e191eda943b6f8154b632`.
