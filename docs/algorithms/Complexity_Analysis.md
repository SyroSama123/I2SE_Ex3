# Allocation algorithm complexity analysis

This document analyzes all 22 allocation algorithms in the research repository.
The bounds are derived from the current C++ implementation, which is shared by
the native PC allocator and the ESP32 firmware. They describe the cost of
computing allocation and routing decisions, not the time passengers spend
waiting for or riding an elevator.

## Scope and notation

An incoming request is assigned to an elevator. Later, the simulator asks
that elevator for a route or its next stop. Dynamic algorithms also make a
boarding decision when the doors open. We analyze these operations separately,
since they can have very different costs.

| Symbol | Meaning |
| --- | --- |
| $E$ | Number of elevators. |
| $F$ | Maximum number of served floors of any elevator (not the numerical difference between the highest and lowest floor). |
| $W$ | Number of jobs in the selected elevator's waiting/job vector, before the operation. The original baseline retains jobs until completion. |
| $U$ | Number of onboard jobs in the selected elevator's onboard vector. |
| $W_{\max}$ | Maximum job-vector length among all elevators. |
| $Q$ | Sum of job-vector lengths across all elevators. |
| $C$ | Selected elevator's effective passenger capacity, accounting for person and weight limits. |
| $R$ | Number of stops in the pending and committed routes. For assignment, take the maximum over elevators; for planning or state updates, use the selected elevator's route size. |
| $H$ | Number of requests retained in standby history, at most 256 in steady state. |
| $B$ | Number of requests included in a baseline batch, at most $\min(W,C)$. |
| $D$ | Number of distinct destination floors in that batch, at most $\min(B,F)$. |
| $N$ | Number of distinct requests still referenced by the allocator's passenger/route state, excluding the separate standby history. |
| $Z$ | Number of pickup/drop-off records in the previous hybrid active stop, if it is being replaced. |

The analysis treats arithmetic, comparisons and the copying of one fixed-size
job record as constant time. IDs are assumed to have bounded length; arbitrary
unbounded strings would add string copying and comparison costs. Building size,
capacity and outstanding demand are treated as variables rather than as the
small fixed values of a particular test building.

The following shorthand keeps the comparison table readable:

| Expression | Meaning |
| --- | --- |
| $A=E\log(F+1)$ | Searching the service-floor lists of the elevators. |
| $r=R+1$ | Route size with a constant term for empty routes. |
| $L=1+W+U$ | Linear scan of the local passenger lists. |
| $I=1+U\log^2(U+2)$ | Conservative upper bound on bounded hybrid insertion planning, with the current fixed search limits. |
| $G=1+H\log(F+1)+F$ | Greedy standby floor selection. |
| $S=1+H\log(F+1)+F^2$ | Weighted-distance standby floor selection. |
| $K=1+BD+D\log(D+1)$ | Original batch route construction. |
| $P=1+\min(W,C)$ | Upper bound on the number of records in a hard-priority pickup list (including constant overhead). |

Unless otherwise stated, the table gives worst-case upper bounds for a single
call. Auxiliary space includes temporary structures and returned plans but
excludes the passenger queues and configuration already stored by the
controller. Persistent memory, vector reallocations, and boarding are
covered separately below. We exclude transport, serialization, optional
trace logging, physical motion and GUI rendering from the core bounds.

## Comparison of all algorithms

The assignment column includes the worst-case cost of growing a job vector
when that algorithm appends a passenger. In ordinary amortized operation,
that append has constant cost. Planning refers to `Core::plan` for one car,
after its ID has already been resolved. If a hybrid plan replaces a
previous explicit passenger list, destroying those old records adds
$O(Z)$ work. That term is shown for modes that can create such lists;
ordinary LOOK plans contain no explicit passenger lists.

| Algorithm | Assignment time | Planning time | Planning auxiliary space |
| --- | --- | --- | --- |
| `alg_1` | $O(A+Q)$ | $O(K)$ | $O(1+B+D)$ |
| `alg_linear` | $O(A+W_{\max}+1)$ | $O(1)$ | $O(1)$ |
| `alg_nearest` | $O(A+W_{\max}+1)$ | $O(K)$ | $O(1+B+D)$ |
| `alg_scan` | $O(A+W_{\max}+1)$ | $O(L)$ | $O(L)$ |
| `alg_look` | $O(A+W_{\max}+1)$ | $O(L)$ | $O(L)$ |
| `alg_eta` | $O(A+Er)$ | $O(r)$ | $O(r)$ |
| `alg_insertion` | $O(A+Er^3)$ | $O(r)$ | $O(r)$ |
| `alg_standby_greedy` | $O(A+Er+H+1)$ | $O(r+G)$ | $O(r+F)$ |
| `alg_standby_linear` | $O(A+Er+H+1)$ | $O(r+S)$ | $O(r+F)$ |
| `alg_standby_exp` | $O(A+Er+H+1)$ | $O(r+S)$ | $O(r+F)$ |
| `alg_standby_quadratic` | $O(A+Er+H+1)$ | $O(r+S)$ | $O(r+F)$ |
| `alg_standby_clean` | $O(A+Er+H+1)$ | $O(r+S)$ | $O(r+F)$ |
| `alg_standby_look` | $O(A+W_{\max}+H+1)$ | $O(L+S)$ | $O(L+F)$ |
| `alg_hybrid_insertion` | $O(A+W_{\max}+1)$ | $O(I+Z)$ | $O(U+1)$ |
| `alg_hybrid_look` | $O(A+W_{\max}+1)$ | $O(L)$ | $O(1)$ |
| `alg_adaptive` | $O(A+W_{\max}+1)$ | $O(L+I+Z)$ | $O(U+1)$ |
| `alg_nn_adaptive` | $O(A+W_{\max}+1)$ | $O(L+I+Z)$ | $O(U+1)$ |
| `alg_nn_traffic` | $O(A+W_{\max}+1)$ | $O(L+I+Z)$ | $O(U+1)$ |
| `alg_age_adaptive` | $O(A+W_{\max}+1)$ | $O(L+I+Z)$ | $O(U+P)$ |
| `alg_age_look` | $O(A+W_{\max}+1)$ | $O(L+Z)$ | $O(P)$ |
| `alg_soft_age_look` | $O(A+W_{\max}+1)$ | $O(L)$ | $O(1)$ |
| **`alg_soft_age_adaptive`** | **$O(A+W_{\max}+1)$** | **$O(L+I+Z)$** | **$O(U+1)$** |

These are upper bounds rather than a claim that the worst case is reached in
every call. A conditional algorithm does not execute both routing strategies:
the time expressions that add two alternatives bound the more expensive
branch. The standby methods compute a standby target only when idle, not
while dispatching a passenger route.

## Derivation

### Common elevator selection and original baseline

The served floor list of each car is sorted by `Core::add`.
`Elevator::serves` performs a binary search, so testing whether one car serves
both endpoints takes $O(\log(F+1))$ time. The nearest, linear, directional
and hybrid assignment methods evaluate at most $E$ cars.

For the hybrid methods, the score uses the current or committed floor,
the sizes of the job and onboard vectors, and an estimated service cycle.
Vector lengths and the first/last served floors can be read in constant time;
computing the score does not require traversing the queue. The resulting
assignment selection cost is $O(E\log(F+1))$.

The selected car's job vector receives a new element. A vector append is
amortized $O(1)$, but a single reallocation can move all existing records
and require $O(W_{\max}+1)$ time and temporary storage. This accounts for
the extra term in the table. There is no configured hard cap on the job
vector.

The original `alg_1` differs because its assignment score loops through
each compatible car's entire job vector to estimate queued work.
Summing those scans gives $O(A+Q)$ time, including possible queue growth.

During planning, `alg_1` and `alg_nearest` collect at most $B$ consecutive
jobs from the same source. They build a list of distinct destinations by
linear searches, sort that list, and scan the batch again for each
destination to construct its drop-off list. This costs

$$
O(1+BD+D\log(D+1)).
$$

A simpler bound is $O(B^2+1)$ if both the capacity and the number of
destinations may grow. Since the batch cannot exceed the car's capacity,
this cost remains small for the configured elevator capacities. The
planning vectors and the returned route store $O(B+D+1)$ records.

### Linear, SCAN and LOOK

`alg_linear` assigns a request using round-robin selection among compatible
cars. Finding such a car may require checking all elevators. Once assigned,
planning the next stop is constant time: it only updates an index and
direction in the car's sorted served-floor list.

The original SCAN and LOOK implementations in `Core::plan_directional`
scan waiting and onboard passengers to construct candidate stop lists.
They perform a bounded number of scans and a minimum search. They therefore
take $O(W+U+1)$ time and may allocate $O(W+U+1)$ candidate entries.

The later hybrid LOOK implementation, `hybrid::look_stop`, finds the target
directly while iterating instead of collecting a list. It has the same
linear time bound but uses only constant auxiliary space when choosing
the next stop.

### ETA and original insertion

ETA constructs a new pending route by copying the existing pending stops and
appending a pickup and drop-off. It estimates the remaining committed travel
and pending travel. Each candidate car therefore requires $O(r)$ work.

The original insertion algorithm enumerates all ordered positions for adding
the pickup and drop-off to the pending route. If the pending route has $m$
stops, the number of position pairs is

$$
\sum_{a=0}^{m}(m+1-a)
=\frac{(m+1)(m+2)}{2}
=\Theta((m+1)^2).
$$

For every pair, the implementation copies the route, inserts both stops,
checks capacity feasibility and computes its estimated journey-time cost.
The original advanced modes use separate pickup/drop-off stops rather than
merging passenger groups, so copying and checking each candidate takes
$O(m+1)$ time. This gives $O((m+1)^3)$ work, plus scanning the committed
route, for a compatible car.

Using the maximum combined route length gives the overall upper bound

$$
T_{\text{insertion assignment}}=O(E\log(F+1)+E(R+1)^3).
$$

Only a constant number of candidate/best routes coexist, so assignment
requires $O(r)$ auxiliary route storage, not $O(r^3)$ memory. ETA also
uses $O(r)$ assignment space. Both algorithms perform most of their route
optimization at assignment time. Later, planning clears the old committed
route, swaps in the pending route and returns a copy, costing $O(r)$ time
and space. The original insertion method does not impose a fixed
speculative-route cutoff.

### Standby methods

The ETA-based standby variants use the same route-assignment machinery as ETA.
The LOOK-based variant uses nearest-compatible dispatch and directional
boarding. In either case, maintaining the bounded history costs $O(H+1)$
time in the worst case because the vector may grow and the oldest element
is erased from the front. If the history vector reallocates, it can use
$O(H+1)$ temporary storage. Peak assignment workspace for ETA-based
standby is therefore $O(r+H+1)$; for standby LOOK it is
$O(W_{\max}+H+1)$ in the reallocation worst case.

When a car is idle, `Core::standby_floor`:

- Allocates a weight for each served floor: $O(F)$ time and space.
- Iterates over the historical requests and finds their source floors by
  binary search: $O(H\log(F+1))$ time.
- Applies the distance and age weighting and evaluates standby targets.

The greedy variant evaluates each floor's weight individually. The other
variants evaluate the weighted distance from every candidate floor to every
served floor using nested loops. Thus the greedy score takes $O(F)$ time
and the weighted-distance score takes $O(F^2)$ time, with the same $O(F)$
weight-vector storage. These bounds exhibit why the weighted variants can
cost more in a building with many served floors.

Since the history is capped at 256, its memory requirement is constant
with respect to the total number of generated requests. The clean standby
variant changes how empty repositioning is handled by the simulator;
it does not reduce the allocator's floor-selection complexity.

### Bounded hybrid insertion

The hybrid family separates lightweight assignment from detailed planning.
Unlike the original insertion method, `hybrid::insertion_stop` limits
the speculative search:

- Sort all $U$ onboard destinations by distance and merge adjacent stops
  at the same floor.
- Consider at most the first five waiting jobs, in assignment order.
- Before inserting another job, stop the search if the current candidate
  route has 16 or more stops.
- Enumerate pickup/drop-off position pairs, merge adjacent same-floor
  stops, check capacity and choose the least-cost route.
- Return only the first stop; plan again when required.

If the current route has $m<16$ stops, at most

$$
\frac{(m+1)(m+2)}{2} \leq \frac{16\cdot17}{2}=136
$$

position pairs are considered for that job. The implementation considers
no more than five jobs, so there are at most **680 candidate placements**
in a single bounded insertion decision. A trial can temporarily contain
17 stops after adding two to a 15-stop route; the cutoff is a condition
before further insertion, not an absolute cap of 16 on all routes.

The passenger vectors inside a stop must also be copied. A route with
fewer than 16 distinct stops can still contain many onboard passengers.
For current route size $m$ and $J$ passenger entries across its stops,
copying/merging a trial costs $O(m+J+1)$; feasibility and cost scans take
$O(m+1)$. Let $h$ be the number of waiting jobs considered (at most 5)
and $k=16$ the cutoff. The total planning bound is

$$
O\bigl(T_{\text{sort}}(U)
       + U + 1
       + h(k+1)^2(k+U+2h+1)\bigr).
$$

The onboard sort is implemented with `std::stable_sort`. With sufficient
temporary memory, its cost is normally $O(U\log(U+2))$; a conservative
bound allowing its general low-memory implementation is
$O(U\log^2(U+2))$ under the constant-cost comparison/move model. With
$h$ and $k$ fixed in our implementation, the conservative planning bound
reduces to $O(I)$, and the ordinary buffered-sort bound becomes
$O(1+U\log(U+2))$. Temporary routes require $O(U+1)$ space with these
fixed limits, including all onboard passengers and the few considered
waiting jobs.

This is **not** constant-time planning for unrestricted capacity. Nor
does the 16-stop check imply that the initial onboard route, the complete
waiting list or the system's memory footprint has a fixed upper bound.
It limits the combinatorial search, which is the expensive part of the
original unbounded insertion method.

### Adaptive and neural policy selection

`alg_adaptive` selects insertion or LOOK from the waiting count and
occupancy. Reading these vector lengths and evaluating the thresholds
takes $O(1)$ time and space. After selection, the chosen routing branch
determines the planning cost: $O(I)$ for insertion or $O(L)$ for LOOK.
A combined upper bound for computing a fresh stop is $O(L+I)$,
plus $O(Z)$ if replacing an existing explicit stop.

The neural selectors need additional feature extraction. The first model
scans both onboard and waiting jobs; the traffic model adds another waiting
queue scan and a constant-size arrival estimator. Feature construction
therefore takes $O(L)$ time and constant additional space. The traffic
estimator stores a decayed arrival mass and the last assignment timestamp,
not a list of all past arrivals.

For a fully connected network with layer widths $d_0,\ldots,d_s$, a forward
pass requires $O(\sum_{j=1}^s d_{j-1}d_j)$ arithmetic operations (plus
biases and activations). Our networks have fixed dimensions:

| Selector | Layer widths | Weights | Biases | Total parameters | Float32 parameter bytes |
| --- | --- | ---: | ---: | ---: | ---: |
| `alg_nn_adaptive` | 12 → 16 → 8 → 1 | 328 | 25 | 353 | 1,412 |
| `alg_nn_traffic` | 17 → 24 → 12 → 1 | 708 | 37 | 745 | 2,980 |

Inference is constant time and constant space **with respect to building
size and passenger count**, but its constant cost is greater than that
of the heuristic thresholds. The stored activation arrays are small and
fixed. These byte counts describe only parameter data, not the full
firmware size or heap consumption. Feature extraction and the selected
routing policy still contribute their respective costs. Offline neural
network training is not part of the online allocation or routing operation
and is not performed on the ESP32.

### Hard and soft age priority

Hard age priority scans the waiting and onboard lists to identify the
oldest unresolved job. It may scan the onboard destinations again and
construct an explicit list of passengers to pick up. A priority check
takes $O(L)$ time and at most $O(P)$ additional space for the returned
pickup list. If priority is not triggered, the original routing policy is
used. Hard age-adaptive therefore costs $O(L+I+Z)$ in the worst case, with
$O(U+P)$ planning space, and hard age-LOOK costs $O(L+Z)$ time with $O(P)$
planning space, including the replacement cost where applicable.

Soft age LOOK checks at most two directional candidates when the car is
empty. For each, `soft_age::evaluate` calls hybrid LOOK and scans the
waiting vector to estimate a boardable group, stopping at capacity if
enough eligible passengers are found. The score stores aggregate values
rather than copying each potential passenger. Two linear scans remain
linear asymptotically, and the candidate storage is constant.

When the car is carrying passengers, the soft age policy uses ordinary
hybrid LOOK. Consequently both ordinary hybrid LOOK and soft age LOOK
have $O(L)$ time and $O(1)$ auxiliary planning space. Soft Age Adaptive
retains exactly the same bounded insertion branch as the original adaptive
heuristic.

## Boarding, completion and state updates

Planning complexity is not the entire runtime cost. Dynamic boarding
also uses the allocator's passenger vectors. Define $b$ as the actual
number boarded at a door opening, $d$ as the actual number unloaded,
and $p$ as the length of the explicit planned pickup list. We have
$b\leq W$, $d\leq U$, and boarding/unloading respect capacity.

| Family | Boarding or completion time |
| --- | --- |
| Linear, classical SCAN/LOOK, standby LOOK | $O(1+W+U+bW)$ per boarding event |
| Hybrid LOOK and soft age LOOK (including adaptive modes when using LOOK) | $O(1+W+U+bW+dU)$ per boarding event |
| Hybrid insertion or hard-age explicit pickup | $O(1+W+U+Wp+bW+dU)$ per boarding event |
| Original and nearest baseline | $O(W+1)$ per completion notification for one passenger |
| ETA, original insertion, other standby variants | $O(1)$ per individual completion in the core (their route state is managed through state updates) |

The classical boarding implementation removes all unloaded jobs with
`remove_if` and a single vector erase, so unloading is linear. It removes
each boarded job separately. In hybrid boarding, both lists erase matching
elements individually; each erase can shift the remaining elements.
The explicit pickup branch additionally uses `any_of` to test membership
of each waiting job in the planned list. This adds $O(Wp)$ work.
For ordinary hybrid insertion, $p\leq5$; for a hard-priority stop,
$p$ can grow with capacity. Hence boarding can be quadratic in the
number of local jobs in the worst case if capacity is allowed to grow.
With a fixed configured capacity, $b$, $d$, $U$ and $p$ are bounded by
constants, and the board-time upper bound becomes linear in $W$.

The result lists store $O(1+b+d)$ passenger records. At peak, a growing
onboard vector may also allocate temporary storage of order $O(1+U+b)$.
Other vector erasures do not require additional storage proportional to
the queue. The assigned jobs themselves remain persistent state.

For the advanced route-based algorithms, a state update can discard
completed stops from the front of the committed vector, taking $O(r)$
time in the worst case. For other modes the state update itself is
constant time. Dynamic completion notifications are a no-op in the core.
The original and nearest baseline completion notification scans the job
vector and removes the matching ID. If a message contains several completed
IDs, this operation is performed separately for each one.

The native adapter and ESP32 firmware both look up an elevator ID through
`Core::find` before plan, boarding, state or completion calls, adding at
most $O(E)$ time to each such request. Network/pipe payloads also require
work proportional to their serialized size; these costs are outside the
decision complexity in the main table.

## Persistent memory

All controllers store the service-floor lists and per-car state.
Job vectors, onboard lists and any committed/pending route grow with
the number of requests still represented in the allocator. A request
may also appear in a pickup list or a drop-off list, but the steady-state
route representations use only a bounded number of copies per request.
Standby controllers additionally retain at most 256 recent calls.
The shared core's persistent logical storage across the whole building is
therefore bounded by

$$
O\left(E+\sum_{i=1}^{E} F_i+N+H\right)
\quad\text{and thus }O(EF+N+H+E),
$$

where $F_i$ is the number of served floors for car $i$. This excludes
temporary candidate routes and the fixed model parameter arrays; those
are covered above. For non-standby controllers the standby history is
empty in a normal configured session. Actual allocated memory can remain
larger than these logical sizes because vectors retain capacity after
elements are erased, and memory allocation also has implementation overhead.

Neither the route-search cutoff nor the maximum cabin capacity caps the
total number of waiting passengers. Under sustained overload, the
allocated queue can grow. The simulator's maximum number of parallel
algorithms is not an allocator queue-size bound.

## Interpretation for Soft Age Adaptive

For the selected algorithm, the common case of assigning a new request
requires $O(E\log(F+1))$ time with amortized append. For a single actual
call including possible vector reallocation, the bound is
$O(E\log(F+1)+W_{\max}+1)$.

Planning is linear in the local passenger lists in the directional/soft
age branch. The insertion branch has a fixed speculative search horizon
with at most 680 placements, plus the cost of sorting and copying
onboard passengers. A conservative worst-case planning bound is

$$
O(1+W+U\log^2(U+2)+Z).
$$

The ordinary buffered-sort planning bound is
$O(1+W+U\log(U+2)+Z)$. Auxiliary planning space is $O(U+1)$
in the insertion branch and $O(1)$ in the LOOK branch. For fixed configured
capacity, $U$ and $Z$ are bounded, and the per-car planning bound is
$O(W+1)$ across branches,
although the insertion branch has a larger constant factor than LOOK.
If the capacity is allowed to scale, use the more general expressions.
Boarding and underlying queue storage are separate costs.

The bounded search and absence of neural-network inference make Soft Age Adaptive
an interpretable controller with controlled search work. Its suitability
for the ESP32 is supported by actual measurements rather than Big-O
notation alone. In the four selected-controller hardware workloads, all
367 requests completed on each platform. The maximum measured non-empty
planning duration was 37.943 ms and the minimum sampled free heap was
249,532 bytes (approximately 243.7 KiB). These are observed values from
the tested workloads, not certified worst-case execution-time or memory
bounds. The results do not guarantee a deadline for every possible
building or traffic level.

The final PC benchmark measured passenger service quality, not
computational complexity. An algorithm can do more computation per
decision while transporting passengers more efficiently, or have a low
computational complexity while producing poor journey times. There is
no single total-runtime bound for an indefinitely running online system
independent of the number of arrivals, stops and state/boarding events.

## Source references

- [Core implementation](../../allocation_algorithm/native/core.h) —
  assignment, original and advanced planning, standby scoring, dynamic
  boarding, completion and state updates.
- [Elevator data structures](../../allocation_algorithm/native/elevator_types.h) —
  sorted floor membership, passenger and route vectors.
- [Hybrid routing](../../allocation_algorithm/native/hybrid.h) —
  assignment score, bounded insertion, LOOK, feature extraction and boarding.
- [Hard age priority](../../allocation_algorithm/native/age_sensitive.h) and
  [soft age priority](../../allocation_algorithm/native/soft_age.h).
- [First learned model](../../allocation_algorithm/native/learned_model.h),
  [traffic features](../../allocation_algorithm/native/traffic_features.h)
  and [traffic model](../../allocation_algorithm/native/traffic_model.h).
- [Algorithm overview](Algorithm_Overview.md) and
  [selected algorithm design](soft_age.md).
- [Research process](../research/Research_Process.md),
  [final PC benchmark](../research/Final_Benchmark_Results.md) and
  [selected-controller ESP32 validation](../research/Soft_Age_ESP32_Validation.md).
