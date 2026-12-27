# I2SE_Ex3 — Smart elevator allocation

End-to-end destination dispatch system with a configurable building simulator,
an independent request generator and a shared C++ allocation core. The
allocator runs either on the PC or on an ESP32-S3 over Wi-Fi.

The final PC benchmark selected **Soft Age Adaptive**
(`alg_soft_age_adaptive`) as the best overall observed method. All earlier
algorithms remain available for comparison. See the
[PC results](docs/research/Final_Benchmark_Results.md),
[ESP32 validation](docs/research/Soft_Age_ESP32_Validation.md) and
[conclusion](docs/Conclusion.md).

## Installation

Requires Python 3.10+, Tkinter for the desktop GUI, a C++17 compiler and
CMake 3.16+ (or MinGW g++). Run from the project root:

```cmd
py -m pip install -r requirements.txt
py -m pip install -r requirements-gui.txt
cmake -S allocation_algorithm/native -B allocation_algorithm/native/build
cmake --build allocation_algorithm/native/build --config Release
```

The GUI requirements are optional; Pillow enables anti-aliasing. For an
existing MinGW g++ installation, the native executable can also be built
directly instead of using CMake:

```cmd
if not exist allocation_algorithm\native\build mkdir allocation_algorithm\native\build
g++ -std=c++17 -O2 allocation_algorithm/native/main.cpp -o allocation_algorithm/native/build/elevator_allocator.exe
```

On Linux use `python3` in place of `py`, and the CMake commands with a
compatible compiler. Rebuild the native executable when C++ source changes.

## Run the simulator

```cmd
py main.py
py main.py alg_soft_age_adaptive
py main.py alg_soft_age_adaptive alg_adaptive alg_look
py main.py all
```

With no algorithm specified, the GUI opens a selector. Explicit names allow
side-by-side comparisons using identical requests and independent simulators.
`all` selects the first registered algorithms alphabetically, up to
`config/simulator.json`'s limit (10 by default). It does not necessarily include
the final selected algorithm; specify its name explicitly.

The 3D view is a schematic orthographic cutaway. Drag left to rotate, drag
right to pan, scroll to zoom, or select Fit 3D / Front view. Inspect waiting
passengers by selecting a floor. Each car shows capacity, state and served
floors. Speed (0.25×–16×), pause, Stop requests & drain, anti-aliasing and
shading are synchronized across windows in one comparison. Cameras remain
independent; the actual speed display reports real measured pacing.

Headless mode runs without rendering or wall-clock pacing:

```cmd
py main.py alg_soft_age_adaptive alg_look --headless 1800 --rate 0.08 --seed 42
py main.py alg_soft_age_adaptive --config research/buildings/highrise_zoned.json --traffic-pattern up_peak
```

`--headless` specifies the simulated request-generation duration in seconds;
the simulator then drains all remaining passengers. `--rate` is requests per
simulated second (default 0.18). Patterns: mixed (default), uniform, up_peak,
down_peak. The seed defaults to the building configuration. Use
`--progress-interval` to configure headless progress messages and `--output`
to choose a different results directory.

## ESP32

Open `esp32/` in PlatformIO. Copy `include/wifi_credentials.example.h` to
`include/wifi_credentials.h` and enter your credentials locally (never commit
them). The adjacent allocation_algorithm folder must remain in place because
both platforms use the same C++ core.

```cmd
cd esp32
pio run --target upload
pio device monitor
```

Return to the repository root and use the IP reported by the serial monitor:

```cmd
py main.py alg_soft_age_adaptive --esp32 192.168.1.222
```

One board supports one session at a time; multi-algorithm comparisons use the
local PC. The instrumented firmware supports all registered algorithms and
selects the requested one before configuration. For physical-board profiling
and reproduction see [research/README.md](research/README.md).

## Output

Each run creates a fresh `sessions/session_x/`, with subfolders per algorithm
when comparing multiple methods.

| File | Contents |
| --- | --- |
| `requests.csv` | Seeded time, source and destination requests |
| `output.csv` | Assignment, pickup and dropoff events, including elevator IDs |
| `stops.csv` | One line per actual elevator stop, including empty stops |
| `benchmark.json` | Waiting, riding, journey, maximum and p95 waiting times, passenger counts and duration |
| `diagnostics.csv` | Sampled car states and event transitions |
| `metadata.json` | Effective configuration, seed, platform and source provenance (session root) |
| `policy_stats.json` | Routing decisions for hybrid/adaptive algorithms |
| `esp32_profile.json` | Optional ESP32 operation, memory and network measurements |

The parallel session root contains its own shared requests, metadata and
aggregate benchmark. Files documenting completed results are written after
generation stops and the system drains. Runtime sessions are ignored by Git.

## Repository structure

| Directory | Responsibility |
| --- | --- |
| `allocation_algorithm/` | Shared C++ allocation engine and PC transport adapter |
| `request_generator/` | Seeded request stream and CSV output |
| `simulator/` | Car physics, shared-session orchestration and 3D UI |
| `esp32/` | Wi-Fi firmware and profiling |
| `shared/` | JSON schema, validation and transport |
| `config/` | Default building and simulator configuration |
| `research/` | Experiment launchers, training tools and building fixtures |
| `tests/` | Automated regression and integration tests |
| `docs/` | Assignment design documentation and research reports |

## Documentation and verification

- [Problem definition](docs/Problem_Definition.md)
- [High-level design](docs/High_Level_Design.md)
- [Low-level design](docs/Low_Level_Design.md)
- [Shared class contract](docs/CONTRACT.md) and [JSON schema](shared/elevator-contract.schema.json)
- [Selected allocation algorithm](docs/algorithms/soft_age.md)
- [Testing strategy](docs/Testing_Strategy.md)
- [Research index](docs/research/README.md)
- [Reproducing experiments and training](research/README.md)
- [Conclusion](docs/Conclusion.md)

The developer reported all 14 automated tests passing on the submission
revision. After building the native allocator, reproduce them from the project root:

```cmd
py -m unittest discover -s tests -v
```

Historical experiments and the final benchmark refer to the source revisions
recorded in their metadata. Preserve those outputs and use a new study
directory if the code has changed. Do not commit native builds, ESP32 build
outputs, credentials, runtime sessions or generated training traces.
