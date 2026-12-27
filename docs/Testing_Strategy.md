# Testing strategy

The objective is to establish that all requests are served legally and
completely, compare service quality under identical demand, and verify that
the same online allocator can run on the ESP32. A low AWT alone is not
sufficient if passengers are lost, capacity is exceeded or total journey
time increases.

## Automated regression and integration tests

Build the native executable and run from the repository root:

```cmd
py -m unittest discover -s tests -v
```

| Test file | Coverage |
| --- | --- |
| test_classical.py | Baseline, linear, nearest, SCAN and LOOK comparisons; request lifecycle, benchmark consistency and stop log checks |
| test_advanced.py | ETA, insertion and standby variants; assignment/pickup/dropoff order and aggregate rankings |
| test_hybrid.py | Hybrid, adaptive, neural and soft-age modes on sparse service zones; capacity, lifecycle, policy counters and optimized transport equivalence for the specified adaptive/learned modes |
| test_age_sensitive.py | Hard-age routing, compatible assignment, overload handling, priority behavior and time scaling |
| test_esp32_optimization.py | Normal vs optimized simulator RPC behavior for the baseline, using local allocators |
| test_research.py | Ranking ties |
| test_traffic_research.py | Direct-pipe simulation vs normal simulation, teacher evaluation of future arrivals and overdue waits |

The teacher-specific tests skip if its optional executable is not built.
Build this target before running the full suite if you want teacher coverage:

```cmd
cmake --build allocation_algorithm/native/build --config Release --target traffic_teacher
```

If using the direct g++ build instead:

```cmd
g++ -std=c++17 -O2 research/traffic_teacher.cpp -o allocation_algorithm/native/build/traffic_teacher.exe
```

These tests are run locally by the project developer. The stop-log assertions
and soft-age coverage were added after the final PC experiment. The developer
reported that all 14 tests passed in 29.804 seconds on the submission revision. A local optimized-RPC test is not the
same as executing on a physical ESP32.

## Benchmark protocol

For every pairwise or multi-algorithm comparison:

- Use the same building, arrival rate, pattern, random seed and generation
  duration, with all algorithms receiving exactly the same request CSV.
- Drain before finalizing results. Check that generated, assigned,
  picked-up and dropped-off request counts agree, that each passenger has
  one event of each kind, and that the timestamps are in order.
- Check that the same assigned car handles both pickup and dropoff, all
  actual stops belong to the appropriate served floors, and reconstructed
  occupancy stays within effective capacity.
- Recompute total journey time, AWT, AJT, riding time, maximum wait and
  nearest-rank p95 from the passenger records and compare with the reports.
- Record the effective configuration, workload, platform and source version.

The experiment scripts are archived under [research/](../research/README.md).
The completed final PC benchmark used ten buildings, six workload conditions,
three fresh seeds and ten algorithms (180 comparisons, 1,800 simulations).
[Final_Benchmark_Results.md](research/Final_Benchmark_Results.md) records the
analysis of 291,700 completed journeys and the validation of the input/output
files. Earlier study results remain separate.

## Physical ESP32 acceptance

The earlier six-controller comparison is documented in
[ESP32_Benchmark_Results.md](research/ESP32_Benchmark_Results.md). It showed
functional communication and service completion in a small workload, with
three byte-identical PC/board event logs and small service-order discrepancies
for the three adaptive/learned variants. The selected Soft Age Adaptive controller was subsequently tested in
the four workloads below. See the
[validation report](research/Soft_Age_ESP32_Validation.md) for the results.

Use the instrumented firmware, replace the IP with the one reported by
the board, and run from the project root:

```cmd
research\run_esp32_benchmark.bat 192.168.1.222 --algorithms alg_soft_age_adaptive
```

This runs the same 300-second simulated tower workload at 0.08 requests/s
with seed 67 on the PC and then on the ESP32. The runner compares the two
completed sessions and records operation timing, free heap, RPC timing,
event differences, and aggregate metrics under `sessions/esp32_benchmark/`.

If the first run finishes successfully, test a zoned building under heavier,
lobby-dominated traffic:

```cmd
research\run_esp32_benchmark.bat 192.168.1.222 --algorithms alg_soft_age_adaptive --config research/buildings/highrise_zoned.json --duration 600 --rate 0.18 --seed 68 --traffic-pattern up_peak
```

Also exercise the single-car workload, where directional policies were
particularly competitive:

```cmd
research\run_esp32_benchmark.bat 192.168.1.222 --algorithms alg_soft_age_adaptive --config research/buildings/residential_single.json --duration 600 --rate 0.18 --seed 69
```

The targeted down-peak workload reproduces a PC benchmark case known to
exercise the soft-age bonus. It directly checks whether the ESP32 chooses
the alternative direction:

```cmd
research\run_esp32_benchmark.bat 192.168.1.222 --algorithms alg_soft_age_adaptive --config research/buildings/residential_single.json --duration 1800 --rate 0.08 --seed 66 --traffic-pattern down_peak
```

Acceptance requires every request to complete on a compatible car without
capacity violations, communication failures or allocator errors. Compare
events and policy counters across platforms; record and investigate any
differences rather than silently declaring the runs identical. Check
observed maximum computation and RPC times, free-heap minima, and whether
actual elapsed time is suitable for real-time use in the tested workloads.
There is not yet a measured hard realtime or worst-case resource guarantee.

## Manual checks

Use a single GUI and a parallel GUI session. Confirm that cars move and doors
open at the expected floors, waiting markers and capacity displays update,
request generation stops in all comparison windows, and each simulation drains.
Check synchronized speed, pause, anti-aliasing and shading controls and
independent cameras. Compare the GUI AWT with the final benchmark. Try a
sparse-floor building and validate that no elevator stops outside its service
zone.

The four physical-board comparisons all completed (367 passengers per
platform). All passenger events, stop logs, occupancy checks and measured
metrics were validated from the supplied files. Three comparisons match
exactly at the event level; the tower has the documented route-order
discrepancy. The targeted down-peak run records five soft-age direction
switches on each platform, closing that particular hardware coverage gap.

The manual GUI checklist above remains useful for presentation and
regression verification; its latest full run has not been separately
recorded.
