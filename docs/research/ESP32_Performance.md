# ESP32 performance evaluation

The PC experiments measure how well the allocation algorithm serves
passengers. The embedded evaluation asks three additional questions:
how expensive are its decisions on an ESP32-S3, how much memory is
available while it runs, and does it produce the same passenger
events as the native PC implementation?

The elevator controller remains the same shared C++ core. The profiling
implementation adds optional instrumentation to the ESP32 transport adapter and
the headless simulator. It does not change the allocator, model weights,
building physics, request distribution or routing policies.

## Upload the instrumented firmware

Open the `esp32` folder in PlatformIO with the existing Wi-Fi
credentials file in `esp32/include/wifi_credentials.h`. If needed, copy
the example file and fill it in locally. Do not commit credentials.
From Windows CMD:

```cmd
cd esp32
pio run --target upload
pio device monitor
```

If `pio` is not on PATH, run the PlatformIO tasks in VS Code, or invoke
the full executable path that is installed on your computer. Read the
board's actual IP address in the serial monitor. Leave the board powered
and connected to the same reachable Wi-Fi network as the PC.

Build the PC allocator from the intended shared C++ source if it is missing
or stale, and upload matching instrumented firmware. Profiling-only changes
to the ESP32 adapter do not require recompiling an otherwise current native
allocator. Follow [ESP32 setup](../ESP32_Setup.md) for full terminal instructions.

## Start with a short paired comparison

From the project root, using the board IP shown in the serial monitor:

```cmd
research\run_esp32_benchmark.bat 192.168.1.222 --algorithms alg_adaptive
```

Replace the IP if it has changed. This runs the same workload once on
the PC and once on the ESP32. The results are saved in a new numbered
folder under `sessions/esp32_benchmark/`. Both runs must complete
before their comparison is recorded.

For the default six-algorithm embedded comparison:

```cmd
research\run_esp32_benchmark.bat 192.168.1.222
```

The defaults are:

- `alg_look`, `alg_hybrid_look`, `alg_adaptive`, `alg_nn_adaptive`,
  `alg_nn_traffic` and `alg_soft_age_look`.
- Original tower configuration.
- Mixed traffic at 0.08 requests per simulated second.
- Seed 67, 300 simulated seconds of request generation, then drain.
- One PC reference and one ESP32 run per algorithm: 12 simulations.
  A single board serves only one session at a time.

All registered algorithms can be selected explicitly. For example,
compare adaptive and the traffic-aware network with a heavier workload:

```cmd
research\run_esp32_benchmark.bat 192.168.1.222 --algorithms alg_adaptive alg_nn_traffic --config research/buildings/highrise_zoned.json --rate 0.18 --duration 600 --seed 68 --traffic-pattern up_peak
```

The short default is a first physical-board experiment, not a full
stress test. Increase demand, duration and building diversity after
examining these results. The same rate in different buildings does
not imply the same relative load.

The paired runner creates a new study folder for each invocation.
Interrupted or failed runs are kept; re-running starts a new study.
It does not mark a partial comparison as completed.

## Profile a single session

The normal CLI can also profile an ESP32 without a PC reference:

```cmd
py main.py alg_adaptive --esp32 192.168.1.222 --profile-esp32 --headless 300 --rate 0.08 --seed 67
```

The optional flag requires a headless ESP32 session. The board must
run the new firmware; the old firmware will report an unknown operation.
Ordinary PC and ESP32 simulations do not enable the profiler.

The firmware adds the RPC operations `ping`, `profile_start` and
`profile_finish`. The first is a lightweight reply, the second resets and
starts fixed-size per-connection statistics, and the third stops
collection and returns the measurements. Profiling starts after
configuration and ends before the connection is closed.

## What is measured?

### ESP32 allocator execution time

The firmware uses the monotonic microsecond clock to time calls to
the shared `Core`, rather than measuring the entire TCP exchange.
The operations are assignment, planning, boarding, state update
and completion. For each, it records the number of calls, total
elapsed microseconds, mean, minimum and maximum. An additional
`nonempty_plan` subset distinguishes plans that actually return a
route from idle planning calls; do not add it to the total `plan`
count or time. `complete` counts individual core completion calls
rather than RPC batches.

The timed region includes the Core call and its returned value,
and excludes JSON reply construction and Wi-Fi transmission.
It includes timer/wrapper overhead, task scheduling/preemption
and, for nonempty planning, the route emptiness check. It measures
elapsed on-board latency, not pure CPU cycle count or a hard
real-time deadline guarantee. Very short operations may round
to zero microseconds at the available resolution. The counters
use fixed storage and do not keep every sample in ESP32 RAM.

### Memory

The free-heap measurements include heap capacity, free bytes at
profile start and finish, the minimum sampled free bytes, the
maximum sampled drop from the start value and the number of samples.
Sampling occurs at profile boundaries and while each normal RPC
response has been serialized and its input/reply buffers are live.

The measured heap includes the allocator state, firmware, Wi-Fi,
JSON objects and other allocations. The difference from the start
value is not the isolated allocation algorithm's memory footprint.
Short-lived allocations between observations may not be captured.
Lifetime minimum free heap readings at the start and finish are
also recorded; these are boot-level watermarks, not session-local
statistics. Rebooting before a controlled independent run can make
the lifetime watermark more interpretable. The profiling code and
reply also consume some memory.

### Communication

The PC records per-operation round-trip call counts, total, mean,
minimum and maximum in milliseconds. These timings include the
host's request serialization, device parsing, execution, reply
serialization, TCP/Wi-Fi and scheduling, but exclude host parsing of
the final response. They are application-level RPC latency, not
one-way propagation time. The run also records 20 lightweight ping
RPCs before and after the measured session; the ping reports include
median, p95, minimum, maximum and the individual samples. Ping timing
includes reading and parsing the small reply.

The firmware identifies the selected algorithm, CPU frequency,
firmware compile-date/time label and final Wi-Fi RSSI. The label
is useful for distinguishing builds, but is not a binary hash.
The PC metadata hashes the local native executable and source
files; this does not independently verify which exact sources were
flashed to the ESP32. Keep the firmware upload, compiler configuration
and board unchanged throughout a comparison.

The measured elapsed wall duration is separate from simulated
generation time and drain time. It is affected by profiling,
logging and the simulator's network and local RPC overhead.
A faster desktop run does not directly imply better allocator
CPU time, and simulated request rate is not a measured sustainable
network/CPU request throughput.

## Comparing PC and ESP32 behavior

The paired runner requires identical CSV request streams and
compatible effective configurations, then checks that all requests
have exactly one assignment, pickup and dropoff, in order, with
a compatible car, correct floors and occupancy within capacity.

The comparison records:

- Number of mismatched elevator or floor selections for each event kind.
- Number of event timestamps differing by more than 0.001 simulated seconds.
- Maximum absolute timestamp difference and per-car service-order equality.
- Exact output CSV equality and, where available, policy statistics equality.
- AWT, ride time, AJT, maximum wait, p95 and completion duration on both
  platforms, with their numerical differences.

The small timestamp tolerance accommodates representation differences;
it is far smaller than the simulator's normal 0.05-second step.
The two platforms use the same request generator and elevator model,
but may differ in floating-point representation, compiler evaluation,
RPC optimizations or tie handling. The result reports differences
rather than discarding them or assuming equivalence. A match for one
seed and configuration is not a proof of equivalence for all inputs.

## Results

A profiled ESP32 session writes `esp32_profile.json` alongside the
normal benchmark, metadata, requests and allocation event logs.
The file contains:

- `firmware.core_timing`: microsecond timings for each core operation.
- `firmware.heap`: heap measurements in bytes.
- `firmware.nonempty_plans` and `successful_assignments`.
- `host_rpc`: per-operation RPC timings in milliseconds.
- `ping_before` and `ping_after`: lightweight RTT measurements.
- `measured_wall_duration_s`: elapsed host time during collection.

The paired runner writes a `comparison.json` in each new study
folder, including the event-consistency results and profile for
every completed pair. It keeps the ordinary underlying PC and
ESP32 session folders for verification.

Archive that study folder after running the experiment. The final
PC benchmark remains separate at `sessions/final_benchmark/`.
Since its manifest freezes source and firmware-related source hashes,
use a consistent snapshot and compiled executable throughout each study.
This document records the profiling protocol; the completed physical-board
measurements are linked below.

## Completed comparisons

See [ESP32_Benchmark_Results.md](ESP32_Benchmark_Results.md) for the earlier
six-controller comparison and [Soft_Age_ESP32_Validation.md](Soft_Age_ESP32_Validation.md)
for the later four-workload validation of the selected controller.
