# Adaptive scheduling

The experimental controllers use the same request assignment rule and passenger
state. They differ only in how they choose the next stop. The original
`alg_insertion` and `alg_look` remain available, since the new implementations
are not identical to those earlier algorithms.

| Algorithm | Next-stop strategy |
|---|---|
| `alg_hybrid_insertion` | Always use bounded insertion |
| `alg_hybrid_look` | Always use directional routing |
| `alg_adaptive` | Select using a simple workload rule |
| `alg_nn_adaptive` | Select using a trained neural network |

## Assignment

Every incoming request is assigned to an elevator that serves both its source
and destination. The assignment cost for a compatible elevator is

```text
estimated remaining travel to its committed stop
+ door time if travelling to a committed stop
+ travel from that stop (or current floor) to the pickup floor
+ (number of waiting and onboard passengers / effective capacity) * cycle estimate
```

The cycle estimate is the travel time between the elevator's own lowest and
highest served floors, plus two door cycles and two mean passenger handling
times, with a minimum of one second. Travel estimates use the configured speed
and acceleration. Effective capacity accounts for both the person limit and
the simulator's modeled passenger weight. This score is an approximation, not
an exact pickup ETA. Equal scores are resolved by elevator identifier.

## Routing policies

**Bounded insertion.** Start with the drop-offs of onboard passengers ordered
by distance from the current floor. Consider the first five waiting requests
in assignment order. For each request, try inserting its pickup and drop-off at
all ordered pairs of route positions. Merge adjacent stops on the same floor,
discard routes that exceed capacity, and select the candidate with the lowest
sum of estimated remaining passenger completion times. Search stops when the
route reaches 16 stops before the next insertion; onboard passengers are still
served even if there are more than 16 distinct destinations. Send only the
first stop to the simulator; recompute the rest at the next decision. Requests
outside the search horizon stay in the waiting queue.

**Directional routing.** Continue in the current direction toward the nearest
onboard destination or eligible pickup. If there is no suitable stop ahead,
turn toward outstanding work, including opposite-direction calls. At a stop,
unload passengers first, then board waiting passengers heading in the selected
direction until capacity is reached. Unlike the linear testing algorithm,
this policy need not stop at every floor.

The policies use the configured set of served floors, including noncontiguous
sets. Neither adds elevator restrictions to the building configuration.

## Switching

`alg_adaptive` prefers insertion when the number of assigned waiting requests
is at most two, or when it is at most five and at most half the effective
capacity, with current occupancy at most half the capacity. Otherwise it uses
directional routing. These thresholds are a deliberately simple heuristic for
comparison, not an empirically optimal rule.

`alg_nn_adaptive` evaluates the trained model described in
[Learning experiments](../research/Learning_Experiments.md). A sigmoid output
of at least 0.5 selects insertion; otherwise it selects directional routing.

Both choose a policy independently for each car at each new stop. Once a stop
is committed, the chosen policy stays fixed through boarding. The controller
retains one shared list of waiting passengers and one shared list of onboard
passengers, so switching strategies does not change assignments or remove
pending drop-offs. At insertion stops, only the planned pickups are admitted;
at directional stops, newly arrived compatible passengers can board if they
were already assigned to that car and their arrival timestamp is no later
than the door-opening timestamp.

The simulator writes `policy_stats.json` for each of these four algorithms
(and for the later traffic, hard-age and soft-age variants).
It gives the count of insertion and directional stop decisions per elevator,
not the number of passengers carried by either policy. Empty idle polls do
not count.

## Implementation

`allocation_algorithm/native/hybrid.h` contains the shared routing logic and
feature extraction. `core.h` integrates the four modes with the old algorithms.
`learned_model.h` contains the generated C++ model. Both native PC execution
and ESP32 firmware include the same headers. Python is only used for offline
training and the existing simulator/transport.

The bounded search reduces the maximum route searched by insertion. It does
not cap the actual number of waiting passengers, and the system still needs
memory to store requests. No real-time firmware performance guarantee or
global optimality claim is made. The later [physical-board comparison](../research/ESP32_Benchmark_Results.md) evaluated the relevant adaptive policies, and the [selected Soft Age Adaptive validation](../research/Soft_Age_ESP32_Validation.md) examined the final extension.

See [Complexity analysis](Complexity_Analysis.md) for the detailed time
and space bounds for this method and the remaining controllers.
