# ESP32 benchmark results

26 December 2026

## Objective

The purpose of this experiment was to check whether the shared C++ allocation algorithms can run on the ESP32-S3-Zero and whether their behaviour agrees with the native PC allocator. Computation time, communication latency and free heap were measured separately. This is a hardware feasibility experiment, rather than a new comparison across all buildings and traffic patterns.

## Experimental setup

The PC ran the Python simulator and request generator in both cases. Allocation decisions were made by the native C++ executable in the PC runs and by the ESP32 over Wi-Fi in the hardware runs. Both use the same allocation core.

| Parameter | Value |
|---|---|
| Building | Ariel Tower (`tower`) |
| Floors | -2 through 20 (23 floors) |
| Elevators | 2; both serve the entire building |
| E1 | 13 people, 1000 kg, 0.8 floors/s, 0.3 floors/s²; initial floor 0 |
| E2 | 20 people, 1600 kg, 1.2 floors/s, 0.4 floors/s²; initial floor 10 |
| Traffic | Mixed |
| Arrival rate | 0.08 requests/s |
| Generation duration | 300 simulated seconds, followed by draining the queue |
| Seed | 67 |
| Actual requests | 21 |
| ESP32 CPU frequency | 240 MHz |
| Firmware build reported by board | Dec 26 2026 13:22:57 |

The supplied `session_1.zip` contains a smoke comparison using `alg_adaptive`. The supplied `session_2.zip` contains six PC/ESP32 pairs. The same input CSV is byte-identical across all 14 runs. Consequently, the smoke comparison is a repeat, not an independent traffic sample.

The metadata marks every run complete. All recorded source hashes agree with the profiling project snapshot. Every PC run records the same native executable hash (prefix `c08dc119fb4c`). Every run records Git revision `0fe45fb3761394f0fa1d1d0f184c8bf0291813ed` with a dirty working tree. This identifies the recorded source, but does not independently verify the binary flashed onto the board.

## Passenger service results

AWT is the mean interval between request generation and pickup. AJT is the mean interval between request generation and drop-off. All times below are simulated seconds.

| Algorithm | PC AWT | ESP32 AWT | PC AJT | ESP32 AJT |
|---|---:|---:|---:|---:|
| `alg_look` | 45.6996 | 45.6996 | 67.7279 | 67.7279 |
| `alg_hybrid_look` | 33.9625 | 33.9625 | 52.3446 | 52.3446 |
| `alg_adaptive` | 33.0213 | 33.1038 | 50.1554 | 50.1610 |
| `alg_nn_adaptive` | 33.0213 | 33.1038 | 50.1554 | 50.1610 |
| `alg_nn_traffic` | 33.0213 | 33.1038 | 50.1554 | 50.1610 |
| `alg_soft_age_look` | 33.6398 | 33.6398 | 50.8747 | 50.8747 |

Each of the 14 runs contains one assignment, pickup and drop-off per passenger, with correct source and destination floors and no passenger-count capacity violation in the recorded events. All passengers arrived, and both cars were empty at completion. Mean waiting and riding times recomputed from the request and output CSVs agree with the benchmark files within 1 microsecond. The event logs alone do not establish compliance with passenger-weight limits; the same applies to unobserved intermediate states.

### Agreement between PC and ESP32

The comparison uses a 0.001 s absolute tolerance on event timestamps. Elevator identifiers, served floors and each car's pickup/drop-off order are also compared. A matching average does not imply matching individual journeys.

| Algorithm | Elevator/floor mismatches | Pickup timestamps outside tolerance | Drop-off timestamps outside tolerance | Per-car service order equal? | Maximum event-time difference (s) |
|---|---:|---:|---:|---|---:|
| LOOK | 0 | 0 | 0 | Yes | 0 |
| Hybrid LOOK | 0 | 0 | 0 | Yes | 0 |
| Adaptive | 0 | 3 | 3 | No | 9.4623 |
| NN Adaptive | 0 | 3 | 3 | No | 9.4623 |
| NN Traffic | 0 | 3 | 3 | No | 9.4623 |
| Soft Age LOOK | 0 | 0 | 0 | Yes | 0 |

For LOOK, Hybrid LOOK and Soft Age LOOK, the output CSVs are byte-identical between platforms. The small differences (approximately 1.37e-9 s) in their reported AWT and AJT occur in metric aggregation rather than differences in the event logs.

For the three adaptive algorithms, assignment timestamps and elevator selections agree, but the pickup order of R00000018 and R00000019 in elevator E2 changes. R00000018 travels from floor 16 to floor 10; R00000019 travels from floor 17 to floor 12.

| Passenger | Event | PC time (s) | ESP32 time (s) |
|---|---|---:|---:|
| R00000018 | Pickup | 333.3500 | 342.8123 |
| R00000019 | Pickup | 341.9623 | 334.1833 |
| R00000019 | Drop-off | 354.2167 | 354.2333 |
| R00000018 | Drop-off | 363.7221 | 363.7721 |
| R00000021 | Pickup | 378.5167 | 378.5667 |
| R00000021 | Drop-off | 401.2500 | 401.3000 |

The average wait increases by 0.08254 s (about 0.25%) and the average journey by 0.00556 s (about 0.011%). These small aggregate differences should not obscure the individual pickup deviation of over 9 s. The smoke run produces exactly the same respective PC and ESP32 event logs as the later adaptive comparison, so the difference reproduces in this experiment. Within each platform, the three adaptive algorithms have identical event logs.

The policy statistics agree between platforms for every algorithm that reports them. In the main batch, Hybrid LOOK and Soft Age LOOK make 40 LOOK decisions each, while Adaptive and NN Adaptive make 38 insertion decisions each. NN Traffic makes 37 insertion decisions and one LOOK decision (one recorded override). The override does not change the resulting event log in this workload.

A plausible explanation for the adaptive discrepancy is a near-tie in insertion-route costs. The implementation in `allocation_algorithm/native/hybrid.h` compares candidate costs using the strict condition `cost < best_cost`. Small differences in floating-point calculations between the native and embedded builds could therefore select different candidates. The current logs do not contain candidate costs, so this explanation is not established. Further investigation should record candidate routes, their costs and the common input state at the first divergent decision; any change to tie-breaking should be made consistently in the shared C++ code.

## Computation time on the ESP32

The firmware measures allocator operation time in microseconds. Unlike simulated waiting and journey times, these are real elapsed durations on the board. The non-empty plan statistic excludes plan calls that do not return a non-empty plan, and is a subset of all plan calls.

| Algorithm | Mean assignment (µs) | Max assignment (µs) | Non-empty plans / all plans | Mean non-empty plan (ms) | Max non-empty plan (ms) | Total measured core time (ms) |
|---|---:|---:|---:|---:|---:|---:|
| LOOK | 74.9 | 122 | 37 / 44 | 0.147 | 0.201 | 13.214 |
| Hybrid LOOK | 180.9 | 246 | 40 / 47 | 0.117 | 0.136 | 15.078 |
| Adaptive | 174.5 | 229 | 38 / 46 | 4.384 | 24.687 | 176.600 |
| NN Adaptive | 171.6 | 248 | 38 / 46 | 4.524 | 24.151 | 181.980 |
| NN Traffic | 169.9 | 223 | 38 / 46 | 4.598 | 23.979 | 184.782 |
| Soft Age LOOK | 177.7 | 239 | 40 / 46 | 0.167 | 0.281 | 17.577 |

The total sums assignment, all plans, boarding, state updates and completion. Non-empty plan time is not added again. These timers do not include all firmware work (e.g. JSON handling or network I/O).

Insertion-based planning is much more expensive than LOOK in this experiment. NN Adaptive's mean non-empty plan time is about 3.2% higher than Adaptive's, and NN Traffic's is about 4.9% higher. These are differences between observed whole planning operations, not isolated measurements of neural inference. Insertion occupies nearly all the substantial planning calls for these algorithms in this trace. The experiment does not establish resource bounds for larger queues, or demonstrate that learned policies improve results across workloads.

## Memory

The firmware reports 364,624 bytes of heap capacity. The free-heap measurements include Wi-Fi, TCP and the rest of the running firmware, not just allocator allocations.

| Algorithm | Free at start (B) | Free at end (B) | Minimum sampled free (B) | Maximum sampled reduction from start (B) |
|---|---:|---:|---:|---:|
| LOOK | 254752 | 254120 | 253508 | 1244 |
| Hybrid LOOK | 254756 | 254252 | 251528 | 3228 |
| Adaptive | 254756 | 254132 | 253556 | 1200 |
| NN Adaptive | 254756 | 254140 | 253612 | 1144 |
| NN Traffic | 254752 | 254132 | 253568 | 1184 |
| Soft Age LOOK | 254708 | 254192 | 251392 | 3316 |

The minimum sampled free heap across the main batch is approximately 245.5 KiB. The lowest reported boot-lifetime watermark is 248,812 bytes (243.0 KiB), which may include activity outside an individual measurement window. No allocation failures are recorded in these completed runs. End values are slightly below their starts, but the short measurements cannot establish the presence or absence of memory leaks. The sampled maximum simultaneous recorded passenger counts are only 3 per car, well below the configured capacities; much larger queues and heavier loads still need testing.

## Wi-Fi and real elapsed execution time

The host measures RPC round trips, which include network transfer, request/response handling and the firmware operation. The ping measurements are application-level TCP/JSON round trips, not ICMP latency. Each before/after mean uses 20 pings.

| Algorithm | RPC calls | Total RPC (ms) | Weighted mean RPC (ms) | Mean ping before / after (ms) | RSSI (dBm) | PC / ESP32 process wall time (s) |
|---|---:|---:|---:|---:|---:|---:|
| LOOK | 295 | 2984.06 | 10.115 | 7.14 / 7.42 | -81 | 4.347 / 4.665 |
| Hybrid LOOK | 331 | 3069.31 | 9.273 | 8.21 / 7.28 | -66 | 3.458 / 4.853 |
| Adaptive | 336 | 3305.85 | 9.839 | 7.62 / 7.23 | -65 | 3.638 / 5.165 |
| NN Adaptive | 336 | 3614.86 | 10.758 | 7.19 / 7.15 | -78 | 3.658 / 5.344 |
| NN Traffic | 336 | 3383.40 | 10.070 | 7.24 / 8.10 | -83 | 4.263 / 5.221 |
| Soft Age LOOK | 354 | 3307.08 | 9.342 | 7.87 / 7.21 | -77 | 3.674 / 5.002 |

The weighted mean is total recorded host RPC time divided by total recorded calls, not the unweighted mean of per-operation averages. RPC counts cover the host's recorded profiling interval; firmware counts need not be identical if a call crosses a profiling boundary. Process wall time also contains startup, simulation overhead and profiling setup/cleanup, so it is not a standalone allocator timing. The RSSI varies substantially between runs. The observed timings are therefore representative of this experiment, not a controlled comparison of network performance.

The earlier adaptive smoke run had mean non-empty planning time 4.348 ms (max 23.787 ms), sampled minimum free heap 253,564 bytes and PC/ESP32 process times 4.045/5.061 s. Its measurements are broadly consistent with the repeated workload. It does not add a new seed or new building.

## Conclusions and further work

All six algorithms ran successfully over Wi-Fi on the ESP32-S3-Zero. The available heap and observed operation times indicate that these implementations, including the compact neural network policies, are practical for the tested workload. The adaptive modes had almost identical aggregate results between PC and ESP32, but they do not meet the strict event-level equivalence criterion. No separate inference time, energy use, temperature or maximum sustainable traffic rate was measured.

The broader PC benchmark should run with the current allocation source unchanged, so that its results remain comparable to the previous research. Investigate the repeatable route discrepancy separately and record any changes before rerunning affected comparisons. After that, a hardware stress experiment with different buildings, traffic levels and seeds can measure worst observed operation time, memory demand, network behaviour and longer-term stability. The board should not be left running unattended if its heating is a concern.

The results in this document are derived from the two supplied session archives; no additional simulation or hardware test was run during the analysis.

## Subsequent validation

The selected Soft Age Adaptive controller was later tested using four
workloads; see [Soft_Age_ESP32_Validation.md](Soft_Age_ESP32_Validation.md).
The original six-controller measurements above are retained unchanged.
