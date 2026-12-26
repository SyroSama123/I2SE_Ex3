# I2SE_Ex3 — Elevator allocation simulator

Python 3.10+, Tkinter (GUI only), CMake 3.16+, and a C++17 compiler are required for local execution. On Windows install Visual Studio Build Tools with Desktop development with C++ and CMake, or use an existing compatible compiler. Run from the project root:

```cmd
py -m pip install -r requirements.txt
cmake -S allocation_algorithm/native -B allocation_algorithm/native/build
cmake --build allocation_algorithm/native/build --config Release
py main.py all
```

On Linux use `python3` instead of `py`. Rebuild after changing the C++ core. The executable is located in `native/build` or `native/build/Release`. Python handles the local TCP/JSON transport and forwards commands to the native executable via pipes; no allocation decisions are implemented in Python. ESP32 handles TCP/JSON directly. Both compile `allocation_algorithm/native/core.h`.

## Algorithms

`alg_1`, `alg_linear`, `alg_nearest`, `alg_scan`, `alg_look`, `alg_eta`, `alg_insertion`, `alg_standby_greedy`, `alg_standby_linear`, `alg_standby_exp`, `alg_standby_quadratic`, `alg_standby_clean`, `alg_standby_look`. The additional research modes are `alg_hybrid_insertion`, `alg_hybrid_look`, `alg_adaptive`, `alg_nn_adaptive`, and `alg_nn_traffic`. The hard age-sensitive modes are `alg_age_adaptive` and `alg_age_look`. Their soft-priority counterparts are `alg_soft_age_adaptive` and `alg_soft_age_look`. The native core and discovery registry define the supported algorithms. `py main.py` opens the selector. `py main.py alg_1 alg_look` compares two algorithms. `py main.py all --headless 300` compares up to the configured limit (10 by default), with a shared request stream and independent simulation states. `--rate 0.5` changes arrivals per second; `--config PATH` selects a building. Stop requests and drain to finalize results under `sessions/`. The maximum number of parallel local sessions is configured in `config/simulator.json`.

## 3D desktop simulator

The desktop simulator uses a dark, interactive orthographic 3D cutaway of the
configured building. Floor slabs, guide rails, elevator cabins and waiting
passenger markers are projected from three-dimensional coordinates using a
small Tkinter renderer. The view is schematic, not an engineering-scale model.
The optional anti-aliasing backend uses Pillow; no OpenGL engine is required.
Install the GUI requirements to enable it:

```bat
py -m pip install -r requirements-gui.txt
```

A base installation can still use the normal renderer and shading without Pillow.
Headless runs continue to require only `requirements.txt`.

Launch as before:

```bat
py main.py
py main.py alg_look
py main.py alg_look alg_adaptive alg_nn_traffic
py main.py alg_look --config research/buildings/highrise_zoned.json
py main.py alg_adaptive --esp32 192.168.1.222
```

- **Left-drag** rotates the cutaway; **right-drag** pans; **mouse wheel** zooms.
- **Fit 3D** resets the camera and fits the building. **Front view** gives a
  straight-on view, useful for judging floors in a tall building.
- **AA 2×** renders the 3D geometry at twice the viewport's width and height
  (four times the number of pixels), then downsamples using a Lanczos filter.
  This reduces jagged diagonal edges. Native Tk labels remain at screen
  resolution. The renderer caches the antialiased structure and updates only
  the screen tiles affected by changes to the live geometry. Turn AA off in
  any window to use the direct canvas renderer throughout that comparison
  session.
- **Shading** enables ambient and directional diffuse lighting on the 3D faces
  and small contact shadows under waiting passengers. With it disabled,
  the faces use their flat material colors. AA and shading are independent,
  enabled by default when supported, and apply only to angled 3D views.
  Changing either setting in a window updates all windows of the same session.
  Front view keeps both effects inactive and its controls disabled, but still
  receives session preference changes; returning to 3D applies the latest
  settings. If Pillow is absent, AA is disabled and the
  toolbar indicates that it needs to be installed.
- Click a floor or select its number in the sidebar to inspect every waiting
  destination and its passenger count. Green markers travel up and amber
  markers travel down. On crowded floors, the 3D view shows a limited number
  of individual markers; the count at the end of the floor shows the total
  and, in parentheses, how many additional markers are not drawn. Zooming in
  makes dense floors and destination labels easier to see.
- Each elevator's card shows its current position, door/motion state, served
  floors and effective passenger capacity. Its 3D cabin moves with its
  simulated position and its doors follow the opening/boarding/closing phases.
- The live metrics show average waiting time, simulation time, waiting,
  onboard, picked-up and dropped-off passengers.
- Speed (0.25×–16×), pause and **Stop requests & drain** remain shared by
  all windows in a parallel comparison. Each window has its own camera and
  selected floor. The GUI uses elapsed monotonic wall time to pace the same
  fixed 0.05-second simulation steps, rather than assuming rendering is
  instantaneous. The **Actual** speed indicator reports the observed simulated
  seconds per real second over approximately one-second intervals. Rendering
  is staggered across visible windows and temporarily reduced when the
  simulator is behind schedule. If the allocator, Wi-Fi or rendering cannot
  sustain the requested speed, the GUI limits catch-up work to remain
  responsive; it never skips simulation steps or requests. Use headless mode
  for benchmarks.
- Closing a window while the comparison is active stops the shared request
  generation and allows all sessions to drain. Once all sessions have finished,
  their windows can be closed normally.
- The building view uses configured floor numbers, including basements,
  nonconsecutive floors and elevators with limited service zones. It does not
  change the building or any allocation decisions.

The presentation is isolated in `simulator/ui/`: `geometry.py` implements
the camera/projection and lighting, `raster.py` provides the optional
incremental supersampled backend, `building_view.py` draws the scene,
`clock.py` handles wall-clock pacing, `window.py` handles desktop controls
and synchronized windows, and `theme.py` contains shared
colors/display helpers. `simulator/simulator.py`, the request generator,
the comparison/session machinery, the C++ allocator and the ESP32 firmware
are independent of the view. Headless runs do not import the GUI.

No native rebuild or ESP32 upload is needed for this UI-only change if the
current allocator is already built. Preserve your existing allocator build and
local Wi-Fi credentials when updating the project. All CSV and benchmark
formats are unchanged; recorded source hashes reflect the new UI files and
entry point, so start a new benchmark batch rather than combining it with data
from an older manifest.

## ESP32

Open the `esp32` folder in PlatformIO. Keep the adjacent `allocation_algorithm` directory in place. Copy `include/wifi_credentials.example.h` to `include/wifi_credentials.h` and enter credentials locally; do not commit it. Upload and monitor:

```cmd
cd esp32
pio run --target upload
pio device monitor
```

From the project root, with the actual board IP:

```cmd
py main.py alg_look --esp32 192.168.1.222
```

All registered algorithms are selectable without reflashing after this firmware update. One ESP32 session at a time; parallel comparisons remain local. The board receives `select` before `config`, and reports whether dynamic boarding is supported. The existing JSON contract payloads are unchanged. ESP32 mode filters duplicate floor updates; advanced algorithms also track remaining route length. Standby empty-plan caches are invalidated on every new request. Wi-Fi power saving is disabled; optional `set ELEVATOR_RPC_PROFILE=1` reports RPC timings on Windows CMD.

## Tests

After building the native executable, run `py -m unittest discover -s tests -v`. See `docs/CONTRACT.md`, `docs/Benchmarking_Methodology.md`, and `docs/algorithms/`. SCAN turnaround stops currently open doors. Passenger weight is modeled as 75 kg capped by car capacity, as before. The new algorithms have not yet been validated on a physical ESP32.

Parallel sessions write a root `benchmark.json` after all algorithms finish, containing individual metrics, rankings, best algorithms and improvements against alg_1 when present. See `docs/algorithms/advanced.md`.

## Reproducible experiments

Use `--seed 42` to override the configuration seed, and `--progress-interval 5` for headless progress messages every five real seconds (0 disables messages). Run the same command with different seeds to obtain independent request sequences. For example:

```cmd
py main.py alg_eta alg_standby_quadratic alg_standby_clean alg_look alg_standby_look --headless 1800 --rate 0.05 --seed 42
```

Each CLI/GUI session saves `metadata.json` with the effective configuration, requested duration, actual stop time, rate, platform, Git revision (when available), tracked-file dirty status and source hashes. The metadata is marked completed only after all simulations finish. Source hashes describe the source files; PC sessions additionally record the native executable hash, but the uploaded firmware is not independently hashed. Each algorithm writes `diagnostics.csv` with approximately one-second samples and phase/occupancy/target changes, including standby starts and door-free arrivals. These are sampled simulator observations, not exact event timestamps or allocator-internal scoring logs. Direction is the current motion direction; idle duration and direction changes can be estimated from these observations. Parallel reports retain existing rankings and add `tied_rankings` and `best_ties` (exact numeric equality). The parallel limit remains 10. The new standby modes require rebuilding the native executable and reflashing the ESP32 before use.

## Adaptive and machine learning research

The new controllers share one assignment rule and two routing policies. Compare
the fixed policies with the heuristic and trained network:

```cmd
py main.py alg_hybrid_insertion alg_hybrid_look alg_adaptive alg_nn_adaptive alg_insertion alg_look --headless 1800 --rate 0.08 --seed 42
```

The pretrained model is included in `allocation_algorithm/native/learned_model.h`;
NumPy is **not** required to run the simulator or firmware. The original five hybrid modes
also generate `policy_stats.json` alongside the normal benchmark and event files.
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

See [Adaptive scheduling](docs/algorithms/adaptive.md) and
[Learning experiments](docs/research/Learning_Experiments.md) for the method,
training results, limitations, and the initial comparison. The trained model is
a supervised policy selector, not a DQN or a proven improvement.

## Traffic-aware learning

`alg_nn_traffic` starts from the heuristic controller and uses a trained
17-input network to decide whether to override each upcoming routing choice.
Unlike the first model, the training data comes from decision snapshots recorded
by the existing simulator, and the offline teacher replays a common 120-second
future assignment stream before draining the car. See
[Traffic-aware learning](docs/research/Traffic_Aware_Learning.md) for the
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
with the included model, then select `alg_nn_traffic` using `--esp32`. Physical
board performance of the new model has not yet been verified.

## Generalization across building configurations

Six new held-out building configurations in `research/buildings/` exercise
different service ranges, numbers of cars, speeds, accelerations and
capacities. They do not replace the default building. To compare the six
research controllers across the new fixtures, run from Windows CMD:

```cmd
run_building_experiments.bat
```

The default grid uses two traffic rates and three fresh seeds for each
building (36 comparisons). A shorter batch can be selected by passing
quoted lists of building names, seeds and rates:

```cmd
run_building_experiments.bat highrise_zoned "55 56" "0.08 0.18"
```

Every comparison saves the normal session files, including its config in
`metadata.json`, under `sessions/`. See
[Building generalization](docs/research/Building_Generalization.md) for the
configurations, experiment protocol and limitations.


## Age-sensitive scheduling

The two new modes add an overdue-request priority mechanism to adaptive
routing (`alg_age_adaptive`) and fixed hybrid LOOK (`alg_age_look`). They
share the existing assignment rule, use each car's motion and service
parameters, protect onboard passengers as well as waiting passengers, and
do not change the simulator or request generator.

After rebuilding the native allocator, run from Windows CMD:

```cmd
run_age_experiments.bat
```

The default batch uses three buildings, two rates and three fresh seeds
(18 paired comparisons of eight algorithms). For a smaller batch:

```cmd
run_age_experiments.bat "residential_single tower highrise_zoned" 58 0.18
```

The batch accepts optional building names (without .json), seeds and rates,
in that order. Space-separated lists must be quoted. Individual results
are stored in the standard session directories.

The algorithm is described in [Age-sensitive routing](docs/algorithms/age_sensitive.md).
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
run_soft_age_experiments.bat
```

If you have been building directly with MinGW g++, use:

```cmd
if not exist allocation_algorithm\native\build mkdir allocation_algorithm\native\build
g++ -std=c++17 -O2 allocation_algorithm/native/main.cpp -o allocation_algorithm/native/build/elevator_allocator.exe
run_soft_age_experiments.bat
```

The default batch uses ten algorithms, three buildings, two arrival
rates and seeds 61, 62 and 63 (18 comparisons). The configurable
parallel-algorithm limit remains 10. For a smaller comparison:

```cmd
run_soft_age_experiments.bat tower 61 0.18
```

The optional arguments are building names, seeds and rates; quote
space-separated lists. Sessions include `policy_stats.json` for both
hard and soft age variants. The soft modes record eligible directional
comparisons and selected alternatives separately from ordinary LOOK
and insertion decisions.

See [Soft age-based routing](docs/algorithms/soft_age.md) for the
formula, design constraints and experimental protocol. Both modes
are registered in the shared PC/ESP32 core; rebuild and reflash the
firmware before selecting them on the board. This update has not been
compiled or benchmarked.


## Final benchmark

The final PC benchmark compares ten selected algorithms across all ten
building configurations. It uses fresh seeds 64–66 and two complementary
workload comparisons: the original mixed pattern at 0.04, 0.08 and 0.18
requests/s, and uniform, up-peak and down-peak traffic at 0.08 requests/s.
There are 180 comparison sessions (1,800 individual simulations) by default.

From Windows CMD:

```cmd
run_final_benchmark.bat
```

For a smaller first batch that will be reused by the full run:

```cmd
run_final_benchmark.bat --buildings tower --seeds 64
```

The runner saves sessions to `sessions/final_benchmark/` and resumes
completed work on repetition. It records source, executable and building
hashes and does not mix changed builds in an existing study. The complete
four-pattern/three-rate grid is optional (`--full-grid`); use
`--plan-only` to display the workload count without starting simulations.

The normal simulator also accepts the new traffic modes, for example:

```cmd
py main.py alg_look alg_adaptive --headless 1800 --rate 0.08 --seed 64 --traffic-pattern up_peak
```

The default remains `mixed`, preserving the earlier generator behavior.
Other options are `uniform`, `up_peak` and `down_peak`. No C++ algorithm
changes or new dependencies are required. Use the existing compiled
soft-age executable, or rebuild if it is missing or outdated.

See [Final benchmark](docs/research/Final_Benchmark.md) for the selected
algorithms, traffic distributions, experiment design, resuming and
planned analysis. Physical ESP32 benchmarking is separate.


## ESP32 performance profiling

The optional instrumented firmware measures core operation times,
sampled free heap and lifetime heap watermarks. The simulator records
application-level RPC round-trip timings and lightweight ping RTT.
The shared C++ allocation policies and native executable are unchanged.

Reflash the ESP32 using the PlatformIO upload task, keeping Wi-Fi
credentials local. Then run a short paired comparison from the
project root (replace the example IP if needed):

```cmd
run_esp32_benchmark.bat 192.168.1.222 --algorithms alg_adaptive
```

The default six-algorithm comparison is:

```cmd
run_esp32_benchmark.bat 192.168.1.222
```

This runs each algorithm once on PC and once on the ESP32 using
identical requests, and saves a new study under
`sessions/esp32_benchmark/`. Use `--config`, `--duration`, `--rate`,
`--seed`, `--traffic-pattern` and `--algorithms` to select the workload.
The normal CLI also supports `--profile-esp32` for a single headless
ESP32 run; its session contains `esp32_profile.json` on completion.

See [ESP32 performance evaluation](docs/research/ESP32_Performance.md)
for measurement boundaries, comparison procedure and limitations.
The final PC study remains unchanged, but start it using these
updated sources so its resume manifest stays consistent.
