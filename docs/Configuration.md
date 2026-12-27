# Simulation configuration

The simulation accepts a JSON building configuration through
`main.py --config PATH`. The default is [`config.json`](../config/config.json).
The separate [`simulator.json`](../config/simulator.json) file contains the maximum number
of simultaneous algorithm comparisons.

Both the PC and ESP32 allocator receive the same building configuration.
The structure is defined in the [shared JSON schema](../shared/elevator-contract.schema.json)
and validated by `shared/common.py`. The loader additionally checks nonempty
floor ranges, unique car IDs, service-floor subsets, initial floors, the
explicit lobby and handling-time bounds. The allocation adapters do not
independently enforce every cross-field constraint. The JSON structure does not depend on
a particular allocation algorithm.

## Building parameters

| Field | Meaning |
| --- | --- |
| `seed` | Integer random seed for the request generator and simulator handling samples. |
| `building.name` | Building name shown in the interface. |
| `building.address` | Optional descriptive address. |
| `building.floors` | Building floor set. Use an inclusive range or a list of distinct floor numbers. |
| `building.metadata` | Optional building type, lobby floor, occupants, timezone and notes. |
| `building.elevators` | Non-empty list of elevator configurations. |

Floor sets can be written as `{"min": -2, "max": 20}` or as an explicit
list such as `[-2, 0, 5, 10]`. Nonconsecutive service floors and negative
floor numbers are supported. Each elevator's served floor set must be a
non-empty subset of the building's floors. An explicitly specified lobby must be a building floor. Set
`metadata.lobby_floor` explicitly: without it, mixed traffic uses floor 0
(even if absent), while peak modes use the lowest building floor.

The building name, address, occupant count and timezone are descriptive;
the arrival rate and traffic mode are controlled by the simulator arguments,
not automatically derived from the occupant count.

## Elevator parameters

| Field | Meaning and units |
| --- | --- |
| `id` | Unique car identifier. |
| `floors` | Floors served by the car (range or explicit list). |
| `initial_floor` | Starting floor, which must be served by the car. |
| `max_persons` | Maximum number of people. |
| `max_weight_kg` | Maximum modeled load, in kg. |
| `max_speed_floors_per_s` | Maximum speed, in floors per second. |
| `acceleration_floors_per_s2` | Acceleration/deceleration, in floors per second squared. |
| `door_open_s` | Duration of opening the doors, in seconds. |
| `door_close_s` | Duration of closing the doors, in seconds. |
| `boarding_time_s.mean` | Mean handling time per boarding or unloading passenger, in seconds. |
| `boarding_time_s.std` | Standard deviation of handling time, in seconds. |
| `boarding_time_s.min` | Lower bound for each sampled handling time, in seconds. |

The simulator uses nominal passenger weight of 75 kg (capped at the car's
weight limit). The effective capacity is the smaller of the person limit
and `max(1, floor(max_weight_kg / 75))`.

Handling time is drawn separately for each boarding/unloading passenger
using a Gaussian distribution with the specified mean and standard deviation;
each draw is bounded below by the configured minimum. A larger group has
more handling-time samples and therefore a greater expected handling time.
This is a simplified simulation model.

## Example

Save a new file, e.g. `config/my_building.json`, without modifying the
original benchmark fixtures:

```json
{
  "seed": 42,
  "building": {
    "name": "Example building",
    "floors": {"min": 0, "max": 5},
    "metadata": {"building_type": "residential", "lobby_floor": 0},
    "elevators": [
      {
        "id": "E1",
        "floors": {"min": 0, "max": 5},
        "initial_floor": 0,
        "max_weight_kg": 450,
        "max_persons": 6,
        "door_open_s": 2.0,
        "door_close_s": 2.0,
        "max_speed_floors_per_s": 1.0,
        "acceleration_floors_per_s2": 0.4,
        "boarding_time_s": {"mean": 1.0, "std": 0.2, "min": 0.3}
      }
    ]
  }
}
```

Run from the project root:

```cmd
py main.py alg_soft_age_adaptive --config config/my_building.json --rate 0.08 --seed 42
```

Use `python` instead of `py` in the activated Linux environment.

The generator selects distinct feasible direct source–destination pairs across
all cars' service ranges. There is no transfer routing. If no car serves two
different floors, no trips can be generated. The building may still be valid
under the schema. Adding an express
elevator with sparse served floors does not require an algorithm change.

## Supplied benchmark buildings

The original fixtures are intentionally kept in
[`research/buildings/`](../research/buildings/) because the experiment
scripts and recorded configurations reference them. They can also be used for
interactive simulation:

```cmd
py main.py alg_soft_age_adaptive --config research/buildings/highrise_zoned.json
```

See [building generalization](research/Building_Generalization.md)
and the [final benchmark protocol](research/Final_Benchmark.md).

## Parallel simulation settings

The supplied [simulator.json](../config/simulator.json) contains:

```json
{
  "max_parallel_algorithms": 10
}
```

The limit must be a positive integer. It applies to positional algorithm
lists and the `all` selector. Increasing it increases host workload;
it does not change any building or allocation parameter.
