# Soft Age Adaptive — ESP32 validation

27 December 2026

## Purpose

The [final PC benchmark](Final_Benchmark_Results.md) selected
`alg_soft_age_adaptive` as the best overall observed controller. This
experiment evaluates the selected controller on the physical
ESP32-S3-Zero connected to the PC simulator by Wi-Fi. It follows the
[earlier six-controller experiment](ESP32_Benchmark_Results.md), which
did not include Soft Age Adaptive itself.

The objective is to verify that the board can process the same online
requests, make valid allocation and routing decisions, and drain the
workload without errors, while measuring execution time and available heap.
Exact agreement with the PC is investigated separately from whether the
board successfully completes the workload.

## Workloads

The PC and ESP32 runs use the same building, seed, request generation
duration and traffic distribution within each comparison. Both run the
shared C++ allocation core; the PC uses a locally rebuilt native executable
and the board uses the previously uploaded instrumented firmware.

| Session | Building fixture | Floors / cars | Traffic | Rate (requests/s) | Seed | Generation (s) | Requests |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| 1 | tower | 23 / 2 | Mixed | 0.08 | 67 | 300 | 21 |
| 2 | highrise_zoned | 43 / 5 | Up-peak | 0.18 | 68 | 600 | 110 |
| 3 | residential_single | 9 / 1 | Mixed | 0.18 | 69 | 600 | 113 |
| 4 | residential_single | 9 / 1 | Down-peak | 0.08 | 66 | 1,800 | 123 |

The tower repeats the earlier hardware workload so that the selected
controller can be compared with the prior measurements. The high-rise
exercises unequal service zones, sparse express stops and lobby-origin
demand. The heavily loaded single-car mixed case accumulates a substantial
backlog. The fourth run reproduces a workload from final PC benchmark
session_90, chosen because the PC previously recorded five soft-age
direction switches.

Each run stops generating requests at the configured simulated duration
and continues until every passenger reaches their destination. The fourth
run crosses 1,800 s by one 0.05-second step due to floating-point clock
accumulation, as in the earlier PC benchmark.

## Correctness and provenance

The supplied `esp32_benchmark.zip` and `session_4.zip` include all four
comparison reports, eight complete runs and their input/output CSVs,
stop logs, diagnostics, policy statistics and profiles. Neither archive
had any corrupt entries in the CRC checks.

The following checks were performed directly on the stored files:

- All 367 generated requests were served on each platform, totaling 734
  completed journeys across eight runs. Each PC/ESP32 pair has a byte-identical
  request CSV.
- Each request has exactly one assignment, pickup and dropoff, in
  chronological order and on a single compatible car. All pickup and
  destination floors are correct, and every car finishes empty.
- Occupancy reconstructed from passenger events remains within the
  effective capacity of every car. The single residential car reaches its
  six-person limit.
- There are 435 recorded stops per platform (38, 178, 81 and 138, respectively).
  Every recorded stop is within the assigned car's service zone, and all
  pickup/dropoff events match a stop at the same floor and the expected
  door-open timestamp. All stops in these runs opened doors and had at
  least one passenger event, so this experiment does not separately
  exercise empty or door-free stops.
- All waiting, riding, journey, total waiting, total journey, maximum
  waiting and nearest-rank p95 waiting metrics were independently
  recomputed from the passenger CSVs. They agree with the recorded values
  within an absolute tolerance of 10 microseconds or relative tolerance
  of 1e-10.
- All eight metadata records mark completion. Effective configurations match
  the corresponding fixtures and overridden seeds. All recorded source
  hashes match the supplied submission source snapshot. The recorded Git
  parent revision is `6aaa9cb8527c9d2d1e1d433a9a5a564cd0d455b7`; all eight
  record a modified working tree because the submission cleanup and stop
  log were not yet committed.
- The PC executable SHA-256 is
  `6ab46eeab7fc7e7565be6aece4c7057c5b96fff3eed8563b8d8feadddeea5cdc`
  in all four PC runs. The board reports a 240 MHz CPU and the firmware
  build timestamp Dec 26 2026 13:22:57. The raw executable and firmware
  binary are not in the archive, so their relationship to the recorded
  source cannot be independently established by the logs.

These checks establish consistency of the recorded simulation events,
not independent verification of physical elevator mechanics or all internal
states. The user also reported that all 14 automated regression tests
passed in 29.804 seconds on this submission revision.

## Passenger service results

All times in this table are simulated seconds.

| Building | PC AWT | ESP32 AWT | PC AJT | ESP32 AJT | PC duration | ESP32 duration |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Tower | 33.0213 | 33.1038 | 50.1554 | 50.1610 | 404.25 | 404.30 |
| High-rise | 25.5691 | 25.5691 | 52.4144 | 52.4144 | 669.35 | 669.35 |
| Residential (mixed) | 247.5121 | 247.5121 | 281.7972 | 281.7972 | 1,090.10 | 1,090.10 |
| Residential (down-peak) | 65.7487 | 65.7487 | 91.0492 | 91.0492 | 1,876.65 | 1,876.65 |

Across the 367 passengers, the pooled AWT is 107.7984 s on PC and
107.8031 s on ESP32; pooled AJT is 135.8610 s and 135.8613 s,
respectively. These pooled values weight the busier cases more heavily.
The residential mixed case has high waiting times on both platforms (maximum
771.04 s and p95 644.05 s). It needs about 490 additional simulated
seconds after generation stops to finish service. This is a modeled
transport bottleneck, not a sign that the ESP32 cannot compute decisions
quickly enough. The diagnostic samples reach 52 assigned waiting
passengers in its single car.

### PC and ESP32 agreement

| Building | Assignment / floor mismatches | Pickup / dropoff events differing by >1 ms | Max event time difference (s) | Event and stop CSVs identical |
| --- | ---: | ---: | ---: | --- |
| Tower | 0 | 3 / 3 | 9.4623 | No |
| High-rise | 0 | 0 / 0 | 0 | Yes |
| Residential (mixed) | 0 | 0 / 0 | 0 | Yes |
| Residential (down-peak) | 0 | 0 / 0 | 0 | Yes |

The high-rise and both residential cases also have byte-identical diagnostics
and policy statistics. Benchmark averages differ only by small numerical
rounding effects. The policy statistics match between PC and ESP32 in
all four cases.

In the tower, elevator E2 reverses the order of two consecutive pickups.
On PC, passenger R00000018 at floor 16 is picked up at 333.350 s, followed
by R00000019 at floor 17 at 341.962 s. On ESP32 they are picked up in the
opposite order, at 334.183 s and 342.812 s respectively (R19, then R18).
Both platforms subsequently visit floors 12 and 10 for their dropoffs.
The later passenger R00000021 is delayed by 0.05 s on ESP32.

The same two-passenger discrepancy occurred in the previous tests of
Adaptive, NN Adaptive and NN Traffic. Here it occurs when all routing
decisions are insertion decisions, before any soft-age LOOK preference
can be involved. The strict comparison of floating-point insertion-route
costs remains a plausible explanation, but the logs do not record those
costs. We cannot establish the cause from the available data.

The reproducible difference changes tower AWT by 0.08254 s (0.25%) and
AJT by 0.00556 s (0.011%). It does not change the assigned car or the
destination of any passenger. There is no exact event-level equivalence
claim for this case.

## Policy behavior

| Building | Insertion decisions | LOOK decisions | Soft-age comparisons | Soft-age switches |
| --- | ---: | ---: | ---: | ---: |
| Tower | 38 | 0 | 0 | 0 |
| High-rise | 178 | 0 | 0 | 0 |
| Residential (mixed) | 7 | 74 | 1 | 0 |
| Residential (down-peak) | 59 | 79 | 20 | 5 |

The counts match on both platforms. The two multi-car workloads have queues
small enough that the heuristic consistently chooses bounded insertion. The
single-car mixed workload spends most of the time using LOOK. It evaluates
one eligible soft-age alternative, but does not choose it.

The targeted fourth comparison reproduces final PC benchmark session_90:
residential down-peak, rate 0.08, 1,800 generation seconds and seed 66.
The PC reference again serves 123 requests and records 59 insertion
decisions, 79 LOOK decisions, 20 soft-age comparisons and five soft-age
switches. The physical ESP32 records exactly the same counts and produces
byte-identical request, event, stop, diagnostic and policy-statistic CSV/JSON
files. This confirms that the age bonus actually selects a different
direction on the board, rather than merely verifying the insertion and
ordinary LOOK branches of the shared controller. The mixed residential
case reached six onboard passengers and a sampled assigned-waiting peak of
52; the targeted down-peak case also reached six onboard, with a sampled
assigned-waiting peak of 10.

To reproduce the targeted check from the repository root:

```cmd
research\run_esp32_benchmark.bat 192.168.1.222 --algorithms alg_soft_age_adaptive --config research/buildings/residential_single.json --duration 1800 --rate 0.08 --seed 66 --traffic-pattern down_peak
```

## Computation time and heap

The instrumentation times core operations on the ESP32 itself. These
durations are real elapsed times, unlike the simulated service metrics above.

| Building | Mean assignment (µs) | Max assignment (µs) | Non-empty plans / all plans | Mean non-empty plan (ms) | Max non-empty plan (ms) | Total measured core time (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Tower | 159.7 | 218 | 38 / 46 | 3.744 | 20.790 | 151.643 |
| High-rise | 154.0 | 260 | 178 / 201 | 2.438 | 37.943 | 487.341 |
| Residential (mixed) | 137.2 | 201 | 81 / 82 | 0.547 | 12.435 | 74.733 |
| Residential (down-peak) | 133.6 | 240 | 138 / 139 | 2.135 | 16.131 | 329.502 |

The total sums assignment, all plans, boarding, state and completion
operations without double-counting the non-empty plan subset. JSON and
network handling are not included. In this data, LOOK-dominated routing
takes less time per non-empty plan than insertion-dominated routing. These
measurements cover the four workload traces rather than the worst possible
queue or route.

| Building | Free heap start (B) | Free heap end (B) | Minimum sampled free (B) | Maximum sampled drop from start (B) |
| --- | ---: | ---: | ---: | ---: |
| Tower | 254,704 | 254,080 | 253,560 | 1,144 |
| High-rise | 252,328 | 250,160 | 249,532 | 2,796 |
| Residential (mixed) | 255,348 | 252,284 | 251,164 | 4,184 |
| Residential (down-peak) | 255,384 | 254,320 | 251,652 | 3,732 |

The reported heap capacity is 364,624 bytes. Minimum sampled free heap
across the four runs is 249,532 bytes (243.7 KiB). The lowest reported
boot-lifetime free-heap watermark is 244,952 bytes (239.2 KiB). Sampled heap
includes the rest of the running firmware and networking stack; the low
watermark may include activity outside the profiling window. The modest
reductions in available heap during these short runs do not establish
whether memory is leaked. No allocation failures or communication errors
were reported in the completed runs.

## Wi-Fi and wall-clock performance

| Building | RPC calls | Total RPC (ms) | Weighted mean RPC (ms) | Max RPC (ms) | Mean ping before / after (ms) | PC / ESP32 process wall time (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Tower | 336 | 3,028.76 | 9.014 | 40.100 | 6.98 / 6.88 | 3.842 / 4.777 |
| High-rise | 2,185 | 19,396.10 | 8.877 | 44.619 | 6.59 / 6.55 | 12.436 / 23.144 |
| Residential (mixed) | 437 | 3,861.33 | 8.836 | 48.272 | 6.61 / 7.02 | 4.312 / 6.128 |
| Residential (down-peak) | 748 | 6,675.94 | 8.925 | 25.763 | 6.67 / 6.83 | 8.197 / 11.279 |

RPC timing includes both ends of the transport and the operation.
The weighted mean divides total recorded round-trip time by the number
of calls. Ping means are based on 20 application-level TCP/JSON pings
before and after each profile. The recorded RSSI values are -63, -65,
-67 and -65 dBm for the four runs.

Including process startup and shutdown, each headless ESP32 simulation
still advances faster than real time: approximately 85, 29, 178 and 166
simulated seconds per wall-clock second. Even the five-car comparison
completes well within its modeled service duration. This is evidence
that the physical controller is practical for the tested simulation
workloads, not a guarantee of a maximum latency or a 50 ms deadline
for every combined simulation step.

## Conclusion

All four selected-controller comparisons completed on the physical board.
The board made valid assignments and served every request within the
configured service and capacity constraints. The high-rise and both residential workloads
produced identical event and stop records on both platforms, despite
substantially different simulated traffic and service demands. The
remaining reproducible tower route-order difference has negligible impact
on aggregate journey time, and is explicitly retained in the results.

The functional ESP32 requirement is satisfied for the simulated workloads
tested here. The targeted run also confirms five actual soft-age switches
on the board, matching the PC reference. Further work could instrument
insertion candidate costs to investigate the observed platform discrepancy
and test long-running resource and network behavior. No physical elevator controller certification,
energy, temperature or real-world traffic measurement is implied.

The comparisons were executed by the project developer. This report was
prepared by analyzing the supplied results; no new simulations, firmware
uploads or test execution were performed during the analysis.

The [complexity analysis](../algorithms/Complexity_Analysis.md) derives the
selected controller’s computational and auxiliary memory bounds. The measured
operation times and heap values here are workload-specific observations.
