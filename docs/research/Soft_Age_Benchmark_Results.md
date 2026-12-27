# Soft age-based routing: benchmark results

The preceding experiment (sessions 54–71) found that overriding a car's
route when an old request crosses a threshold can increase waiting
times instead of reducing them. The soft age-based algorithms were
introduced to find out whether a less disruptive preference would
produce a better result.

The new mechanism only changes LOOK direction selection when the car
is empty. It considers the ordinary LOOK choice and the opposite
starting direction, estimates each candidate's boardable group, and
compares the age bonus of those groups against the additional service
cost and a direction-choice penalty. The original adaptive insertion
selector and insertion behavior are unchanged. The preference is
bounded, depends on each elevator's estimated cycle time, and does not
interrupt the ordinary routing of onboard passengers. The detailed
formula is in [soft_age.md](../algorithms/soft_age.md).

## Experimental setup

The results come from sessions 72–89, supplied in
`sessions_72-89.zip`. Ten algorithms run against the same request stream
within each comparison. The three buildings are unchanged from the
hard-age experiment: single-elevator residential, the original tower
(two elevators), and the zoned high-rise (five elevators).
The arrival rates are 0.08 and 0.18 requests per second, with seeds
61, 62 and 63. Request generation lasts 1,800 simulated seconds, followed
by a drain period during which all remaining passengers are delivered.
The tests were performed on the PC.

All 18 expected building/rate/seed combinations are present: 180
individual simulations, 4,233 requests per algorithm (1,293 at the
lower rate, 2,940 at the higher rate), and 42,330 completed journeys
across the ten algorithms.

The archive contains identical request CSVs within each comparison.
The combined benchmarks agree with the individual files. Every
passenger has exactly one assignment, pickup and dropoff in order,
on a compatible elevator, with correct pickup and destination floors.
The logged occupancy remains within the effective capacity and
returns to zero. Average waiting, riding, journey, maximum and p95
waiting times recalculated from the event logs agree with the
reported values. The recorded source hashes match the supplied
soft-age project, including the new header and both model headers.
This verifies the recorded sources, not the compiled executable.
No additional simulations or unit tests were run for this report.

The three buildings share arrival timestamps for corresponding
rate/seed pairs, while origin-destination selections are building
dependent. There are six arrival-time sequences applied to three
buildings, not 18 independent random streams. The seeds are new
relative to the preceding hard-age experiment, so comparisons between
hard and soft methods are made on this new common set of requests.

## Overall results

These are equal-weight means of the 18 session-level measurements.
All times are in simulated seconds. Average waiting time (AWT) is
request to pickup, riding time is pickup to dropoff, and average
journey time (AJT) is their sum. The maximum and p95 columns are
averages of session maxima and session percentiles, not pooled
maximums or percentiles. Duration includes the drain period.

| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait | Duration |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 143.58 | 32.98 | 176.56 | 534.44 | 370.49 | 2091.89 |
| `alg_adaptive` | 147.92 | 31.31 | 179.22 | 489.77 | 378.02 | 2095.72 |
| `alg_soft_age_adaptive` | 149.13 | 31.18 | 180.31 | 498.24 | 378.22 | 2096.29 |
| `alg_hybrid_look` | 151.85 | 31.57 | 183.42 | 470.90 | 377.20 | 2097.70 |
| `alg_soft_age_look` | 152.11 | 31.49 | 183.60 | 464.69 | 375.76 | 2102.34 |
| `alg_nn_adaptive` | 155.12 | 31.56 | 186.69 | 533.04 | 382.07 | 2114.02 |
| `alg_nn_traffic` | 159.53 | 32.40 | 191.93 | 496.85 | 364.30 | 2108.05 |
| `alg_age_adaptive` | 320.39 | 31.26 | 351.66 | 749.51 | 681.39 | 2479.04 |
| `alg_age_look` | 328.37 | 31.05 | 359.42 | 759.78 | 686.67 | 2488.34 |
| `alg_hybrid_insertion` | 337.28 | 27.20 | 364.49 | 781.64 | 676.54 | 2499.30 |


Ordinary LOOK leads on mean AWT, AJT and simulation duration in this
particular set of buildings. The traffic-aware neural selector has
the lowest mean p95 wait, while soft age LOOK has the lowest mean
session maximum wait. These observations do not identify one
universal best algorithm.

The soft variants are much closer to their baselines than the hard
variants. The question is whether that improvement over hard priority
also translates into a useful improvement over the original routing
algorithms.

## Direct comparison with the original algorithms

The following percentage changes compare the soft variants with their
corresponding original policies. Negative values are improvements for
time metrics.

| Metric | Soft adaptive vs adaptive | Soft LOOK vs hybrid LOOK |
| --- | ---: | ---: |
| AWT | +0.82% | +0.18% |
| Ride | -0.41% | -0.28% |
| AJT | +0.60% | +0.10% |
| Mean max wait | +1.73% | -1.32% |
| Mean p95 wait | +0.05% | -0.38% |
| Duration | +0.03% | +0.22% |


Soft adaptive increases mean AJT by 0.60% and mean maximum wait by
1.73%. Soft LOOK increases AJT by 0.10% but reduces mean maximum
wait by 1.32% and mean p95 by 0.38%. These modest differences do not
demonstrate a reliable improvement, especially with only three seeds.

For each metric, the next table counts sessions in which the new
method was better, worse or equal to its baseline (ties within
0.0000001 seconds).

| Metric | Soft adaptive (win / loss / tie) | Soft LOOK (win / loss / tie) |
| --- | ---: | ---: |
| AWT | 2 / 3 / 13 | 5 / 6 / 7 |
| Ride | 3 / 2 / 13 | 5 / 6 / 7 |
| AJT | 2 / 3 / 13 | 6 / 5 / 7 |
| Mean max wait | 1 / 2 / 15 | 4 / 5 / 9 |
| Mean p95 wait | 2 / 3 / 13 | 4 / 5 / 9 |
| Duration | 2 / 3 / 13 | 2 / 7 / 9 |


The soft adaptive and original adaptive output CSVs are byte-identical
in 13 sessions. The corresponding soft LOOK pair is identical in
seven sessions. Both counts agree with the number of sessions with
no soft switches. The similar benchmark values therefore reflect
many genuinely unchanged event sequences, not only cancellation
between large improvements and deteriorations.

## Comparison with hard age priority

Both hard-priority modes are rerun in this experiment, so the comparison
uses identical requests rather than comparing different random seeds.

| Metric | Soft adaptive vs hard adaptive | Soft LOOK vs hard LOOK |
| --- | ---: | ---: |
| AWT | -53.46% | -53.68% |
| Ride | -0.26% | +1.42% |
| AJT | -48.73% | -48.92% |
| Mean max wait | -33.52% | -38.84% |
| Mean p95 wait | -44.49% | -45.28% |
| Duration | -15.44% | -15.51% |


AJT is approximately 49% lower for each soft controller compared with
its hard counterpart. This is useful evidence against the earlier
hard override, but it is not evidence that the age bonus beats an
ordinary routing policy. The soft rule mostly preserves that policy.

## Long waiting times

Counts are obtained from the request and pickup events. Each algorithm
has the same denominator of 4,233 passengers. The last column is the
maximum individual wait across all 18 sessions.

| Algorithm | Wait >300 s | Share >300 s | Wait >600 s | Share >600 s | Largest wait (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 634 | 14.98% | 394 | 9.31% | 2020.26 |
| `alg_adaptive` | 608 | 14.36% | 408 | 9.64% | 2093.21 |
| `alg_soft_age_adaptive` | 611 | 14.43% | 416 | 9.83% | 2093.21 |
| `alg_hybrid_look` | 606 | 14.32% | 418 | 9.87% | 2100.16 |
| `alg_soft_age_look` | 596 | 14.08% | 418 | 9.87% | 2100.16 |
| `alg_nn_adaptive` | 647 | 15.28% | 428 | 10.11% | 1999.34 |
| `alg_nn_traffic` | 785 | 18.54% | 519 | 12.26% | 1747.44 |
| `alg_age_adaptive` | 1646 | 38.88% | 1113 | 26.29% | 2217.03 |
| `alg_age_look` | 1671 | 39.48% | 1154 | 27.26% | 2335.90 |
| `alg_hybrid_insertion` | 1544 | 36.48% | 1066 | 25.18% | 2847.04 |


Soft LOOK reduces the number of waits longer than five minutes from
606 to 596, while the ten-minute count remains 418. Its largest
individual wait is unchanged. Soft adaptive increases both counts
(608 to 611 and 408 to 416), with its largest wait also unchanged.
Neither variant provides a convincing solution to extreme waits.

The soft variants are nevertheless much better than hard priority:
the number of waits over ten minutes falls from 1,113 to 416 and
from 1,154 to 418, respectively.

## How often did age affect a decision?

This experiment records policy statistics for all four age-sensitive
controllers. For the soft controllers, an eligible comparison means
an empty elevator had two distinct LOOK choices with a boardable
group at each. A switch means the alternative was selected. A switch
is included in the LOOK count; it is not an additional planning
decision. These are counts, not time spent in a policy.

| Algorithm | Insertion | LOOK | Eligible comparisons | Switches | % of all decisions switched | Sessions with switches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `alg_soft_age_adaptive` | 3533 | 2003 | 59 | 7 | 0.13% | 5 |
| `alg_soft_age_look` | 0 | 5639 | 241 | 28 | 0.50% | 11 |


Soft adaptive selects only seven alternatives from 59 eligible
comparisons (11.86%). Soft LOOK selects 28 alternatives from 241
comparisons (11.62%). More importantly, eligible comparisons are rare
relative to all route-planning decisions. This explains why most
results stay close to the baselines. Adaptive also uses insertion
for many decisions, so restricting the age bonus to LOOK reduces
its opportunities further. In the zoned high-rise at the lower rate,
adaptive never selects LOOK and the age rule has no opportunity.

The hard controllers use a different mechanism: a priority action
overrides the ordinary insertion or LOOK decision. Its count is
separate from both ordinary counts.

| Algorithm | Insertion | LOOK | Hard priority | % of total decisions in priority | Sessions with priority |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_age_adaptive` | 2973 | 165 | 2668 | 45.95% | 15 |
| `alg_age_look` | 0 | 3188 | 2687 | 45.74% | 15 |


The hard priority rule accounts for roughly 46% of planning decisions
overall. In the higher-rate residential sessions it accounts for
765 of 806 decisions (94.91%) in hard adaptive and 772 of 814
(94.84%) in hard LOOK. It is absent in the three low-rate high-rise
sessions. The high intervention rate is consistent with the earlier
hypothesis that a persistent backlog can turn a temporary override
into the main routing policy. It does not by itself prove that a
particular reversal or missed pickup caused the waiting-time increase.

## Building and traffic differences

Each row averages three seeds. The following table shows AJT and the
number of selected alternatives, focusing on the direct soft/baseline
comparisons.

| Building | Rate | Adaptive AJT | Soft adaptive AJT | Switches | Hybrid LOOK AJT | Soft LOOK AJT | Switches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `residential_single` | 0.08 | 112.65 | 113.01 | 1 | 116.29 | 117.34 | 2 |
| `residential_single` | 0.18 | 619.97 | 627.44 | 1 | 623.94 | 623.94 | 0 |
| `tower` | 0.08 | 67.71 | 67.71 | 0 | 74.89 | 76.33 | 6 |
| `tower` | 0.18 | 187.22 | 186.34 | 4 | 193.04 | 191.07 | 5 |
| `highrise_zoned` | 0.08 | 32.66 | 32.66 | 0 | 33.68 | 33.64 | 2 |
| `highrise_zoned` | 0.18 | 55.14 | 54.69 | 1 | 58.68 | 59.27 | 13 |


In the heavily loaded residential building, soft LOOK never chooses
the alternative direction. Its event logs are identical to the
baseline for all three higher-rate sessions. Soft adaptive switches
once in session 75, increasing AJT by 22.41 seconds in that session.
In a continuously busy elevator, the empty-car restriction prevents
the rule from acting precisely when backlogs are large.

In the higher-rate tower, the soft variants improve mean AJT
slightly (adaptive 187.22 to 186.34 s, hybrid LOOK 193.04 to 191.07 s).
However, the mean maximum wait of soft adaptive rises from 370.83
to 413.65 s. Soft LOOK lowers the mean maximum from 358.97 to
346.20 s. These small samples warrant caution.

For the zoned high-rise, the low-rate adaptive pair is identical,
and the higher-rate soft adaptive pair decreases AJT by approximately
0.45 s. Soft LOOK selects more alternatives there, but its mean
higher-rate AJT increases by approximately 0.59 s.

The largest individual improvement in AJT for soft adaptive occurs
in session 82 (tower, 0.18, seed 62), an improvement of 6.05 s.
The largest deterioration is the residential session 75 noted
above. For soft LOOK, session 82 improves AJT by 3.61 s, while
session 80 (tower, 0.08, seed 63) increases it by 7.22 s.

## Conclusion

The soft mechanism successfully avoids most of the performance loss
associated with repeatedly overriding the route. Its limited scope
also makes it ineffective at addressing persistent queues in the
heavily loaded residential building. There is no clear evidence that
either tested age-aware variant outperforms its original policy.

Taken together, the hard and soft experiments illustrate a trade-off:
a strong intervention can damage grouping and throughput, whereas
a conservative intervention may have too few opportunities to
improve fairness. This conclusion is specific to the implemented
rules, the fixed parameters and the building/traffic mix.

The project now has classical baselines, ETA/insertion methods,
standby variants, adaptive and learned selectors, and two forms
of age-based routing. Rather than tuning the same age bonus on these
results, the next useful step is a final comparison of selected
controllers across all building configurations and fresh request
streams, including varied traffic patterns if the request generator
supports them. Keep both age variants as research references. Use
LOOK, adaptive and hybrid LOOK as strong baselines, and retain the
learned selectors for comparison of tail behavior. A separate ESP32
evaluation should measure computation time, memory and communication
overhead, as well as agreement with the native implementation.
These PC benchmarks do not establish actual ESP32 performance. The proposed
follow-up was completed in the [final PC benchmark](Final_Benchmark_Results.md)
and [selected-controller ESP32 validation](Soft_Age_ESP32_Validation.md).

## Detailed group results

Each table reports means of three sessions. The waiting-tail metrics
are means of session-level maxima and percentiles.

### residential_single, rate 0.08

| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 75.89 | 32.80 | 108.70 | 296.91 | 190.69 |
| `alg_adaptive` | 79.86 | 32.79 | 112.65 | 319.29 | 209.29 |
| `alg_soft_age_adaptive` | 80.18 | 32.83 | 113.01 | 319.29 | 211.91 |
| `alg_hybrid_look` | 83.99 | 32.29 | 116.29 | 343.03 | 198.42 |
| `alg_soft_age_look` | 84.96 | 32.38 | 117.34 | 303.26 | 190.86 |
| `alg_nn_adaptive` | 91.49 | 34.77 | 126.26 | 336.66 | 217.27 |
| `alg_nn_traffic` | 81.06 | 36.12 | 117.18 | 311.71 | 188.65 |
| `alg_age_adaptive` | 245.65 | 34.31 | 279.96 | 552.46 | 508.73 |
| `alg_age_look` | 249.96 | 34.02 | 283.98 | 595.54 | 535.92 |
| `alg_hybrid_insertion` | 154.97 | 30.80 | 185.77 | 406.88 | 291.85 |

### residential_single, rate 0.18

| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 533.92 | 37.34 | 571.26 | 1702.40 | 1384.05 |
| `alg_adaptive` | 583.10 | 36.86 | 619.97 | 1762.33 | 1477.26 |
| `alg_soft_age_adaptive` | 590.29 | 37.15 | 627.44 | 1770.33 | 1483.43 |
| `alg_hybrid_look` | 587.08 | 36.86 | 623.94 | 1758.08 | 1483.87 |
| `alg_soft_age_look` | 587.08 | 36.86 | 623.94 | 1758.08 | 1483.87 |
| `alg_nn_adaptive` | 598.58 | 37.25 | 635.83 | 1738.21 | 1478.14 |
| `alg_nn_traffic` | 644.62 | 39.17 | 683.79 | 1643.97 | 1419.95 |
| `alg_age_adaptive` | 983.00 | 39.71 | 1022.71 | 2053.94 | 1930.50 |
| `alg_age_look` | 1011.51 | 40.60 | 1052.11 | 2110.24 | 1954.92 |
| `alg_hybrid_insertion` | 1302.83 | 33.13 | 1335.96 | 2624.52 | 2459.44 |

### tower, rate 0.08

| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 51.92 | 29.44 | 81.36 | 203.80 | 143.57 |
| `alg_adaptive` | 41.84 | 25.87 | 67.71 | 215.16 | 123.74 |
| `alg_soft_age_adaptive` | 41.84 | 25.87 | 67.71 | 215.16 | 123.74 |
| `alg_hybrid_look` | 48.74 | 26.15 | 74.89 | 161.58 | 123.28 |
| `alg_soft_age_look` | 49.99 | 26.35 | 76.33 | 168.32 | 126.99 |
| `alg_nn_adaptive` | 40.96 | 25.70 | 66.66 | 194.86 | 122.46 |
| `alg_nn_traffic` | 43.32 | 25.94 | 69.26 | 255.80 | 119.95 |
| `alg_age_adaptive` | 64.97 | 26.66 | 91.62 | 236.89 | 196.42 |
| `alg_age_look` | 62.97 | 24.29 | 87.26 | 191.75 | 156.57 |
| `alg_hybrid_insertion` | 40.96 | 25.70 | 66.66 | 194.86 | 122.46 |

### tower, rate 0.18

| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 137.98 | 58.28 | 196.26 | 749.03 | 339.57 |
| `alg_adaptive` | 131.29 | 55.93 | 187.22 | 370.83 | 310.99 |
| `alg_soft_age_adaptive` | 131.46 | 54.88 | 186.34 | 413.65 | 307.67 |
| `alg_hybrid_look` | 136.45 | 56.59 | 193.04 | 358.97 | 307.40 |
| `alg_soft_age_look` | 135.30 | 55.77 | 191.07 | 346.20 | 303.84 |
| `alg_nn_adaptive` | 148.10 | 55.30 | 203.40 | 649.07 | 328.78 |
| `alg_nn_traffic` | 137.36 | 56.43 | 193.79 | 485.08 | 314.96 |
| `alg_age_adaptive` | 568.04 | 50.50 | 618.54 | 1352.03 | 1257.54 |
| `alg_age_look` | 577.79 | 50.10 | 627.89 | 1361.34 | 1256.24 |
| `alg_hybrid_insertion` | 473.55 | 37.08 | 510.63 | 1192.00 | 1037.29 |

### highrise_zoned, rate 0.08

| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 19.85 | 16.93 | 36.78 | 90.26 | 57.77 |
| `alg_adaptive` | 16.68 | 15.98 | 32.66 | 82.83 | 47.26 |
| `alg_soft_age_adaptive` | 16.68 | 15.98 | 32.66 | 82.83 | 47.26 |
| `alg_hybrid_look` | 17.44 | 16.24 | 33.68 | 70.76 | 48.66 |
| `alg_soft_age_look` | 17.40 | 16.24 | 33.64 | 70.76 | 48.33 |
| `alg_nn_adaptive` | 16.68 | 15.98 | 32.66 | 82.83 | 47.26 |
| `alg_nn_traffic` | 16.69 | 15.98 | 32.67 | 82.83 | 47.26 |
| `alg_age_adaptive` | 16.68 | 15.98 | 32.66 | 82.83 | 47.26 |
| `alg_age_look` | 17.44 | 16.24 | 33.68 | 70.76 | 48.66 |
| `alg_hybrid_insertion` | 16.68 | 15.98 | 32.66 | 82.83 | 47.26 |

### highrise_zoned, rate 0.18

| Algorithm | AWT | Ride | AJT | Mean max wait | Mean p95 wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| `alg_look` | 41.91 | 23.06 | 64.97 | 164.22 | 107.29 |
| `alg_adaptive` | 34.72 | 20.41 | 55.14 | 188.14 | 99.58 |
| `alg_soft_age_adaptive` | 34.31 | 20.38 | 54.69 | 188.14 | 95.33 |
| `alg_hybrid_look` | 37.37 | 21.31 | 58.68 | 133.00 | 101.56 |
| `alg_soft_age_look` | 37.95 | 21.32 | 59.27 | 141.52 | 100.65 |
| `alg_nn_adaptive` | 34.93 | 20.37 | 55.30 | 196.60 | 98.53 |
| `alg_nn_traffic` | 34.14 | 20.76 | 54.90 | 201.72 | 95.06 |
| `alg_age_adaptive` | 44.02 | 20.42 | 64.45 | 218.88 | 147.90 |
| `alg_age_look` | 50.58 | 21.03 | 71.62 | 229.05 | 167.71 |
| `alg_hybrid_insertion` | 34.72 | 20.54 | 55.25 | 188.73 | 100.96 |

## Individual session journey times

All times are in seconds; column headings omit the common `alg_` prefix.

| Session | Building | Rate | Seed | Requests | look | adaptive | soft_age_adaptive | hybrid_look | soft_age_look | nn_adaptive | nn_traffic | age_adaptive | age_look | hybrid_insertion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 72 | `residential_single` | 0.08 | 61 | 154 | 115.58 | 119.53 | 119.53 | 126.32 | 124.39 | 140.49 | 129.84 | 299.69 | 342.01 | 239.24 |
| 73 | `residential_single` | 0.08 | 62 | 126 | 95.17 | 102.57 | 103.66 | 95.94 | 95.94 | 101.07 | 103.19 | 252.05 | 249.75 | 101.21 |
| 74 | `residential_single` | 0.08 | 63 | 151 | 115.34 | 115.83 | 115.83 | 126.59 | 131.70 | 137.23 | 118.51 | 288.14 | 260.17 | 216.88 |
| 75 | `residential_single` | 0.18 | 61 | 337 | 591.18 | 633.54 | 655.95 | 636.34 | 636.34 | 655.95 | 709.02 | 1071.02 | 1069.33 | 1367.86 |
| 76 | `residential_single` | 0.18 | 62 | 305 | 509.30 | 572.08 | 572.08 | 572.08 | 572.08 | 572.94 | 617.03 | 913.08 | 913.08 | 1218.22 |
| 77 | `residential_single` | 0.18 | 63 | 338 | 613.31 | 654.29 | 654.29 | 663.41 | 663.41 | 678.61 | 725.33 | 1084.02 | 1173.91 | 1421.79 |
| 78 | `tower` | 0.08 | 61 | 154 | 86.72 | 71.28 | 71.28 | 78.76 | 75.87 | 67.77 | 71.24 | 84.90 | 110.30 | 67.77 |
| 79 | `tower` | 0.08 | 62 | 126 | 77.05 | 59.84 | 59.84 | 69.94 | 69.94 | 60.73 | 60.76 | 68.63 | 73.68 | 60.73 |
| 80 | `tower` | 0.08 | 63 | 151 | 80.31 | 72.01 | 72.01 | 75.96 | 83.18 | 71.47 | 75.79 | 121.34 | 77.79 | 71.47 |
| 81 | `tower` | 0.18 | 61 | 337 | 179.38 | 179.76 | 179.76 | 192.02 | 192.02 | 206.67 | 201.24 | 637.31 | 626.19 | 539.73 |
| 82 | `tower` | 0.18 | 62 | 305 | 197.80 | 181.69 | 175.64 | 191.72 | 188.12 | 197.00 | 177.61 | 581.53 | 607.88 | 419.99 |
| 83 | `tower` | 0.18 | 63 | 338 | 211.59 | 200.23 | 203.62 | 195.38 | 193.08 | 206.54 | 202.52 | 636.78 | 649.60 | 572.17 |
| 84 | `highrise_zoned` | 0.08 | 61 | 154 | 38.98 | 35.86 | 35.86 | 38.25 | 38.29 | 35.86 | 35.89 | 35.86 | 38.25 | 35.86 |
| 85 | `highrise_zoned` | 0.08 | 62 | 126 | 34.24 | 30.08 | 30.08 | 30.64 | 30.64 | 30.08 | 30.08 | 30.08 | 30.64 | 30.08 |
| 86 | `highrise_zoned` | 0.08 | 63 | 151 | 37.11 | 32.05 | 32.05 | 32.16 | 32.00 | 32.05 | 32.05 | 32.05 | 32.16 | 32.05 |
| 87 | `highrise_zoned` | 0.18 | 61 | 337 | 67.94 | 57.05 | 57.05 | 61.14 | 62.81 | 56.90 | 57.28 | 77.17 | 91.70 | 56.76 |
| 88 | `highrise_zoned` | 0.18 | 62 | 305 | 59.37 | 52.09 | 52.09 | 55.52 | 53.80 | 52.27 | 50.80 | 58.95 | 59.66 | 52.27 |
| 89 | `highrise_zoned` | 0.18 | 63 | 338 | 67.59 | 56.28 | 54.93 | 59.37 | 61.19 | 56.73 | 56.62 | 57.22 | 63.49 | 56.73 |

## Individual soft priority decisions

AJT change is relative to the corresponding original policy (negative means improvement).

| Session | Adaptive comparisons | Adaptive switches | Adaptive AJT change | LOOK comparisons | LOOK switches | LOOK AJT change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 72 | 5 | 0 | +0.00 | 5 | 1 | -1.94 |
| 73 | 7 | 1 | +1.08 | 9 | 0 | +0.00 |
| 74 | 5 | 0 | +0.00 | 4 | 1 | +5.11 |
| 75 | 4 | 1 | +22.41 | 2 | 0 | +0.00 |
| 76 | 4 | 0 | +0.00 | 4 | 0 | +0.00 |
| 77 | 1 | 0 | +0.00 | 2 | 0 | +0.00 |
| 78 | 2 | 0 | +0.00 | 20 | 2 | -2.89 |
| 79 | 1 | 0 | +0.00 | 16 | 0 | +0.00 |
| 80 | 0 | 0 | +0.00 | 19 | 4 | +7.22 |
| 81 | 10 | 0 | +0.00 | 9 | 0 | +0.00 |
| 82 | 9 | 3 | -6.05 | 10 | 3 | -3.61 |
| 83 | 4 | 1 | +3.39 | 10 | 2 | -2.30 |
| 84 | 0 | 0 | +0.00 | 6 | 1 | +0.04 |
| 85 | 0 | 0 | +0.00 | 2 | 0 | +0.00 |
| 86 | 0 | 0 | +0.00 | 5 | 1 | -0.16 |
| 87 | 4 | 0 | +0.00 | 44 | 4 | +1.67 |
| 88 | 1 | 0 | +0.00 | 34 | 4 | -1.72 |
| 89 | 2 | 1 | -1.34 | 40 | 5 | +1.82 |


Source archive SHA-256: `9940c94ff789c790c4ffd0bd7e31b5eb80298db98b60a51241dfa8c60cf8ed55`.
