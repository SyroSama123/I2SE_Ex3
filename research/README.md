# Research and reproducibility

Start with the [research process](../docs/research/Research_Process.md) for
a chronological explanation of the experiments, their motivation, results,
and the choice of the final algorithm. This guide indexes the detailed
reports and gives the commands for reproducing the experiments. See the
[algorithm complexity analysis](../docs/algorithms/Complexity_Analysis.md)
for theoretical computational costs, distinct from measured journey times.

## Contents

- [Research process](../docs/research/Research_Process.md)
- [Research reports](#research-reports)
- [Experiment launchers](#experiment-launchers)
- [Reproducible experiments](#reproducible-experiments)
- [Adaptive and machine learning research](#adaptive-and-machine-learning-research)
- [Traffic-aware learning](#traffic-aware-learning)
- [Generalization across building configurations](#generalization-across-building-configurations)
- [Age-sensitive scheduling](#age-sensitive-scheduling)
- [Soft age-based scheduling](#soft-age-based-scheduling)
- [Final benchmark](#final-benchmark)
- [ESP32 performance profiling](#esp32-performance-profiling)

## Research reports

| Topic | Method / protocol | Results |
| --- | --- | --- |
| Classical and standby controllers | [Preliminary experiments](../docs/research/Preliminary_Experiments.md) | Recorded in the same report |
| Adaptive and learned policy selection | [Learning experiments](../docs/research/Learning_Experiments.md) | [Adaptive results](../docs/research/Adaptive_Benchmark_Results.md) |
| Traffic-aware learning | [Traffic-aware learning](../docs/research/Traffic_Aware_Learning.md) | [Follow-up benchmark](../docs/research/Traffic_Aware_Followup_Benchmark.md) |
| Building generalization | [Building generalization](../docs/research/Building_Generalization.md) | [Results](../docs/research/Building_Generalization_Results.md) |
| Hard age priority | [Method](../docs/algorithms/age_sensitive.md) | [Results](../docs/research/Age_Sensitive_Benchmark_Results.md) |
| Soft age priority | [Method](../docs/algorithms/soft_age.md) | [Results](../docs/research/Soft_Age_Benchmark_Results.md) |
| Final PC benchmark | [Protocol](../docs/research/Final_Benchmark.md) | [Final results](../docs/research/Final_Benchmark_Results.md) |
| Physical ESP32 performance | [Protocol](../docs/research/ESP32_Performance.md) | [Results](../docs/research/ESP32_Benchmark_Results.md) |
| Selected controller on ESP32 | [Testing strategy](../docs/Testing_Strategy.md) | [Validation](../docs/research/Soft_Age_ESP32_Validation.md) |

The reports retain the original experiment results, including approaches that did
not improve performance. Historical findings apply to the recorded revisions
and workloads; raw session archives are not shipped in the repository.

## Experiment launchers

All experiment launchers are kept here. Run the commands below from the repository root (Windows CMD). The batch files change to the project root themselves, so they also work when launched from this folder. No experiment needs to run to use the simulator normally.

For general setup and CLI options, see the [project README](../README.md).
The Python runners for the final benchmark and ESP32 comparison can also
be invoked directly on Linux from the activated project Python environment:

```bash
python -m research.final_benchmark --plan-only
python -m research.final_benchmark --buildings tower --seeds 64
python -m research.esp32_benchmark 192.168.1.100 --algorithms alg_soft_age_adaptive
```

Use the actual ESP32 IP for the hardware comparison. The earlier
`.bat` experiment launchers are Windows CMD scripts; their commands and
parameter lists are retained for reproducibility.

For the selected algorithm itself, see the detailed
[Soft Age Adaptive description](../docs/algorithms/soft_age.md).

| Launcher | Experiment |
| --- | --- |
| `run_experiments.bat` | Baseline/standby/LOOK grid (seeds 42–46) |
| `run_transition_experiments.bat` | Insertion vs. LOOK vs. SCAN at intermediate rates |
| `run_building_experiments.bat` | Generalization across six additional buildings |
| `run_age_experiments.bat` | Hard age-priority comparison |
| `run_soft_age_experiments.bat` | Soft age-priority comparison |
| `run_final_benchmark.bat` | Final ten-algorithm PC benchmark |
| `run_esp32_benchmark.bat` | Paired PC/ESP32 benchmark and profiling |

The Python/C++ training tools, trained-model evaluation reports, and building fixtures are kept in this folder. The methods and completed results are in [the reports listed above](#research-reports). Regression tests belong in `tests/`, not here. Raw session outputs and generated training data are intentionally excluded from Git.

The original benchmark parameters have not been changed. Earlier source hashes and results refer to their recorded Git revisions. The later addition of a separate stop log changes simulator source hashes, not the allocation policy; do not resume an earlier manifest with changed source files.

## Reproducible experiments

Use `--seed 42` to override the configuration seed, and `--progress-interval 5` for headless progress messages every five real seconds (0 disables messages). Run the same command with different seeds to obtain independent request sequences. For example:

```cmd
py main.py alg_eta alg_standby_quadratic alg_standby_clean alg_look alg_standby_look --headless 1800 --rate 0.05 --seed 42
```

Each CLI/GUI session saves `metadata.json` with the effective configuration, requested duration, actual stop time, rate, platform, Git revision (when available), tracked-file dirty status and source hashes. The metadata is marked completed only after all simulations finish. Source hashes describe the source files; PC sessions additionally record the native executable hash, but the uploaded firmware is not independently hashed. Each algorithm writes `diagnostics.csv` with approximately one-second samples and phase/occupancy/target changes, including standby starts and door-free arrivals. These are sampled simulator observations, not exact event timestamps or allocator-internal scoring logs. Direction is the current motion direction; idle duration and direction changes can be estimated from these observations. Parallel reports retain existing rankings and add `tied_rankings` and `best_ties` (exact numeric equality). The parallel limit remains 10. Build the native executable and upload the compatible firmware before using allocation modes not present in your existing binaries.

## Adaptive and machine learning research

The new controllers share one assignment rule and two routing policies. Compare
the fixed policies with the heuristic and trained network:

```cmd
py main.py alg_hybrid_insertion alg_hybrid_look alg_adaptive alg_nn_adaptive alg_insertion alg_look --headless 1800 --rate 0.08 --seed 42
```

The pretrained model is included in `allocation_algorithm/native/learned_model.h`;
NumPy is **not** required to run the simulator or firmware. The adaptive/hybrid modes (including the later neural, hard-age and soft-age
variants) generate `policy_stats.json` alongside the benchmark and event files.
The default limit remains 10; select algorithms explicitly if they fall outside
the first ten alphabetically.

To reproduce offline training (optional), install the separate research
requirements, build the teacher, and train:

```cmd
py -m pip install -r research/requirements.txt
cmake --build allocation_algorithm/native/build --config Release --target generate_training_data
py research/train.py
cmake --build allocation_algorithm/native/build --config Release
```

With a working MinGW g++ compiler, you can also build directly instead of using
CMake (run from the project root, creating the build directory first):

```cmd
mkdir allocation_algorithm\native\build
g++ -std=c++17 -O2 research/generate_training_data.cpp -o allocation_algorithm/native/build/generate_training_data.exe
py research/train.py
g++ -std=c++17 -O2 allocation_algorithm/native/main.cpp -o allocation_algorithm/native/build/elevator_allocator.exe
```

Retraining replaces the generated header and training report in the project.
Rebuild the executable and upload the firmware again before testing new weights.
To run the trained model on the board after reflashing:

```cmd
py main.py alg_nn_adaptive --esp32 192.168.1.222
```

See [Adaptive scheduling](../docs/algorithms/adaptive.md) and
[Learning experiments](../docs/research/Learning_Experiments.md) for the method,
training results, limitations, and the initial comparison. The trained model is
a supervised policy selector, not a DQN or a proven improvement.

## Traffic-aware learning

`alg_nn_traffic` starts from the heuristic controller and uses a trained
17-input network to decide whether to override each upcoming routing choice.
Unlike the first model, the training data comes from decision snapshots recorded
by the existing simulator, and the offline teacher replays a common 120-second
future assignment stream before draining the car. See
[Traffic-aware learning](../docs/research/Traffic_Aware_Learning.md) for the
objective, results, and limitations. The older model is unchanged.

Rebuild the native allocator and run a paired comparison:

```cmd
cmake --build allocation_algorithm/native/build --config Release
py main.py alg_look alg_hybrid_insertion alg_hybrid_look alg_adaptive alg_nn_adaptive alg_nn_traffic --headless 1800 --rate 0.18 --seed 50
```

The new model is included in `traffic_model.h`. No NumPy or training is needed
for inference. Its `policy_stats.json` also records the number of heuristic
overrides for each car. The `all` limit remains 10; specify `alg_nn_traffic`
explicitly.

Optional reproduction of offline training from the project root:

```cmd
py -m pip install -r requirements.txt
py -m pip install -r research/requirements.txt
cmake --build allocation_algorithm/native/build --config Release --target traffic_teacher
py -m research.collect_traffic_data
py -m research.train_traffic
cmake --build allocation_algorithm/native/build --config Release
py -m research.evaluate_traffic
```

The collection script uses the same simulator and request generator through a
local pipe to reduce RPC overhead. Its default scenarios and the held-out
building fixtures are in `research/buildings/`. The raw generated traces and
evaluation sessions are ignored by Git; the included reports retain the
training manifest, benchmark summaries, and individual results. On Windows
with MinGW, build the teacher directly if CMake is unavailable:

```cmd
g++ -std=c++17 -O2 research/traffic_teacher.cpp -o allocation_algorithm/native/build/traffic_teacher.exe
g++ -std=c++17 -O2 allocation_algorithm/native/main.cpp -o allocation_algorithm/native/build/elevator_allocator.exe
```

For ESP32 use the normal PlatformIO upload process after rebuilding the firmware
with the included model, then select `alg_nn_traffic` using `--esp32`. See the [ESP32 benchmark results](../docs/research/ESP32_Benchmark_Results.md) for the subsequent physical-board comparison.

## Generalization across building configurations

Six new held-out building configurations in `research/buildings/` exercise
different service ranges, numbers of cars, speeds, accelerations and
capacities. They do not replace the default building. To compare the six
research controllers across the new fixtures, run from Windows CMD:

```cmd
research\run_building_experiments.bat
```

The default grid uses two traffic rates and three fresh seeds for each
building (36 comparisons). A shorter batch can be selected by passing
quoted lists of building names, seeds and rates:

```cmd
research\run_building_experiments.bat highrise_zoned "55 56" "0.08 0.18"
```

Every comparison saves the normal session files, including its config in
`metadata.json`, under `sessions/`. See
[Building generalization](../docs/research/Building_Generalization.md) for the
configurations, experiment protocol and limitations.


## Age-sensitive scheduling

The two new modes add an overdue-request priority mechanism to adaptive
routing (`alg_age_adaptive`) and fixed hybrid LOOK (`alg_age_look`). They
share the existing assignment rule, use each car's motion and service
parameters, protect onboard passengers as well as waiting passengers, and
do not change the simulator or request generator.

After rebuilding the native allocator, run from Windows CMD:

```cmd
research\run_age_experiments.bat
```

The default batch uses three buildings, two rates and three fresh seeds
(18 paired comparisons of eight algorithms). For a smaller batch:

```cmd
research\run_age_experiments.bat "residential_single tower highrise_zoned" 58 0.18
```

The batch accepts optional building names (without .json), seeds and rates,
in that order. Space-separated lists must be quoted. Individual results
are stored in the standard session directories.

The algorithm is described in [Age-sensitive routing](../docs/algorithms/age_sensitive.md).
The simulator writes the normal benchmark and event files for these
modes. Since the addition of the soft age-based modes, it also writes
the hard-priority decision counts to `policy_stats.json`.
No new model weights or simulator modifications are required. Rebuild and
reflash the ESP32 firmware before selecting the new modes on the board.


## Soft age-based scheduling

The hard-priority benchmark showed that an overdue-request override
can make both throughput and long waiting times worse. The new modes,
`alg_soft_age_adaptive` and `alg_soft_age_look`, instead use a bounded age
bonus to influence LOOK direction selection when the car is empty.
They preserve normal LOOK boarding and onboard service, and the
adaptive variant keeps its ordinary insertion decisions unchanged.

Rebuild the native executable before running the experiments. From
Windows CMD, using the existing CMake build directory:

```cmd
cmake --build allocation_algorithm/native/build --config Release
research\run_soft_age_experiments.bat
```

If you have been building directly with MinGW g++, use:

```cmd
if not exist allocation_algorithm\native\build mkdir allocation_algorithm\native\build
g++ -std=c++17 -O2 allocation_algorithm/native/main.cpp -o allocation_algorithm/native/build/elevator_allocator.exe
research\run_soft_age_experiments.bat
```

The default batch uses ten algorithms, three buildings, two arrival
rates and seeds 61, 62 and 63 (18 comparisons). The configurable
parallel-algorithm limit remains 10. For a smaller comparison:

```cmd
research\run_soft_age_experiments.bat tower 61 0.18
```

The optional arguments are building names, seeds and rates; quote
space-separated lists. Sessions include `policy_stats.json` for both
hard and soft age variants. The soft modes record eligible directional
comparisons and selected alternatives separately from ordinary LOOK
and insertion decisions.

See [Soft age-based routing](../docs/algorithms/soft_age.md) for the
formula, design constraints and experimental protocol. Both modes
are registered in the shared PC/ESP32 core; rebuild and reflash the
firmware before selecting them on the board. See the [soft age benchmark results](../docs/research/Soft_Age_Benchmark_Results.md) and [final comparison](../docs/research/Final_Benchmark_Results.md) for the subsequent PC results.


## Final benchmark

The final PC benchmark compares ten selected algorithms across all ten
building configurations. It uses fresh seeds 64–66 and two complementary
workload comparisons: the original mixed pattern at 0.04, 0.08 and 0.18
requests/s, and uniform, up-peak and down-peak traffic at 0.08 requests/s.
There are 180 comparison sessions (1,800 individual simulations) by default.

From Windows CMD:

```cmd
research\run_final_benchmark.bat
```

For a smaller first batch that will be reused by the full run:

```cmd
research\run_final_benchmark.bat --buildings tower --seeds 64
```

The runner saves sessions to `sessions/final_benchmark/` and resumes
completed work on repetition. It records source, executable and building
hashes and does not mix changed builds in an existing study. The complete
four-pattern/three-rate grid is optional (`--full-grid`); use
`--plan-only` to display the workload count without starting simulations.

The normal simulator also accepts the traffic modes, for example:

```cmd
py main.py alg_look alg_adaptive --headless 1800 --rate 0.08 --seed 64 --traffic-pattern up_peak
```

The default remains `mixed`, preserving the earlier generator behavior.
Other options are `uniform`, `up_peak` and `down_peak`. Traffic patterns are generated in Python; changing them does not require
recompiling a current native allocator. Rebuild if the executable is missing
or outdated.

See [Final benchmark](../docs/research/Final_Benchmark.md) for the selected
algorithms, traffic distributions, experiment design, resuming and
analysis protocol. See the [completed PC study](../docs/research/Final_Benchmark_Results.md)
and [selected-controller ESP32 validation](../docs/research/Soft_Age_ESP32_Validation.md).


## ESP32 performance profiling

The optional instrumented firmware measures core operation times,
sampled free heap and lifetime heap watermarks. The simulator records
application-level RPC round-trip timings and lightweight ping RTT.
The shared C++ allocation policies and native executable are unchanged.

Reflash the ESP32 using the PlatformIO upload task, keeping Wi-Fi
credentials local. Then run a short paired comparison from the
project root (replace the example IP if needed):

```cmd
research\run_esp32_benchmark.bat 192.168.1.222 --algorithms alg_adaptive
```

The default six-algorithm comparison is:

```cmd
research\run_esp32_benchmark.bat 192.168.1.222
```

This runs each algorithm once on PC and once on the ESP32 using
identical requests, and saves a new study under
`sessions/esp32_benchmark/`. Use `--config`, `--duration`, `--rate`,
`--seed`, `--traffic-pattern` and `--algorithms` to select the workload.
The normal CLI also supports `--profile-esp32` for a single headless
ESP32 run; its session contains `esp32_profile.json` on completion.

See [ESP32 performance evaluation](../docs/research/ESP32_Performance.md)
for measurement boundaries, comparison procedure and limitations.
The earlier PC and ESP32 studies are documented in the [research reports](#research-reports).
The final controller can be selected with `--algorithms alg_soft_age_adaptive`; the
complete acceptance workload commands are in [Testing Strategy](../docs/Testing_Strategy.md). Preserve completed study directories; start a new output directory when source hashes change.
