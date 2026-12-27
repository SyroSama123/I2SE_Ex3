# Final PC benchmark

The exploratory experiments have compared classical, adaptive, learned,
standby and age-aware allocation methods. The final benchmark is meant
to compare the most relevant representatives of those approaches under
a broader, fixed set of workloads, without tuning the controllers on
the evaluation results.

At the time of this study, the allocation and elevator-motion logic was kept unchanged.
The existing native executable is used, the regular simulator runs
through the same PC transport, and every comparison feeds the same
requests to its ten independent simulation states.

## Algorithms

| Algorithm | Role in the experiment |
|---|---|
| `alg_1` | Original FIFO-style baseline |
| `alg_look` | Classical directional baseline |
| `alg_standby_look` | Directional routing with standby positioning |
| `alg_hybrid_insertion` | Fixed hybrid insertion policy |
| `alg_hybrid_look` | Fixed hybrid LOOK policy |
| `alg_adaptive` | Rule-based selector between insertion and LOOK |
| `alg_nn_adaptive` | First neural selector |
| `alg_nn_traffic` | Traffic-aware neural selector |
| `alg_soft_age_adaptive` | Adaptive routing with soft age-based direction selection |
| `alg_soft_age_look` | Hybrid LOOK with soft age-based direction selection |

The fixed hybrid policies are included to help interpret the adaptive
and learned policies. The original baseline measures improvement over
the starting implementation. LOOK and standby LOOK represent classical
directional and standby approaches. Both learned models and both soft
age variants remain in the comparison. Hard age priority, linear,
nearest, SCAN and other previously evaluated modes are still available,
but are not included in this ten-algorithm final suite. In particular,
the hard-age modes have already shown substantially worse results
in two paired experiments. This is a selected final comparison, not an
exhaustive retest of all available modes.

## Buildings

All ten existing building configurations in `research/buildings/` are
included. The `tower` fixture is the original default building, so it
is not counted twice.

| Configuration | Description |
|---|---|
| `tower` | Original office tower |
| `compact` | Compact office |
| `zoned` | Zoned office |
| `terraced` | Terraced mixed-use building with sparse floors |
| `residential_single` | Slow single-car residential building |
| `hotel_twin` | Two cars with distinct capacities and speeds |
| `hospital_three` | Three cars, partial service and longer handling |
| `office_four` | Four full-service cars with varied parameters |
| `highrise_zoned` | Zoned high-rise with local and express cars |
| `split_level_sparse` | Nonconsecutive floors and overlapping service zones |

These are synthetic configurations. Several have previously been used
for experiments, and some were part of the learning workflow. Fresh
request seeds avoid replaying earlier traffic, but the entire final
building set is not an unseen-building holdout.

## Traffic patterns

The generator supports four origin-destination distributions, selected
by `--traffic-pattern`. All of them use exponentially distributed
interarrival times at the supplied constant rate (requests per
simulated second); only the distribution of origin-destination pairs
changes.

| Pattern | Origin-destination distribution |
|---|---|
| `mixed` | The existing alternating 120-second phases: fivefold weighting of lobby departures, then all lobby-related trips, then lobby arrivals. |
| `uniform` | Equal weight for every feasible ordered origin-destination pair. |
| `up_peak` | Expected 80% of trips originate at the lobby; the remaining 20% originate elsewhere. |
| `down_peak` | Expected 80% of trips terminate at the lobby; the remaining 20% terminate elsewhere. |

The names up-peak and down-peak refer to lobby departure and arrival
traffic, not necessarily increasing/decreasing floor numbers (there
may be levels below the lobby). The peak percentages are expected
shares, not exact quotas. Within each of the two classes, feasible
ordered pairs are sampled uniformly. If only one class is available,
the generator samples all feasible pairs uniformly. When a lobby is
not specified, the peak modes use the lowest building floor; the mixed
mode retains the previous default of floor 0. The default generator
remains `mixed`, with the same RNG calls and weights as the previous
implementation. The new weights are computed once at initialization.

No request requires a transfer between cars. Only ordered pairs that
at least one elevator can serve directly are generated. Each mode uses
one random draw for the pair selection, followed by one for the next
arrival interval. With the same rate and seed, the arrival timestamps
are therefore aligned across buildings and patterns, although the
origin-destination pairs can differ. Do not interpret the scenarios
as independent arrival-time replications. These patterns are controlled
synthetic workloads, not models fitted to measured building traffic.

## Default experimental design

Each comparison uses 1,800 seconds of simulated request generation,
then drains every passenger. The three fresh seeds are 64, 65 and 66.

| Pattern | Rate (requests/s) | Expected requests per 30 minutes |
|---|---:|---:|
| Mixed | 0.04 | 72 |
| Mixed | 0.08 | 144 |
| Mixed | 0.18 | 324 |
| Uniform | 0.08 | 144 |
| Up-peak | 0.08 | 144 |
| Down-peak | 0.08 | 144 |

This controls workload size while comparing traffic patterns at the
middle rate, and compares the effect of rate using the original mixed
pattern. It is not a full factorial design: it does not establish
how the peak patterns behave at the other rates. The optional full
grid crosses all four patterns with all three rates.

The default design has 10 buildings × 6 scenarios × 3 seeds = 180
comparison sessions, or 1,800 individual simulations. The full grid
has 360 comparison sessions, or 3,600 individual simulations. The
same absolute demand rate may be light in one building and overload
another; it is not normalized by the number, speeds or capacities of
the elevators. Retain overloaded runs as long as they complete.

## Running the benchmark

From the project root in Windows CMD, with the native allocator
already built:

```cmd
research\run_final_benchmark.bat
```

Build the native allocator from the intended source if it is missing or
outdated. Install the regular Python requirements as described in the
[project README](../../README.md#installation). The runner requires the
parallel limit to be at least ten.

This suite can take several hours and produce large diagnostic files.
It runs one ten-algorithm comparison at a time. To begin with a
smaller subset and continue with the full command later:

```cmd
research\run_final_benchmark.bat --buildings tower --seeds 64
```

The smaller run contains six comparisons. It writes to the same
study directory so its completed sessions are reused by the full
command. An alternative is to run one building at a time with
`--buildings BUILDING`.

To see the number of selected workloads without running simulations:

```cmd
research\run_final_benchmark.bat --plan-only
```

To choose particular rates and patterns, pass them explicitly
(space-separated arguments). This selects the cross product of those
lists:

```cmd
research\run_final_benchmark.bat --buildings tower highrise_zoned --seeds 64 --rates 0.08 0.18 --patterns up_peak down_peak
```

The optional complete grid is:

```cmd
research\run_final_benchmark.bat --full-grid
```

On Linux, the corresponding command is
`python3 -m research.final_benchmark` with the same arguments.

An individual comparison can also be run through the normal CLI
without the study runner:

```cmd
py main.py alg_look alg_adaptive alg_nn_traffic --config research/buildings/tower.json --headless 1800 --rate 0.08 --seed 64 --traffic-pattern up_peak
```

The pattern option works in ordinary GUI, PC headless and ESP32
sessions; the request generator remains on the PC. The final study
runner itself is PC-only.

## Session storage and resuming

By default the runner writes to `sessions/final_benchmark/`.
Each comparison retains the existing `session_x` structure and
normal request, event, diagnostic and benchmark files. The session
metadata additionally records the traffic pattern and the SHA-256
of the local native executable. This improves reproducibility over
source hashes alone, although the executable hash does not establish
that it was compiled from those sources. Build from the intended
sources before starting the study.

The root also contains:

- `study_manifest.json`: the frozen algorithm list, simulation duration,
  generator/simulator/allocator source hashes, native executable hash,
  building hashes and default scenario definitions.
- `study_index.json`: the completed comparisons, their workload
  identifiers and their session folder names.

Restart the same command to skip compatible completed sessions. An
interrupted or incomplete session remains on disk and is not counted;
its scenario is rerun in a new uniquely numbered folder. The runner
checks completed metadata and the combined/per-algorithm reports and
expected files before skipping. It refuses to mix different source,
native executable or building hashes in the same study directory.
Use `--output sessions/final_benchmark_other` for a different build.
Do not run multiple study runners simultaneously against the same
output directory or modify sources/executables while a batch is active.

Once complete, archive the entire `sessions/final_benchmark` folder,
including the manifest and index. Incomplete folders are not part of
the final result and can be identified from the index.

## Evaluation

Compare mean waiting time, mean journey time, riding time, p95 and
maximum waiting time, the number of waits exceeding 300 and 600
seconds, and the total duration with draining. Use exact passenger
events for aggregate counts. Do not interpret simulated duration as
native allocator CPU time; physical ESP32 evaluations are reported separately.

Report the means within each building/rate/pattern group, pairing
algorithms by seed. Summarize mixed traffic separately from the
middle-rate traffic-pattern experiment, rather than treating the
unbalanced default grid as a full factorial design. Use both mean
and tail measurements, and check service completion before ranking
the algorithms. Three seeds per group support descriptive comparisons,
but do not establish statistical significance or a universal winner.

The learned model weights and every allocation policy were frozen for
the final experiment. The study was subsequently completed: see
[Final Benchmark Results](Final_Benchmark_Results.md) and the
[selected-controller ESP32 validation](Soft_Age_ESP32_Validation.md).
