# Final allocation algorithm: Soft Age Adaptive

**Algorithm identifier:** `alg_soft_age_adaptive`

Soft Age Adaptive is the final controller selected for this project. It extends
the original heuristic Adaptive controller, combining destination-based
elevator assignment, bounded route insertion, directional LOOK, and a limited
preference for older waiting passengers. It uses the same C++ implementation
on the PC and on the ESP32. It is an online heuristic, not a trained neural
network or an exact optimization algorithm.

## Contents

- [Problem and motivation](#problem-and-motivation)
- [Elevator state and constraints](#elevator-state-and-constraints)
- [Travel and service time estimates](#travel-and-service-time-estimates)
- [Assigning a new request](#assigning-a-new-request)
- [Choosing the routing policy](#choosing-the-routing-policy)
- [Bounded route insertion](#bounded-route-insertion)
- [Directional LOOK](#directional-look)
- [Soft age preference](#soft-age-preference)
- [Worked example](#worked-example)
- [Online control and boarding](#online-control-and-boarding)
- [Computational cost and ESP32 suitability](#computational-cost-and-esp32-suitability)
- [Evaluation and selection](#evaluation-and-selection)
- [Implementation and reproducibility](#implementation-and-reproducibility)
- [Limitations](#limitations)

## Problem and motivation

The system receives destination requests online. Each request contains an ID,
an arrival timestamp, a source floor and a destination floor. The passenger
does not select an elevator; the controller selects one whose permitted
service floors contain both endpoints.

If a request arrives at time $t_i$, is picked up at $p_i$ and is dropped off at
$q_i$, the three measured times are:

```math
W_i=p_i-t_i,\qquad R_i=q_i-p_i,\qquad J_i=q_i-t_i=W_i+R_i.
```

The assignment objective is to reduce the total journey time
$\sum_i J_i$ (request to destination). We also measure average pre-boarding
waiting time, percentile and maximum waiting times, and simulation duration.
The objective and full simulation constraints are defined in
[Problem definition](../Problem_Definition.md).

Always optimizing the next immediate pickup does not necessarily minimize
journey time. Directional routing can group passengers efficiently when demand
is high, while a short route insertion search can make better use of a nearly
empty elevator. Pure directional routing can also postpone an older request.
The earlier [hard age-priority experiment](../research/Age_Sensitive_Benchmark_Results.md)
showed that forcing overdue service could interrupt useful directional service
and increase journey time and long waits. Soft Age Adaptive therefore permits
a conservative change in LOOK direction rather than forcing priority trips.

## Elevator state and constraints

Each car $e$ maintains the following relevant state in the shared C++ core:

| Symbol | Meaning |
| --- | --- |
| $F_e$ | Sorted set of floors the car is allowed to serve. |
| $f_e$ | Latest reported floor (not its continuous fractional position). |
| $v_e,a_e$ | Configured maximum speed and acceleration, in floors/s and floors/s². |
| $D_e,h_e$ | Combined door-open and door-close times, and mean passenger handling time. |
| $c_e$ | Effective passenger capacity. |
| $Q_e$ | Assigned requests still waiting for pickup, in assignment order. |
| $P_e$ | Passengers currently recorded as onboard by the allocator. |
| $d_e$ | Stored LOOK direction, +1 or -1. |
| $s_e$ | Active committed floor, until the allocator processes boarding at that stop. |

The effective capacity is calculated from both configured limits:

```math
c_e=\min\left(c_{\text{persons}},\max\left(1,\left\lfloor\frac{c_{\text{kg}}}{75}\right\rfloor\right)\right).
```

The simulator models a nominal passenger weight of 75 kg (capped by the car's
weight limit). This is a simulation assumption, not a physical sensor reading.

Only a car that serves both endpoints can be assigned a request. The
request generator emits only feasible direct trips; transfers between cars
are not modeled. Capacity restricts boarding, not the number of requests
which may wait for an assigned car. The car keeps a request until pickup
and then retains its destination in the onboard list until drop-off.

## Travel and service time estimates

For a floor distance $x=|f-g|$, motion from rest to rest is approximated
using a triangular velocity profile for short trips and a trapezoidal
profile when maximum speed is reached:

```math
T_e(f,g)=
\begin{cases}
2\sqrt{x/a_e}, & x\le v_e^2/a_e,\\
x/v_e+v_e/a_e, & x>v_e^2/a_e.
\end{cases}
```

The car-specific reference service cycle is:

```math
C_e=\max(1,\ T_e(\min F_e,\max F_e)+2D_e+2h_e).
```

$C_e$ is in simulated seconds. It is a workload scaling estimate based on
the car's service span and configured handling parameters; it is not a measured
round trip. A car with sparse service floors uses the actual numerical distance
between its lowest and highest floors.

These estimates are shared by elevator assignment, insertion scoring and age
preference. They do not know the exact remaining velocity, door time or future
random handling samples. The simulator handles the actual motion and door
states separately.

## Assigning a new request

When a passenger requests transport from $s$ to $d$, the controller first
filters out cars for which either floor is outside $F_e$.

For each eligible car define $u_e$ as the active stop if one exists, or the
latest reported floor otherwise. Define the approximate remaining stop cost:

```math
L_e=\begin{cases}
T_e(f_e,u_e)+D_e,&\text{active stop exists},\\
0,&\text{otherwise}.
\end{cases}
```

The assignment score is:

```math
A_e=L_e+T_e(u_e,s)+\frac{|Q_e|+|P_e|}{c_e}C_e.
```

The first term represents the active commitment, the second the estimated
movement to the pickup, and the last a normalized workload penalty. This
allows a faster or less loaded compatible car to win over a nearby but busy
one. The score does not predict the entire journey or use the destination
distance beyond checking eligibility.

The car with the lowest score is selected; exact ties prefer the
lexicographically smaller elevator ID. The request is added to that car's
waiting queue and the assigned car ID is returned to the simulator.
Assignments are not subsequently transferred to another elevator.

This assignment rule is the same for the hybrid and adaptive variants. The
soft age modification changes routing, not dispatch.

## Choosing the routing policy

Whenever a car requires a new stop, the controller decides independently
for that car whether to use bounded insertion or LOOK. Let $w=|Q_e|$,
$p=|P_e|$ and $c=c_e$. It selects insertion if and only if:

```math
w\le 2\quad\lor\quad
\bigl(w\le 5\ \land\ w\le 0.5c\ \land\ p\le\lfloor c/2\rfloor\bigr).
```

Otherwise it selects LOOK with the soft age direction preference described
below. When both passenger lists are empty, no stop is planned.

The first condition allows insertion for short queues regardless of occupancy.
For example, with capacity 6, an empty car with three assigned waiting
passengers uses insertion; an empty car with four uses LOOK. These are fixed
heuristic thresholds, not parameters learned from the final benchmark.
They let the controller avoid an expensive long-horizon search under load.
The choice is recalculated when the simulator requests a new stop after the
previous stop and door cycle; it is not adjusted continuously during motion.

## Bounded route insertion

The insertion policy is intended to handle small waiting queues and find good
pickup/drop-off orderings without searching all future trips.

The implementation in `hybrid::insertion_stop`:

1. Creates an initial route containing all onboard passengers' destinations,
   ordered by distance from the current floor, then by floor number. Adjacent
   stops at the same floor are merged.
2. Considers at most the first five waiting requests in assignment order
   (`insertion_horizon = 5`). If the current candidate route already has at
   least 16 stops before inserting the next request, the search stops.
3. For each considered request, tries every ordered placement of its pickup
   and drop-off in the existing route, with pickup before drop-off. It merges
   adjacent equal-floor stops in each candidate.
4. Rejects routes whose load becomes negative after unloading or exceeds
   capacity after boarding, or whose final load is not zero. Candidate
   routes retain existing pickup/drop-off precedence.
5. Chooses the feasible candidate with the smallest estimated remaining
   passenger completion-time sum. The first enumerated candidate wins an
   exact cost tie. If none is feasible, the previous route is retained.
6. Commits only the first stop of the selected route. The rest of the route
   is speculative and is recalculated later.

The route starts at the latest reported floor. For each proposed stop $j$,
let $\ell_j$ and $b_j$ be the numbers of drop-offs and pickups at that stop.
With accumulated estimated time $t=0$, the implementation evaluates:

```text
cost = 0
for stop in candidate_route:
    t += travel_time(previous_floor, stop.floor) + D / 2
    cost += t * number_of_dropoffs_at_stop
    t += D / 2 + h * (number_of_dropoffs_at_stop + number_of_pickups_at_stop)
    previous_floor = stop.floor
```

The score is the sum of estimated remaining completion times for the included
passengers, measured at approximately half the door cycle. It is not an exact
prediction of simulation journey times. The actual opening duration and
sampled passenger handling are determined by the simulator.

Waiting requests outside the search horizon are not discarded. They remain in
the queue for later stops. The 16-stop check bounds speculative insertion
growth but does not truncate the onboard destinations; an already large
onboard route is delivered without further insertion.

## Directional LOOK

In LOOK mode, the car normally continues in its stored direction and selects
the nearest eligible floor ahead:

- an onboard passenger's destination, or
- a waiting passenger's source when their desired travel direction matches
  the current direction and capacity is available.

If no such stop exists, LOOK may travel to the furthest calling floor ahead
where it can reverse for opposite-direction demand, rather than continue to
an unused building endpoint. Otherwise it reverses and searches in the
opposite direction; a fallback considers outstanding pickups when neither
directional search finds one.

LOOK can pass unused floors without opening doors. At a stop, compatible
waiting passengers may board together, including requests assigned after
the stop was selected and before its doors opened. The car does not interrupt
a committed journey between stops merely because a new request arrives.

The ordinary Adaptive controller stops here: it uses the original LOOK
direction decision. Soft Age Adaptive adds the next rule to some of those
LOOK decisions.

## Soft age preference

### When the rule is allowed

The age preference applies only when LOOK is selected **and the car has no
onboard passengers**. If any passenger is onboard, the ordinary hybrid
LOOK policy runs instead. Insertion decisions and insertion boarding are
unchanged regardless of passenger age.

For an empty car, the controller computes two ordinary LOOK candidates:

- **Baseline:** Start LOOK using the stored direction.
- **Alternative:** Start LOOK using its opposite.

LOOK can reverse internally, so each result consists of both a next floor and
the resulting direction. If the two results are identical, or either cannot
board a passenger, retain the baseline.

For each distinct candidate, inspect assigned passengers waiting at its
candidate floor and travelling in its resulting direction. Process them in
queue order and count up to the effective capacity; do not count requests with
timestamps later than the allocator's observed clock. Let $n$ be this
boardable group size and let $a$ be the age of its oldest request:

```math
a=\max_{i\text{ in boardable group}}\max(0,\ t_{\text{observed}}-t_i).
```

Age is time since the request arrived at the system, not since the passenger
reached a destination. The allocator clock is updated on request arrivals
and boarding calls using the latest observed simulated timestamp. Ordinary
state updates do not advance it, so it can lag between those events.

### Cost and bonus

The immediate service estimate for a non-empty candidate group at floor $g$ is:

```math
S(g)=\frac{T_e(f_e,g)+D_e}{n}+h_e.
```

The travel and door overhead is shared over the number who can actually
board, so serving a larger group can be more efficient than serving a single
passenger. It is not a forecast of the entire future route.

Give that group a bounded reward for its oldest wait:

```math
B(a)=0.5C_e\frac{a}{a+C_e}.
```

The function increases with request age but saturates at $0.5C_e$. At age zero
it is zero, at age $C_e$ it is $0.25C_e$, and at age $3C_e$ it is $0.375C_e$.
The constants are fixed design choices, not learned weights.

The alternative direction is selected only if

```math
B(a_{\text{alt}})-B(a_{\text{base}})
>
\max(0,S_{\text{alt}}-S_{\text{base}})+0.1C_e.
```

The right-hand side is the nonnegative extra service cost plus a direction
change penalty. The penalty avoids changing ordinary LOOK for a small age
difference. Clamping extra cost at zero prevents a cheaper alternative from
winning solely on cost when it has no age advantage. Exact ties retain the
baseline. If the alternative wins, the stored direction is changed to its
resulting direction.

This is deliberately a limited preference, not an overdue-passenger override.
There is no fixed age after which an elevator must go directly to a request;
the decision depends on both viable groups and their estimated costs.

## Worked example

Suppose an empty car is using LOOK, its reference cycle is 40 s, and ordinary
LOOK produces the following two distinct choices. The numbers are an
illustration of the direction comparison, not measured benchmark results.

| Quantity | Baseline | Alternative |
| --- | ---: | ---: |
| Boardable passengers | 2 | 2 |
| Immediate service cost $S$ | 7 s | 12 s |
| Oldest waiting passenger $a$ | 10 s | 120 s |
| Age bonus $B$ | 4 s | 15 s |

The extra service cost is $\max(0,12-7)=5$ s, the direction penalty is
$0.1\times40=4$ s, and the alternative's additional age bonus is $15-4=11$ s.
Since $11>5+4$, the alternative is selected.

If its oldest wait were only 40 s, its bonus would be 10 s. The bonus gain
would be 6 s, which is less than the required 9 s. The normal LOOK direction
would then be retained. In both cases, the car still boards only eligible
passengers with capacity available.

## Online control and boarding

The main sequence can be summarized as:

```text
on request(id, time, source, destination):
    update the observed clock
    filter elevators that serve both endpoints
    assign to the minimum assignment score (ties by ID)
    append request to that car's waiting queue

on next-stop request for a car:
    if no waiting or onboard passengers:
        return no stop
    if the insertion heuristic is true:
        plan bounded insertion
    else:
        if the car is empty:
            compare the two LOOK choices using the age rule
        else:
            plan ordinary LOOK
    commit only the chosen first stop and its boarding policy
    return the stop floor to the simulator

when doors are fully open at the arrived floor:
    update the observed clock
    unload passengers whose destination is this floor
    board eligible passengers at this floor up to capacity
    clear the allocator's active-stop commitment
    allow the simulator to finish handling and close the doors
```

For insertion, only the passenger IDs explicitly selected for pickup in the
committed stop are eligible. For LOOK, waiting passengers at that floor
whose desired direction matches the selected direction are eligible. Both
paths enforce request availability at door opening and capacity after
unloading. Newly assigned passengers may join a LOOK stop before its doors
open; they do not change a committed movement.

The simulator tracks physical timing and passenger events. Handling time is
sampled for every boarded or unloaded passenger from the configured
distribution. Pickup and drop-off events are recorded at door opening;
the simulator still finishes handling before closing and moving. After the
car becomes idle, the controller can choose its next stop using the new
state. A single waiting queue and onboard list are preserved across policy
switches, rather than having separate passenger copies for the two policies.

## Computational cost and ESP32 suitability

The [full complexity analysis](Complexity_Analysis.md) derives the bounds
for all 22 controllers, including vector growth, explicit pickup lists,
boarding and the fixed insertion horizon.

The implementation evaluates eligible elevators individually rather than
searching every possible global assignment and future route. It uses observed
work and simple estimates, with no model inference or training dependency.

- **Assignment:** for $E$ cars, evaluate each compatible car once. Floor
  membership uses binary search on its sorted service floors, so the
  selection is $O(E\log(F_{\max}+1))$ with $F_{\max}$ the maximum number of
  served floors (exclusive of amortized queue growth).
- **LOOK and age scoring:** scan onboard and assigned requests to find the
  next stop. The empty-car age modification evaluates two candidates and
  scans the waiting queue for their boardable groups. The additional search
  is linear in that car's waiting queue and uses constant extra candidate
  storage; it does not copy the queue.
- **Insertion:** the initial onboard destinations are sorted. At most five
  waiting jobs are considered. For a speculative route of length $m$, a
  pickup/drop-off placement has $O(m^2)$ possible position pairs, each
  requiring copying, merging and checking the candidate route. With bounded
  group sizes this is cubic in route length; passenger-vector copying adds
  further cost for larger groups. The 16-stop cutoff keeps the speculative
  position search small. It does not limit the actual onboard or waiting
  queue size.
- **Boarding and storage:** the car uses vectors for passenger lists. Removing
  boarded and unloaded jobs can require shifting elements, so worst-case
  boarding work is not claimed to be linear. Memory for outstanding requests
  grows with demand; the capped search does not impose a global memory bound.

The selected algorithm is deterministic for a fixed state and numeric
behavior. It uses fixed policy thresholds, configuration-driven motion and
capacity estimates, and a bounded route search. The recorded physical-board
measurements below establish feasibility for the tested workloads, not a
hard time or memory bound.

## Evaluation and selection

The [final PC benchmark](../research/Final_Benchmark_Results.md) compared ten
algorithms in 180 shared-request comparisons across ten buildings, six traffic
conditions and three fresh seeds (1,800 individual simulations). Every run
completed. Equal-weight means across the 180 sessions included:

| Algorithm | Average waiting time (s) | Average journey time (s) |
| --- | ---: | ---: |
| Soft Age Adaptive | 42.53 | 65.27 |
| Adaptive | 42.63 | 65.41 |
| Hybrid LOOK | 44.10 | 66.52 |
| Classical LOOK | 56.71 | 81.44 |
| Original baseline | 280.98 | 297.72 |

Soft Age Adaptive had the lowest observed overall AWT and AJT, in both
session-weighted and passenger-weighted aggregation. The AJT reduction versus
the original baseline was 78.08%; its mean advantage over ordinary Adaptive
was only 0.14 s. The selected controller is therefore an interpretable,
competitive compromise rather than a proven universal winner. Other
controllers performed better on some tail measures and workloads.

The [dedicated physical ESP32 validation](../research/Soft_Age_ESP32_Validation.md)
tested four workloads across three buildings. All 367 requests completed on
each platform, with no recorded capacity violations or invalid passenger
assignments. The high-rise and both residential workloads had identical
event and stop CSVs. The tower had a pickup-order discrepancy while using insertion: mean
journey time differed by about 0.006 s, but one individual pickup differed
by about 9.46 s. See the hardware report for event-level details.
The targeted residential down-peak workload exercised five actual soft-age
direction switches on each platform, with matching event and stop logs.

The earlier [soft age experiment](../research/Soft_Age_Benchmark_Results.md)
compared both `alg_soft_age_adaptive` and `alg_soft_age_look`. The latter
always uses LOOK with the same age preference, whereas the final adaptive
variant retains the insertion/LOOK selector. Both remain available for
research comparisons.

## Implementation and reproducibility

The following files contain the operative code:

| File | Role |
| --- | --- |
| [`elevator_types.h`](../../allocation_algorithm/native/elevator_types.h) | Job, stop, elevator state and decision counters. |
| [`hybrid.h`](../../allocation_algorithm/native/hybrid.h) | Travel/cycle estimates, assignment score, insertion, LOOK, heuristic and boarding. |
| [`soft_age.h`](../../allocation_algorithm/native/soft_age.h) | Candidate evaluation, saturating bonus and direction-change rule. |
| [`core.h`](../../allocation_algorithm/native/core.h) | Selects the algorithm, owns elevator state and dispatches planning/boarding operations. |
| [PC native entry point](../../allocation_algorithm/native/main.cpp) | Native process adapter for PC execution. |
| [ESP32 allocator adapter](../../esp32/src/allocator.cpp) | Uses the same core on the physical board. |

After building the native allocator, run a local simulation from the repository
root (Windows CMD):

```cmd
py main.py alg_soft_age_adaptive
py main.py alg_soft_age_adaptive alg_adaptive alg_hybrid_look --headless 1800 --rate 0.08 --seed 42
```

For Linux, replace `py` with the project's Python interpreter (for example,
`python` inside the activated virtual environment). For ESP32 setup and
execution, see [ESP32 instructions](../ESP32_Setup.md).

Completed sessions include `policy_stats.json` with per-car counters:

| Counter | What it counts |
| --- | --- |
| `insertion` | Non-empty next-stop decisions selecting insertion. |
| `look` | Non-empty next-stop decisions selecting LOOK. |
| `soft_age_comparisons` | Empty-car LOOK decisions with two distinct, eligible pickup groups. |
| `soft_age_switches` | Eligible comparisons where the candidate produced using the alternative direction seed wins. |

Switches are a subset of comparisons, which are a subset of LOOK decisions.
A switch here means selecting the alternative LOOK candidate, not necessarily
a reversal of the car’s actual movement.
A low count is not evidence that no passenger waited a long time, because
many LOOK decisions cannot use the age preference. Counts describe routing
decisions, not passengers or elapsed time.

The earlier soft-age experiment can be reproduced with
`research\run_soft_age_experiments.bat` on Windows. The full evaluation
commands, parameter grids and source-provenance precautions are in
[Research and reproducibility](../../research/README.md).

## Limitations

- Future requests are unknown; assignments and committed movements are
  not globally optimized or preempted.
- The assignment score uses the latest reported floor and a rough workload
  estimate, not an exact remaining-trip forecast.
- Waiting jobs outside the insertion horizon are not included in a given
  speculative route's score.
- The age preference examines only the next eligible groups. A distant older
  request may not affect the decision; if both groups have waited a long time,
  their saturated bonuses may become similar.
- A car that rarely becomes empty seldom gets a soft-age comparison. The
  bounded reward does not guarantee starvation freedom or a finite maximum
  waiting time under arbitrary arrival patterns.
- Heavy backlogs can require substantial memory and time despite bounded
  speculative insertion. The reported performance measurements are not
  worst-case real-time guarantees.
- The system is an educational simulator and allocation prototype. It does
  not implement real elevator safety interlocks, sensor certification or
  fail-safe controls.

See the [conclusion](../Conclusion.md) for the overall project findings.
