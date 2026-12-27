# Age-sensitive routing

The multi-building benchmark showed that the adaptive heuristic generally
achieves low average waiting and journey times, but can leave individual
passengers waiting for a long time. The two neural selectors have similar
limitations. We want to find out whether explicitly prioritizing older
requests can reduce excessive waits without giving up too much throughput.

Two new allocation modes use the same priority mechanism:

- `alg_age_adaptive`: follows the existing adaptive insertion/LOOK
  heuristic until an overdue request needs attention.
- `alg_age_look`: follows fixed hybrid LOOK until an overdue request
  needs attention.

Keeping the two baseline routing policies and the elevator-assignment rule
unchanged allows the effect of the priority mechanism to be measured
separately. These are deterministic heuristics, not trained models.

## When to intervene

For an elevator, define an estimated service cycle:

```text
C = travel_time(lowest_served_floor, highest_served_floor)
    + 2 * (door_open_time + door_close_time)
    + 2 * mean_passenger_handling_time
```

This is the existing hybrid controller's cycle estimate, bounded below
by one second. It is not a measured or simulated round trip. The travel
time uses the configured maximum speed and acceleration.

Define the request age as the difference between the allocator's latest
observed simulated time and the original request timestamp. For an onboard
passenger this is total time since the request was made, not time spent
waiting on the floor. The priority threshold for the particular car is:

```text
T_priority = max(120 seconds, 3 * C)
```

The constants 120 and 3 are initial policy choices, not trained or
optimized values. The threshold depends on each elevator's served
floors, motion and handling parameters, rather than on hard-coded
building sizes or floor ranges.

The allocator's clock is advanced by incoming requests and boarding
notifications, as in the existing hybrid modes. Therefore priority age
is based on the latest observed event time; during a gap in events this
can lag the simulator's current time. No new simulator messages or
wall-clock measurements are required.

## Priority routing

For each car:

1. Find the oldest unresolved request among its waiting and onboard
   passengers. Compare original request timestamps and then request IDs
   to break ties deterministically.
2. If that request has not reached the threshold, use the mode's
   original routing policy.
3. If the oldest passenger is still waiting, prioritize travelling
   toward their source. If they are already onboard, prioritize their
   destination. Deliver onboard passengers at destinations directly
   along that path first.
4. If the car is full and there is no onboard destination along the
   path to an urgent pickup, stop at the nearest onboard destination
   to free capacity. Do not board new riders at that relief stop.
5. At the urgent pickup floor, reserve one place for the oldest
   passenger and fill the remaining available places with already
   waiting passengers going in the same direction. The pickup list
   is committed when planning the stop, so later arrivals cannot
   take the reserved seat.
6. Dropoff and relief stops admit no new passengers while the priority
   mechanism is active. After every stop, reconsider the oldest
   unfinished request and resume normal routing whenever there is
   no overdue request.

At the doors, the existing hybrid boarding logic performs dropoffs
before pickups, validates availability and enforces capacity. All
requests remain with the elevator selected by the shared hybrid
assignment rule, which checks that both source and destination are
served. No request is removed without boarding and completion.

The oldest unresolved request is considered even if it is already
inside a car; otherwise a stream of urgent pickups could keep
delaying the passengers who have already boarded. For ordinary
chronological request streams, overdue priority actions either
deliver an onboard passenger or advance service of the oldest
request. This provides a mechanism against indefinite deferral,
not a guarantee that waiting time will stay below the threshold.
Under overload, queues can still be long, and frequent priority
interventions can increase average journey time.

## Implementation

The priority mechanism lives in
`allocation_algorithm/native/age_sensitive.h`. A single stop is
committed at a time, using the existing C++ allocator and dynamic
boarding interface. The selection requires a linear scan of the
waiting and onboard jobs and at most a capacity-sized pickup list.
The underlying insertion or LOOK policy is unchanged when priority
is inactive. No model training or inference is added.

Both algorithms are registered in the PC and ESP32 allocator.
The `policy_stats` operation returns the three decision counts
(insertion, LOOK and priority) for the new modes; priority decisions
are counted separately from insertion even though they use the same
explicit-pickup boarding path. At the time of the original hard-priority experiment, the simulator's
statistics allowlist did not include these modes. That omission is corrected
with the addition of the soft age-based variants: subsequent sessions also
write `policy_stats.json` for the hard-priority algorithms.

## Evaluation

Rebuild the native allocator before use. Compare the two new modes to
their base policies and to the existing classical and neural policies
using the same requests. The batch file `research\run_age_experiments.bat`
defaults to three buildings (residential, tower and zoned high-rise),
two rates (0.08 and 0.18) and three fresh seeds (58, 59 and 60).
It runs eight algorithms, for 18 comparison sessions and 144
individual runs.

The single-elevator building is included because it exposed a
weakness of the earlier learned policies under heavy demand. The
tower provides continuity with previous experiments. The zoned
high-rise exercises an environment in which several controllers
performed well. The threshold is fixed before collecting results.
Other buildings can be selected through the batch arguments.

The main outcomes are average waiting and journey times, p95 and
maximum waiting time, and the occurrence of waits longer than 300
or 600 seconds. Compare each age-sensitive policy against its
corresponding base policy first. Lower tail metrics do not establish
an improvement if average journey times or threshold counts become
substantially worse. If the threshold is modified using these
results, evaluate the revised policy on a separate set of seeds.

The completed PC experiment is documented in
[Age-sensitive benchmark results](../research/Age_Sensitive_Benchmark_Results.md).
The hard-priority modes performed worse than their baseline counterparts.
They remain available for comparison with [soft age-based routing](soft_age.md).
No dedicated physical-board evaluation of these hard-priority modes is reported. The selected soft-priority controller was evaluated separately in the [Soft Age Adaptive ESP32 validation](../research/Soft_Age_ESP32_Validation.md).

See [Complexity analysis](Complexity_Analysis.md) for the detailed time
and space bounds for this method and the remaining controllers.
