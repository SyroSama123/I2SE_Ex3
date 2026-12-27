# I2SE_Ex3 — Smart elevator allocation

An end-to-end destination-dispatch system developed for the Introduction to
Software Engineering course. The system simulates elevator service in a
configurable building, generates realistic passenger traffic and evaluates
online allocation algorithms. The allocation engine runs either on the PC or
on an ESP32-S3-Zero connected by Wi-Fi.

**Final selected algorithm: [Soft Age Adaptive](docs/algorithms/soft_age.md)**
(`alg_soft_age_adaptive`). It had the lowest observed overall average
waiting and journey times in the [final PC benchmark](docs/research/Final_Benchmark_Results.md)
and was subsequently validated on a physical
[ESP32](docs/research/Soft_Age_ESP32_Validation.md).
All 22 registered algorithms are retained in this repository for research
and comparison. **[Download the standalone release](https://github.com/SyroSama123/I2SE_Ex3/releases/latest)**
for Windows or Linux, with Soft Age Adaptive selected automatically.
For the history of our experiments and how we selected the final method,
see the [research process](docs/research/Research_Process.md).

## Table of contents

- [Standalone release](#standalone-release)
- [System overview](#system-overview)
- [Installation](#installation)
  - [Windows](#windows)
  - [Linux](#linux)
- [Running the simulator](#running-the-simulator)
  - [Interactive simulation](#interactive-simulation)
  - [Multiple-algorithm comparison](#multiple-algorithm-comparison)
  - [Headless simulation](#headless-simulation)
  - [Terminal reference](#terminal-reference)
- [Building configuration and traffic](#building-configuration-and-traffic)
- [ESP32 operation](#esp32-operation)
- [Simulation results](#simulation-results)
- [Testing and benchmark reproduction](#testing-and-benchmark-reproduction)
- [Final algorithm and research results](#final-algorithm-and-research-results)
- [Repository structure](#repository-structure)
- [Documentation](#documentation)
- [Troubleshooting](#troubleshooting)

## Standalone release

[**Elevator Allocation System — latest GitHub release**](https://github.com/SyroSama123/I2SE_Ex3/releases/latest)

For users who want to run the finished simulator rather than reproduce the
research, download the attached standalone simulator ZIP from the release's
Assets section (not GitHub's automatically generated source-code archives).
It is independent of this research repository and contains the selected
Soft Age Adaptive controller, the modular simulator and request generator,
building configurations, and optional ESP32 firmware. The same source
package supports Windows and Linux; follow its included README for the
required dependencies, setup and launch scripts, terminal usage and Wi-Fi
configuration. A Git clone is not needed.

The instructions below instead refer to the full research repository,
which includes the alternative algorithms, experiments and tests.

## System overview

The project is based on three independent software components:

- **Request generator:** uses a seeded arrival process to generate timestamps,
  source floors and destination floors. It writes the requests to CSV and
  exposes the stream through the request generator interface.
- **Building simulator:** models elevator movement, acceleration, capacity,
  door timing, passenger boarding and unloading. It provides a 3D visualization,
  controls the simulation clock and records the results.
- **Allocation algorithm:** receives passenger requests and elevator state,
  chooses a compatible elevator, and decides where it stops and whom it boards.
  The allocation logic is shared C++ code, with a local native process on the
  PC or firmware running on the ESP32.

The components use TCP/JSON interfaces (the PC adapter translates to the
native C++ process protocol, and the generator supplies CSV rows). Passengers
request a destination rather than choosing a car. The allocator assigns a car
that serves both floors; if it is full, the request remains queued for that car.

The objective is to reduce total request-to-destination time. The measured
pre-boarding waiting time, riding time and journey time are distinct metrics.
See the [problem definition](docs/Problem_Definition.md), the
[high-level design](docs/High_Level_Design.md) and the
[shared contract](docs/CONTRACT.md) for details.

## Installation

Requirements:

- Python 3.10 or newer.
- A C++17 compiler (g++ is sufficient), with CMake 3.16 or newer if building
  through CMake.
- Tkinter for the graphical simulator; Pillow for optional 3D anti-aliasing.
  Headless simulations only need the core Python dependencies.
- An ESP32 and PlatformIO are only required when using the ESP32 allocation
  mode.

Download or clone the repository, then open a terminal in its root directory
(the directory containing `main.py`). All commands below are run from
that directory unless otherwise specified.

### Windows

Install Python with the Python launcher and Tkinter from
[python.org](https://www.python.org/downloads/windows/).
Use Windows Command Prompt (CMD) for the examples.

If you do not have a C++ compiler, install [MSYS2](https://www.msys2.org/).
In the MSYS2 UCRT64 terminal, update the packages and install MinGW-w64 g++:

```bash
pacman -Syu
pacman -S --needed mingw-w64-ucrt-x86_64-gcc
```

If prompted to restart MSYS2 during the update, reopen UCRT64 and finish
the update first. Return to CMD and ensure the compiler is on PATH, for
example (adjust the location if installed elsewhere):

```cmd
set "PATH=C:\msys64\ucrt64\bin;%PATH%"
py -3 --version
g++ --version
```

Install the Python dependencies:

```cmd
py -m pip install -r requirements-gui.txt
```

That file includes the core requirements and Pillow. For a headless-only
environment, `py -m pip install -r requirements.txt` is sufficient.

Build the native allocator using either one of the following approaches.

**Direct g++ build (no CMake or nmake required):**

```cmd
if not exist allocation_algorithm\native\build mkdir allocation_algorithm\native\build
g++ -std=c++17 -O2 allocation_algorithm/native/main.cpp -o allocation_algorithm/native/build/elevator_allocator.exe
```

**Alternatively, CMake:**

```cmd
cmake -S allocation_algorithm/native -B allocation_algorithm/native/build
cmake --build allocation_algorithm/native/build --config Release
```

CMake requires a working build generator and compiler. If it selects NMake
but the Visual Studio build tools are not installed, use the direct g++
build instead. When switching generators, configure in a clean CMake build
directory. The native executable is discovered in
`allocation_algorithm/native/build/` (or its `Release/` subdirectory).

### Linux

Install Python, Tkinter and a C++ compiler.

Ubuntu / Debian:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-tk g++ cmake make
```

Fedora:

```bash
sudo dnf install python3 python3-tkinter gcc-c++ cmake make
```

Create a local Python environment and install the dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-gui.txt
```

For a headless-only installation, use `requirements.txt` instead.

Build using CMake:

```bash
cmake -S allocation_algorithm/native -B allocation_algorithm/native/build -DCMAKE_BUILD_TYPE=Release
cmake --build allocation_algorithm/native/build --config Release
```

Or, directly using g++:

```bash
mkdir -p allocation_algorithm/native/build
g++ -std=c++17 -O2 allocation_algorithm/native/main.cpp -o allocation_algorithm/native/build/elevator_allocator
```

The terminal examples below mostly use the Windows `py` launcher.
On Linux, use `python` with the virtual environment activated, or the
appropriate `python3` interpreter where dependencies are installed. For
example:

```bash
python main.py alg_soft_age_adaptive
```

Rebuild the native allocator whenever the shared C++ sources change.
No rebuilding is required merely to change the runtime algorithm, request
rate, seed or building configuration, provided the executable already
contains the chosen algorithm.

## Running the simulator

### Interactive simulation

To open the algorithm and platform selection dialog:

```cmd
py main.py
```

Select the algorithm and either PC or ESP32. For ESP32 enter the board's
network address (see [ESP32 operation](#esp32-operation)).

To bypass the selection dialog, specify the chosen algorithm explicitly:

```cmd
py main.py alg_soft_age_adaptive
```

The dialog selects the platform and algorithm; use terminal options to choose
the building, traffic rate and seed. The simulation window shows the building,
elevator movement, waiting passengers, cabin occupancy and live metrics. The speed slider
controls the target simulation speed from 0.25× to 16× and the actual speed
indicator reports measured pacing.

- Drag the 3D building to rotate it, right-drag to pan, and scroll to zoom.
  Use **Fit 3D** or **Front view** to reset the view.
- Use **Pause** to pause processing, and inspect a floor to see its waiting
  passengers.
- Toggle anti-aliasing (requires Pillow) and shading in the 3D view. They are
  inactive in the front view.
- Click **Stop requests & drain** to stop generating passengers and let
  the elevators finish transporting all remaining passengers. Wait until
  the simulation completes before closing the window to obtain final
  benchmarks.

### Multiple-algorithm comparison

List two or more distinct algorithm names:

```cmd
py main.py alg_soft_age_adaptive alg_adaptive alg_look
```

This opens one simulation window per algorithm. A single request generator
produces the requests and a shared simulation clock advances the independent
building simulators in lockstep. Each allocator makes its own decisions
with the same input. Speed, pause, stopping generation, anti-aliasing
and shading are shared; each camera remains independent.

To select the first registered algorithms up to the configured limit:

```cmd
py main.py all
```

The default limit is **10**, controlled by `config/simulator.json`.
`all` selects algorithm names alphabetically up to this limit; it does
not necessarily include Soft Age Adaptive. Select the names you want
explicitly for meaningful comparisons. For the complete catalog, see
[Allocation algorithms](docs/algorithms/Algorithm_Overview.md).

Multiple-algorithm comparisons use local PC allocators. A single ESP32
server supports one active simulator connection at a time.

### Headless simulation

Headless mode advances the simulation without rendering or wall-clock
pacing. The argument to `--headless` is the **request-generation duration
in simulated seconds**, not the total run time or a real-time timeout.
Once the generation period ends, the simulator drains all outstanding
requests. The fixed 0.05-second step can carry the generation clock slightly
past the requested duration.

```cmd
py main.py alg_soft_age_adaptive --headless 1800 --rate 0.08 --seed 42
```

A run with 1,800 simulated seconds of generation represents 30 minutes of
arrivals. If there is a backlog, its total duration will be greater than
1,800 seconds. Wall-clock execution depends on the machine, workload and
whether the allocator runs locally or over Wi-Fi.

For a fair headless comparison:

```cmd
py main.py alg_soft_age_adaptive alg_adaptive alg_look --headless 1800 --rate 0.08 --seed 42
```

The terminal prints periodic progress showing simulated time, completed
simulations, waiting requests, elapsed real time and whether the run is
generating requests or draining. When complete, it reports each algorithm's
simulation time, passengers served, AWT and output path.

Always name the algorithm in headless mode: without an explicit name the
existing default is the original baseline `alg_1`, not Soft Age Adaptive.

### Terminal reference

General form:

```text
py main.py [algorithm ...] [options]
```

```cmd
py main.py --help
```

| Argument | Meaning | Default |
| --- | --- | --- |
| Positional algorithm names | One or more registered names, or `all` on its own. | GUI selector; headless fallback `alg_1`. |
| `--algorithm NAME` | Alternative way to select one algorithm. Do not combine with positional names. | Not specified. |
| `--config PATH` | Load the building configuration JSON. | `config/config.json` |
| `--output PATH` | Parent directory for new numbered session folders. | `sessions` |
| `--rate NUMBER` | Positive average number of passenger requests per simulated second. | `0.18` |
| `--traffic-pattern PATTERN` | `mixed`, `uniform`, `up_peak` or `down_peak`. | `mixed` |
| `--seed INTEGER` | Override the seed in the building configuration. | Configured seed. |
| `--headless SECONDS` | Generate for the specified nonnegative simulated duration, then drain without a GUI. | Interactive GUI. |
| `--progress-interval SECONDS` | Headless progress interval in real seconds; 0 disables periodic messages. | `5` |
| `--esp32 IP` | Select one algorithm on an ESP32 TCP server at the board's IP; port 8765 is set automatically. | Local PC allocator. |
| `--profile-esp32` | Record firmware timing, heap statistics and host RTT; requires both `--esp32` and `--headless`. | Disabled. |
| `--allocator-host HOST`, `--allocator-port PORT` | Advanced external TCP/JSON server mode. Omit algorithm names and do not combine with `--esp32`. Use `--esp32` for the supported board integration. | `127.0.0.1`, no external port. |

Example using a different building, traffic mode and output directory:

```cmd
py main.py alg_soft_age_adaptive --config research/buildings/highrise_zoned.json --traffic-pattern up_peak --headless 600 --rate 0.18 --seed 42 --output sessions/highrise
```

Paths containing spaces must be quoted. The generic external mode does not
perform ESP32 algorithm selection or enable algorithm-specific simulator
features automatically; an external allocator must implement the project RPC
interface. Use the explicit `--esp32` mode for the included firmware.

## Building configuration and traffic

The default building is `config/config.json`. Ten additional benchmark
fixture files live in `research/buildings/` (the tower fixture duplicates the
default building). Each configuration specifies served floors, elevator
positions, motion, capacity, door and handling parameters. Select a fixture
using `--config` without editing the default.

The building parameters are validated against the shared
[JSON schema](shared/elevator-contract.schema.json). Elevator service floors
can be represented as an inclusive range or an explicit list, including sparse
or negative floors. The request generator creates only direct trips where at
least one elevator serves both the source and destination. See
[Configuration reference](docs/Configuration.md) for field descriptions and an
example.

The request rate is measured in requests per simulated second. At 0.08
requests/s, the average interarrival interval is 12.5 s; arrivals are
random rather than periodic. The supported traffic patterns are:

| Pattern | Generated traffic |
| --- | --- |
| `mixed` | Lobby-related demand changes over time between different 120-second phases. |
| `uniform` | All feasible source/destination pairs are equally likely. |
| `up_peak` | About 80% of requests are from the lobby when both preferred and other trips are feasible. |
| `down_peak` | About 80% of requests are to the lobby when both categories are feasible. |

Using the same generator implementation, building, rate, traffic pattern and
seed reproduces the request sequence. Different routes may consume the seeded
handling-time samples in different orders. In multiple-comparison mode every algorithm
receives exactly the same generated stream.

## ESP32 operation

The allocation firmware is configured for the ESP32-S3-Zero and runs the
shared C++ engine over Wi-Fi. It requires compatible firmware, a trusted
local network supporting 2.4 GHz Wi-Fi, and a computer that can communicate
with the board.

**For complete terminal instructions on installing PlatformIO, setting Wi-Fi
credentials, building/uploading firmware, finding the serial port and IP,
verifying connectivity and troubleshooting, see
[ESP32 setup](docs/ESP32_Setup.md).**

Once the board is powered and its serial monitor reports that TCP port 8765
is listening, run the simulator from the repository root. Replace
`192.168.1.100` in these examples with the board's actual IP address:

```cmd
py main.py alg_soft_age_adaptive --esp32 192.168.1.100
```

Or run a headless hardware simulation and collect its profiling information:

```cmd
py main.py alg_soft_age_adaptive --esp32 192.168.1.100 --headless 300 --rate 0.08 --seed 67 --profile-esp32
```

The ESP32 executes the selected allocation algorithm; the generator,
building simulation, GUI and file output remain on the computer.
One board handles one simulation connection at a time. Reflash the firmware
after changing the C++ algorithm source or compiled-in Wi-Fi credentials;
runtime selection among the algorithms already included does not require
reflashing.

## Simulation results

The simulator creates a new numbered session folder for each run, so previous
results are not overwritten. A single-algorithm run places its files directly
in the session folder. A comparison places per-algorithm outputs in named
subfolders and writes an aggregate benchmark at the comparison root.

Example layout for a comparison:

```text
sessions/
└── session_1/
    ├── requests.csv
    ├── metadata.json
    ├── benchmark.json
    ├── alg_soft_age_adaptive/
    │   ├── requests.csv
    │   ├── output.csv
    │   ├── stops.csv
    │   ├── diagnostics.csv
    │   ├── benchmark.json
    │   └── policy_stats.json
    └── alg_look/
        ├── requests.csv
        ├── output.csv
        ├── stops.csv
        ├── diagnostics.csv
        └── benchmark.json
```

| File | Description |
| --- | --- |
| `requests.csv` | Time-based request list (ID, time, source, destination). |
| `output.csv` | Assignment, pickup and drop-off events, including assigned elevator ID and floor. |
| `stops.csv` | One row per elevator stop, including stops where nobody boards or unloads and whether the doors open. |
| `diagnostics.csv` | Sampled car state and phase/target transitions. |
| `benchmark.json` | Waiting, riding, journey, maximum and p95 waiting times, passenger counts and simulation duration. |
| `metadata.json` | Session configuration, seed, algorithm names, traffic, provenance and completion status. |
| `policy_stats.json` | Per-car routing decision counts for the hybrid/adaptive policies. |
| `esp32_profile.json` | Firmware timing, memory measurements and host RTT for a completed profiled ESP32 run. |

A comparison's aggregate `benchmark.json` includes each participating
algorithm's metrics, rankings and tie information. If `alg_1` participated
and a baseline metric is nonzero, it also records the relative percentage
improvement. Final output, stop and benchmark files are written after generation stops
and every passenger has been served, including the final door cycles. If you terminate a session early,
it may contain only partial logs.

Metric definitions (all measured in simulated seconds):

- **AWT:** average time from a passenger's request to pickup.
- **Average riding time:** average time from pickup to drop-off.
- **AJT:** average total journey time from request to drop-off (the optimization
  target, corresponding to the assignment's broader use of waiting time).
- **P95 waiting time:** nearest-rank 95th percentile of passenger waiting times.
- Pickup/drop-off timestamps are measured when doors are fully open; handling
  and closing continue afterward.
- **Simulation duration:** elapsed simulated time including the final drain.

The [benchmarking methodology](docs/Benchmarking_Methodology.md) explains
the comparison protocol and aggregation in more detail.

## Testing and benchmark reproduction

With the dependencies installed and the local native allocator compiled,
run the regression suite:

```cmd
py -m unittest discover -s tests -v
```

The equivalent on Linux is `python -m unittest discover -s tests -v` with the
project environment activated. The recorded submission verification reported
14 passing tests; see the [testing strategy](docs/Testing_Strategy.md).

Reproducing the research is not required for normal simulator use. The
Windows batch launchers, Python experiment runners, training tools and
building fixtures are in [research/](research/README.md).

For example, preview the full final benchmark's workload count without
starting a simulation:

```cmd
py -m research.final_benchmark --plan-only
```

Run a smaller final-benchmark subset (one building and seed), or the entire
benchmark:

```cmd
research\run_final_benchmark.bat --buildings tower --seeds 64
research\run_final_benchmark.bat
```

On Linux, use `python -m research.final_benchmark` with the same flags
instead of the Windows batch script. The complete default grid is 180
comparisons (1,800 individual simulations) and is intended for longer runs.

For a paired PC/ESP32 comparison of the final algorithm:

```cmd
research\run_esp32_benchmark.bat 192.168.1.100 --algorithms alg_soft_age_adaptive
```

Or, on Linux:

```bash
python -m research.esp32_benchmark 192.168.1.100 --algorithms alg_soft_age_adaptive
```

Preserve completed research outputs and source revisions. When source,
configuration or model files change, use a new study directory to avoid
mixing results from different builds. Raw session logs, native executables,
firmware build outputs, Wi-Fi credentials and generated training datasets
are excluded from Git.

## Final algorithm and research results

[**Soft Age Adaptive — full explanation**](docs/algorithms/soft_age.md)
describes the final method in detail, including the dispatch score, motion
estimate, insertion search, LOOK strategy, age-bonus equation, pseudocode,
worked example, complexity, limitations and physical-board validation.
The [complexity analysis](docs/algorithms/Complexity_Analysis.md) compares
time and space bounds for all 22 controllers, including assignment, route
planning, boarding and the bounded insertion search.

The final PC study used ten algorithms, ten buildings, six workload conditions
and three seeds: 180 comparisons, 1,800 simulations and 291,700 completed
journeys. Soft Age Adaptive obtained mean AWT **42.53 s** and mean AJT
**65.27 s** (equal-weight session means). Its AJT was 78.08% lower than
the original baseline and only 0.14 s lower than ordinary Adaptive.
Other controllers were better on particular workloads or tail metrics.

The physical ESP32 validation completed 367 requests per platform across
four workloads. Three hardware/PC pairs had identical passenger events and
stops. The tower case had a documented insertion-order discrepancy; the
down-peak case recorded five matching soft-age direction switches. Neither
study establishes universal optimality, exact platform equivalence or a hard
real-time guarantee.

Read the [chronological research process](docs/research/Research_Process.md)
for the motivation, findings and follow-up decisions behind each experiment.
See the [final PC results](docs/research/Final_Benchmark_Results.md),
[hardware validation](docs/research/Soft_Age_ESP32_Validation.md) and
[conclusion](docs/Conclusion.md) for the full evidence.

## Repository structure

```text
I2SE_Ex3/
├── main.py                    # Simulator entry point and terminal arguments
├── allocation_algorithm/
│   ├── native/                # Shared C++ core, policies and native entry point
│   ├── allocator_server.py    # Local TCP/JSON to C++ process adapter
│   └── discovery.py           # Registered algorithms and executable lookup
├── request_generator/         # Arrival generation, traffic and CSV server
├── simulator/
│   ├── ui/                    # 3D renderer, camera and GUI controls
│   └── ...                    # Motion, orchestration, sessions and profiling
├── shared/                    # Protocol, configuration schema and validation
├── config/                    # Default building and parallel simulation limit
├── esp32/                     # PlatformIO firmware and Wi-Fi adapter
├── research/
│   ├── buildings/             # Benchmark building configurations
│   └── ...                    # Experiment launchers, training and evaluation tools
├── tests/                     # Automated regression and integration tests
└── docs/
    ├── algorithms/            # Algorithm design and final controller explanation
    ├── research/              # Research methods and benchmark reports
    └── ...                    # Assignment design, contract, testing and conclusion
```

The main README and research/README are the only README files; detailed
guides and reports live under docs/. Runtime session folders and compiled
files are generated locally and ignored by Git. The source code, research scripts and recorded reports stay in
their existing directories to preserve reproducibility.

## Documentation

The assignment design, detailed guides and research evidence are grouped here.
The research guide links each experiment to its protocol and results.

| Document | Purpose |
| --- | --- |
| [Problem definition](docs/Problem_Definition.md) | Optimization objective, passenger journeys and constraints. |
| [High-level design](docs/High_Level_Design.md) | Component responsibilities and architecture. |
| [Low-level design](docs/Low_Level_Design.md) | Class abstractions, interfaces and methods. |
| [Contract](docs/CONTRACT.md) | Configuration and communication contract. |
| [Final algorithm: Soft Age Adaptive](docs/algorithms/soft_age.md) | Detailed selected policy, equations, examples and validation. |
| [Algorithm catalog](docs/algorithms/Algorithm_Overview.md) | All available allocation methods and associated design documents. |
| [Complexity analysis](docs/algorithms/Complexity_Analysis.md) | Time and space complexity of all 22 implemented algorithms. |
| [Configuration reference](docs/Configuration.md) | Building parameters and JSON fixtures. |
| [ESP32 setup](docs/ESP32_Setup.md) | Hardware installation, Wi-Fi, firmware and terminal instructions. |
| [Testing strategy](docs/Testing_Strategy.md) | Regression, simulation and hardware validation. |
| [Benchmarking methodology](docs/Benchmarking_Methodology.md) | Metrics and reproducibility. |
| [Research process](docs/research/Research_Process.md) | Chronological account of the research, decisions and final algorithm selection. |
| [Research guide](research/README.md) | Experiment index, results, commands and parameter grids. |
| [Conclusion](docs/Conclusion.md) | Final selection, hardware findings and limitations. |

## Troubleshooting

| Symptom | Suggested check |
| --- | --- |
| `py`, `python3` or `g++` is not recognized | Install the missing tool or correct PATH. On Windows verify the MinGW-w64 path and Python launcher. |
| `ModuleNotFoundError: jsonschema` | Install the requirements using the same interpreter which runs `main.py`. |
| Native allocator is missing or reports an unknown algorithm | Compile the current shared C++ source and ensure the executable is in the native build directory. For ESP32, upload compatible firmware. |
| CMake cannot run `nmake` | Use the direct g++ build or a configured Visual Studio toolchain. |
| Slow graphics or simulation | Reduce rendering load by disabling anti-aliasing/shading; use headless mode for benchmarks. |
| GUI run does not produce a finished benchmark | Stop requests and let all passengers reach their destinations before closing. |
| ESP32 is not detected or does not connect | See the [ESP32 troubleshooting section](docs/ESP32_Setup.md#troubleshooting); check the actual IP and port 8765. |

This project is a software simulation and microcontroller allocation
prototype for research and education. It does not control real elevator
safety-critical hardware.
