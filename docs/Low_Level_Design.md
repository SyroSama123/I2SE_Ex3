# Low-level design

This describes the implemented public interfaces. Python classes use normal
dynamic types; parameter names below follow the source. C++ code is shared
between the PC and ESP32. Data formats are defined in the
[contract](CONTRACT.md) and [schema](../shared/elevator-contract.schema.json).

## Class relationships

```mermaid
classDiagram
    class Comparison
    class Simulator
    class Car
    class Feed
    class CsvGenerator
    class RemoteAllocator
    class Client
    class RequestGenerator
    class NativeAllocator
    class ElevatorAllocator
    class Core
    class Elevator
    class Job
    class Stop
    class SimulationController
    class SimulationWindow
    class BuildingCanvas
    Comparison *-- Simulator
    Comparison *-- CsvGenerator
    Comparison *-- Feed
    Simulator *-- Car
    Simulator --> RemoteAllocator
    Simulator --> Feed
    Simulator --> CsvGenerator
    RemoteAllocator *-- Client
    CsvGenerator *-- Client
    Client ..> RequestGenerator : generator server
    Client ..> NativeAllocator : PC RPC
    Client ..> ElevatorAllocator : ESP32 RPC
    NativeAllocator ..> Core : native executable
    ElevatorAllocator *-- Core
    Core *-- Elevator
    Elevator o-- Job
    Elevator o-- Stop
    Stop o-- Job
    SimulationController --> Comparison
    SimulationController *-- SimulationWindow
    SimulationWindow --> Simulator
    SimulationWindow *-- BuildingCanvas
```

## Request generation

| Class and file | Main parameters / state | Public methods |
| --- | --- | --- |
| `RequestGenerator` — request_generator/generator.py | `config, path, rate=0.18, traffic_pattern="mixed"`; seeded RNG, feasible pair list, next arrival time, CSV writer | `advance(time)`: write and return all newly due requests (the TCP generator server acknowledges the command; the adapter reads the flushed CSV); `stop()`: stop arrivals and close CSV; `traffic_weight(source, destination, phase)`: mixed-traffic weight |
| `CsvGenerator` — simulator/interfaces.py | `config, path, rate, traffic_pattern="mixed"`; generator client, CSV reader, active flag | `advance(t)`: request advancement and read new rows; `stop()`: stop server and close files |
| `Feed` — simulator/parallel.py | `path`; active flag, current batch and CSV writer | `publish(batch)`: copy/write requests; `advance(t)`: consume batch; `stop()`: close writer |

Arrivals follow exponential interarrival times with the configured positive
rate. Each pair has distinct source/destination and can be served by at least
one car. The mixed pattern changes its lobby weighting every 120 simulated
seconds; peak patterns prefer lobby trips with approximately 80% probability
when both preferred and other trips are possible.

## Simulation and sessions

| Class and file | Main parameters / state | Public methods and properties |
| --- | --- | --- |
| `Car` — simulator/simulator.py | `e` elevator configuration; position, target, phase, onboard list, route, phase deadline | `move(t)`: compute travel profile; `position(t)`: update continuous position and reported floor |
| `Simulator` — simulator/simulator.py | `config, folder, rate, host, port, algorithm, generator, optimize_esp32, allocator`; cars, waiting map, event/stop logs and metrics | `step(dt=0.05)`: process due arrivals and advance car phases; `state(car)`: report state; `log(request, elevator_id, event, floor, at=None)`: record passenger events; `stop()`: stop generator; `average_waiting_time`: current AWT; `diagnostic(car, event)`, `close_diagnostics()` |
| `Comparison` — simulator/parallel.py | `config, folder, names, rate, host, port, optimize_esp32=False, traffic_pattern="mixed"`; source, feeds, simulators, comparison clock and metadata | `step(dt=0.05)`: shared input and lockstep stepping; `stop()`: stop shared generation; `done`: all simulations finished; `write_benchmark()`: aggregate metrics; `close()`: cleanup |

`create_session(root)` in simulator/sessions.py reserves the next free
session directory. `main.py` validates CLI choices, loads configuration,
creates a comparison and runs either GUI or headless loop. One simulation
can finish earlier than the others; its metrics then remain fixed.

### Car state machine

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Moving: allocator returns stop
    Moving --> Opening: reach target floor
    Moving --> Idle: door-free standby arrival
    Opening --> Handling: doors fully open
    Handling --> Closing: unload / board completed
    Closing --> Moving: remaining committed stops
    Closing --> Idle: no remaining stops
```

With distance $d$, acceleration $a$, and max speed $v$, the travel
profile uses a ramp time $r=\min(v/a,\sqrt{d/a})$. A short journey
accelerates and decelerates without reaching max speed; a longer journey
adds a constant-speed segment. Total travel time is $2r+c$, where
$c=\max(0,(d-ar^2)/(ar))$ for positive distance, otherwise zero. The
simulator integrates acceleration, cruising and deceleration analytically.

At each door-open event passenger handling time is the sum of one clamped
Gaussian sample per boarding and unloading passenger. The samples use the
configured mean, standard deviation and minimum. The stop log records
arrival before opening; passenger event times use the end of door opening.

## Allocator interfaces

| Class and file | Main parameters / state | Public methods |
| --- | --- | --- |
| `RemoteAllocator` — simulator/interfaces.py | `config, host="127.0.0.1", port=None, algorithm="alg_1", select_remote=False`; client and elevator specs | `allocate(r)`, `update(s)`, `plan(i)`, `boarding(i, floor, t)`, `complete(i, requests)`, `close()` |
| `Client` — shared/transport.py | `port=None, script, host, script_args`; socket, streams, optional child process and timing metrics | `call(op, payload=None)`: RPC; `close()`; `start_profile()`, `profile_summary()`, `stop_profile()` |
| `NativeAllocator` — allocation_algorithm/allocator_server.py | `process, algorithm`; native executable pipe | `call(op, *args)`, `configure(config)`, `handle(op, data)` |
| `ElevatorAllocator` — esp32/include/allocator.h | `Core`, `PerformanceProfile` | `handle(const char* op, JsonVariantConst data, JsonDocument& reply)`, `observeHeap()` |

RPC is newline-delimited UTF-8 JSON over TCP. A call contains `op` and
`payload`; the response contains `result` or `error`. Calls are synchronous.
The ESP32 server listens on port 8765 and processes one connected client
at a time. The PC server binds to localhost and uses a dynamically assigned
port.

| Operation | Payload | Result |
| --- | --- | --- |
| `select` (ESP32) | Algorithm name | Acknowledgement (null); select policy before configuration |
| `config` | SimulationConfig object (allocator) | Acknowledgement (null); reset/configure allocator state |
| `algorithm` | null | Active algorithm name |
| `dynamic_boarding` | null | Boolean |
| `request` | Request object | `{request_id, elevator_id}` |
| `state` | ElevatorState object | Acknowledgement |
| `plan` | Elevator ID string | List of `[floor, drop_jobs, pick_jobs]` |
| `boarding` | `{elevator_id, floor, time_s}` | `[drop_jobs, pick_jobs]` |
| `complete` | `{elevator_id, requests}` (list of dropped Request objects) | Acknowledgement |
| `policy_stats` | null | Per-car routing counters |
| `ping`, `profile_start`, `profile_finish` (ESP32) | null | Respectively: `"pong"`, true on success, and the profiling summary object |

The generator server uses its own three RPCs: `config` with
`{config, path, rate, traffic_pattern}`, `advance` with a simulated time, and
`stop` with null. All acknowledge with null; request rows are delivered via
the flushed CSV. The PC allocator pipe encodes car and request identifiers
as hexadecimal UTF-8 strings; its internal text protocol is not the external
JSON contract. The current allocation core uses the reported floor and
remaining route length from `state`, not the full queue, persons, load or
state timestamp; hybrid boarding/requests maintain its passenger state.

The simulator checks that an assignment refers to the same request and
a car that serves both request floors. An example of a request to the
board (illustrative):

```json
{"op":"request","payload":{"request_id":"R00000001","time_s":5,"src":0,"dst":7}}
```

```json
{"result":{"request_id":"R00000001","elevator_id":"E1"}}
```

## Shared C++ allocation core

The main types in allocation_algorithm/native/elevator_types.h are
`Job` (id, time, src, dst), `Stop` (floor, drop list, pick list)
and `Elevator` (served floors, position, effective capacity, speed,
acceleration, door/handling estimates, waiting jobs, onboard jobs, previous
direction, active/committed stops and counters). `Elevator::serves(int f)`
checks membership in the sorted service-floor list.

| `Core` public method | Responsibility |
| --- | --- |
| `bool select(const std::string& name)`, `std::string name() const` | Select or inspect registered algorithm |
| `void reset()`, `bool add(Elevator car)` | Reset group state and register a configured car |
| `Elevator* find(const std::string& id)` | Resolve car ID |
| `Elevator* assign(Job job)` | Assign online call, or return nullptr if no compatible car |
| `std::vector<Stop> plan(Elevator& car)` | Return committed route or next stop |
| `Stop boarding(Elevator& car, int floor, double time)` | Decide current pickup/dropoff lists for dynamic boarding |
| `void state(Elevator& car, int floor, size_t remaining)` | Update estimated location and committed route progress |
| `void complete(Elevator& car, const std::string& id)` | Remove completed jobs in nondynamic policies |
| `bool dynamic() const` | Report dynamic boarding support |
| `const std::vector<Elevator>& elevators() const`, `double clock() const` | Inspect current group state / allocator event clock |

### Selected controller: Soft Age Adaptive

For compatible car $e$, let $f$ be its current floor, $u$ its active
target (or $f$ if idle), $C_e$ its estimated service cycle, $Q_e$ its
assigned-waiting count, $O_e$ its onboard count and $K_e$ its capacity.
The shared hybrid assignment rule estimates:

```math
\operatorname{cost}(e,i)=T_e(f,u)+D_e\mathbf{1}_{\text{active}}
 +T_e(u,s_i)+\frac{Q_e+O_e}{K_e}C_e
```

Here $T_e$ is estimated travel time from speed/acceleration, $D_e$ is
the combined door time, and $C_e$ is computed from the car's served span
and estimated door/handling times. The first travel term is zero when no
active stop exists. The minimum-cost compatible car wins, with elevator ID
as the tie-break.

Each time the car needs a stop, `hybrid::heuristic_insertion` selects
insertion when at most two passengers are waiting, or when at most five are
waiting, the waiting count is at most half capacity, and onboard count is
at most integer half capacity. Otherwise it selects LOOK.

Insertion initializes a feasible route with onboard dropoffs and tries
pickup/dropoff positions for at most five waiting jobs. It does not insert
more waiting jobs once the current route has at least 16 stops. It selects
the lowest predicted remaining journey sum for each insertion, respecting
capacity and pickup-before-dropoff, and commits only the first stop.
This is a bounded sequential heuristic, not exhaustive global optimization.

LOOK normally serves the closest suitable stop in its current direction,
turns when appropriate, and boards compatible passengers subject to capacity.
Only when the car is empty, soft age LOOK compares the normal and opposite
direction candidates. For a boardable group of size $n$ at floor $g$,
its estimated service cost is $(T_e(f,g)+D_e)/n+h_e$, with $h_e$ the
mean handling time. Given the oldest group's age $a$, its bounded bonus is
$0.5 C_e a/(a+C_e)$. The alternative wins only if the bonus gain exceeds
its nonnegative extra cost plus (0.1C_e). Ties keep ordinary LOOK.
Insertion and onboard LOOK remain unchanged.

The soft-age comparison scans the waiting queue a constant number of times:
linear time in its length, constant additional space for the candidate
comparison. Insertion remains more computationally expensive because it
evaluates multiple route positions and copies temporary routes. The entire
controller also stores waiting/onboard jobs, so its memory is not constant
under indefinitely increasing demand. The event clock updates on request
arrival and hybrid boarding, and may lag the simulator between these events.

See [soft age routing](algorithms/soft_age.md) for the full method and
[adaptive scheduling](algorithms/adaptive.md) for other policy variants.

## GUI and profiling

| Class | Main methods |
| --- | --- |
| `SimulationController(root, comparison, building)` | `run()`, `tick()`, `stop_all()`, `apply_graphics_settings()`, `refresh_views()` |
| `SimulationWindow(window, sim, building, controls, is_root)` | `update(force=False)`, `select_floor(floor)` |
| `BuildingCanvas(parent, building, sim, on_floor_selected)` | `render(force=False)`, `set_render_options(antialias, shading)`, `reset_view()`, `front_view()`, `select_floor(floor)` |
| `SimulationClock(step, speed=1.0, max_wall_backlog=1.0)` | `start(now)`, `observe(now)`, `set_speed(speed, now)`, `set_paused(paused, now)`, `consume_step()`, `step_due` |
| `ESP32Profiler(client)` | `finish()`: collect board operation timing, heap metrics and host RPC/ping latency |

The GUI classes are under simulator/ui/; ESP32Profiler is in
simulator/esp32_profiling.py. The clock uses wall time for pacing
but never changes the fixed simulation step. The optional raster backend
supersamples scene tiles for anti-aliasing; UI effects are independent of
allocation and event generation. Profiling is optional and does not alter
the native core's routing decisions.

The [complexity analysis](algorithms/Complexity_Analysis.md) explains the
computational costs associated with the C++ allocation core and its data
structures.
