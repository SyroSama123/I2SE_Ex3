# Elevator Allocation System

Python 3.10+; install `python -m pip install -r requirements.txt`, then run `python main.py`. Tkinter is needed for GUI only (Fedora: `sudo dnf install python3-tkinter`). Headless: `python main.py --headless 120 --output run`.

Three independent processes: `simulator/`, `request_generator/`, `allocation_algorithm/`. The simulator launches the other two automatically, using local TCP. The generator flushes requests.csv before acknowledging each clock advance; the simulator reads newly appended CSV rows. All components use simulated seconds. Stop requests & drain closes the generator and finishes all scheduled trips before writing output.csv and benchmark.json. Passengers share a neutral waiting area with destination labels; internal final assignments remain as required by the contract.

## ESP32 migration
Run `python -m allocation_algorithm.allocator_server --port 8765` in one terminal and `python main.py --allocator-host 127.0.0.1 --allocator-port 8765` in another. Later replace the server with ESP32 firmware and use its WiFi IP address. The current server binds localhost only. No firmware is included.

TCP protocol: UTF-8 newline-delimited JSON, one request and one reply per operation. Request envelope is `{"op":"request","payload":{...}}`; response envelope is `{"result":...}` or `{"error":"..."}`. These envelopes are transport extensions, not changes to the supplied contract. Operations: config (SimulationConfig, returns null), request (Request, returns Response), state (ElevatorState, returns null), plan (elevator ID string, returns list of [floor, dropoff Request list, pickup Request list]), complete (object with elevator_id and requests, returns null). The allocator controls routes through plan; simulator executes physical movement. Generator RPC is internal: config (config, path, rate), advance (simulation time), stop (null). All return null.

Baseline allocator uses FIFO batches sharing an origin and nearest destination ordering. Capacity is reserved before dispatch, so no full-car rejection occurs under this allocator; retry handling for arbitrary external algorithms is not implemented. Passenger weight is assumed to be 75 kg capped at the car limit. External route plans are trusted, not fully validated. RPC is synchronous, so a slow or disconnected external controller can interrupt the simulation; no reconnect or authentication yet. Seed reproducibility is implementation-specific. GUI has not been visually tested.

Original contract (`docs/CONTRACT.md`) and schema (`shared/elevator-contract.schema.json`) are included unchanged. CSV logs use the door-open timestamp for pickup/dropoff as required.

## Project layout

- `main.py`: application entry point and GUI.
- `simulator/`: simulation engine and component clients.
- `request_generator/`: CSV generation and server.
- `allocation_algorithm/`: allocation logic and server.
- `shared/`: contract validation and TCP transport.
- `config/config.json`: building configuration.
- `docs/`: original contract.
- `sessions/`: numbered session directories (created at runtime).

## Benchmarking and session results

Each launch creates a fresh `session_1`, `session_2`, etc. inside `sessions/` (or the directory supplied with `--output`). Existing results are never overwritten. Each completed session contains `requests.csv`, `output.csv`, and `benchmark.json`.

Average Waiting Time (AWT) is the arithmetic mean of pickup time minus request time, in simulated seconds, over passengers already picked up. The GUI updates this counter at pickup; it displays N/A before the first pickup. The final benchmark stores the unrounded AWT, pickup count, total waiting time and simulation duration. A completed session with no pickups records JSON null for AWT. Use Stop requests & drain to finalize results; closing the window early leaves an incomplete session with no final benchmark or output CSV. Headless runs finalize automatically.

## Selecting an allocation algorithm

On normal startup, choose an algorithm from the dropdown before a session starts.
The original allocator is now `allocation_algorithm/alg_1.py`. Add `alg_2.py`,
`alg_3.py`, etc. to that folder; the simulator discovers these automatically.
Each module must expose an `Allocator(config)` class with `allocate(request)`,
`update(state)`, `plan(elevator_id)` and `complete(elevator_id, requests)` methods
using the existing protocol. The original `allocator.py` remains a compatibility import.

Use `python main.py --algorithm alg_1` to bypass the selector, or
`python main.py --headless 120 --algorithm alg_1` for benchmarking. Headless
runs default to alg_1 (or the first available plugin if absent). The benchmark
records the selected algorithm. External controllers bypass local selection;
choose their algorithm on the server, e.g. `python -m allocation_algorithm.allocator_server --port 8765 --algorithm alg_1`.

## Parallel algorithm comparison

Run `python main.py alg_1 alg_linear` (or any number of distinct discovered
algorithm names up to the limit). The default maximum is 10; change
`max_parallel_algorithms` in `config/simulator.json`. This separate application
configuration keeps the building contract unchanged. Positional names also work
with `--headless 120`. Single-algorithm selection and external allocator mode
remain available; parallel mode supports local algorithms only.

Run `python main.py all` to select every discovered `alg_*.py` module in
alphabetical order, up to `max_parallel_algorithms`. If more modules exist,
the first N are selected and the skipped names are printed in the terminal.
Use `python main.py all --headless 120` for headless comparison. The `all`
keyword must be used alone and requires local allocators.

One generator process produces the original request stream. The coordinator
advances all simulations in lockstep during generation, with independent allocator
processes and independent elevator state. Each window is titled `<algorithm>
simulation`; the active algorithm is also displayed in the top-right toolbar
(in single and parallel modes). External allocator mode is labelled as such
because the remote algorithm name is not known. Speed, pause and stop controls are shared. Stop or close any window
while running to stop generation and drain all simulations. Each finishes at its
own simulation time. After completion, closing the main window exits the app.

A comparison creates `sessions/session_x/requests.csv` and one subdirectory per
algorithm containing an identical `requests.csv`, its own `output.csv`, and
`benchmark.json`. Single runs retain the original flat session layout.

## ESP32-S3-Zero allocation mode

The simulator and request generator remain on the PC. The ESP32 firmware ports
`alg_1` and implements the existing newline-delimited JSON RPC on TCP port 8765.
Open `esp32/` as a PlatformIO project in VS Code. Copy
`include/wifi_credentials.example.h` to `include/wifi_credentials.h`, enter your
2.4 GHz Wi-Fi credentials, upload, and read the IP in the 115200 baud monitor.
The credentials file is ignored by Git. Use a trusted local network; RPC is
not authenticated or encrypted.

Run `python main.py alg_1 --esp32 192.168.1.105` (replace the IP), or choose
ESP32 in the startup dialog and enter its IP. For headless operation append
`--headless 120`. PC mode remains `python main.py alg_1` or `python main.py all`.
Only alg_1 is currently implemented in firmware; one ESP32 session at a time.
Mixed PC/ESP32 parallel comparisons are not yet supported. Building configuration
is received at runtime; available memory and the 64 KiB RPC line limit constrain
maximum workload. The firmware requires physical-board build and testing.

### ESP32 communication performance

ESP32 mode (`--esp32 IP`, including the GUI selection) suppresses repeated floor-only state updates and caches empty route plans until a new assignment arrives. This is specific to the current ESP32 `alg_1` implementation; other algorithms and generic external allocators retain their normal state and planning calls. TCP_NODELAY is enabled on Python sockets; firmware buffers JSON replies and disables Wi-Fi power saving (increasing power consumption). Re-upload firmware to apply those firmware-side changes.

To print per-operation RPC counts and mean round-trip times when a session closes, enable profiling in Windows CMD:

```cmd
set ELEVATOR_RPC_PROFILE=1
py main.py alg_1 --esp32 192.168.1.222 --headless 60
set ELEVATOR_RPC_PROFILE=
```

Replace the IP with the board's current address. The regression test (`python -m unittest discover -s tests -v`) compares the optimized call policy against the original using the local Python alg_1 implementation; physical ESP32 timing must be measured separately.
