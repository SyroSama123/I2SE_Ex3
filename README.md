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

`alg_1`, `alg_linear`, `alg_nearest`, `alg_scan`, `alg_look`, `alg_eta`, `alg_insertion`, `alg_standby_greedy`, `alg_standby_linear`, `alg_standby_exp`, `alg_standby_quadratic`, `alg_standby_clean`, `alg_standby_look`. The native core and discovery registry define the supported algorithms. `py main.py` opens the selector. `py main.py alg_1 alg_look` compares two algorithms. `py main.py all --headless 300` compares up to the configured limit (10 by default), with a shared request stream and independent simulation states. `--rate 0.5` changes arrivals per second; `--config PATH` selects a building. Stop requests and drain to finalize results under `sessions/`. The maximum number of parallel local sessions is configured in `config/simulator.json`.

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

All thirteen algorithms are selectable without reflashing after this firmware update. One ESP32 session at a time; parallel comparisons remain local. The board receives `select` before `config`, and reports whether dynamic boarding is supported. The existing JSON contract payloads are unchanged. ESP32 mode filters duplicate floor updates; advanced algorithms also track remaining route length. Standby empty-plan caches are invalidated on every new request. Wi-Fi power saving is disabled; optional `set ELEVATOR_RPC_PROFILE=1` reports RPC timings on Windows CMD.

## Tests

After building the native executable, run `py -m unittest discover -s tests -v`. See `docs/CONTRACT.md`, `docs/Benchmarking_Methodology.md`, and `docs/algorithms/`. SCAN turnaround stops currently open doors. Passenger weight is modeled as 75 kg capped by car capacity, as before. No physical ESP32 validation is included in this release.

Parallel sessions write a root `benchmark.json` after all algorithms finish, containing individual metrics, rankings, best algorithms and improvements against alg_1 when present. See `docs/algorithms/advanced.md`.

## Reproducible experiments

Use `--seed 42` to override the configuration seed, and `--progress-interval 5` for headless progress messages every five real seconds (0 disables messages). Run the same command with different seeds to obtain independent request sequences. For example:

```cmd
py main.py alg_eta alg_standby_quadratic alg_standby_clean alg_look alg_standby_look --headless 1800 --rate 0.05 --seed 42
```

Each CLI/GUI session saves `metadata.json` with the effective configuration, requested duration, actual stop time, rate, platform, Git revision (when available), tracked-file dirty status and source hashes. The metadata is marked completed only after all simulations finish. Hashes describe source files, not the compiled executable or firmware. Each algorithm writes `diagnostics.csv` with approximately one-second samples and phase/occupancy/target changes, including standby starts and door-free arrivals. These are sampled simulator observations, not exact event timestamps or allocator-internal scoring logs. Direction is the current motion direction; idle duration and direction changes can be estimated from these observations. Parallel reports retain existing rankings and add `tied_rankings` and `best_ties` (exact numeric equality). The parallel limit remains 10. The new standby modes require rebuilding the native executable and reflashing the ESP32 before use.
