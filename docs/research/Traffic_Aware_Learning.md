# Traffic-aware policy selection

## Motivation

The first learned selector, `alg_nn_adaptive`, chooses between the insertion
and LOOK routing policies. The earlier comparisons did not establish that
this network was better than the adaptive heuristic. Its training examples
also did not capture the flow of new requests in an actual simulator session.
This experiment tests whether a network can improve individual routing
decisions without replacing the heuristic entirely.

## Controller

`alg_nn_traffic` uses the same elevator assignment rule, insertion policy and
LOOK policy as the existing hybrid algorithms. When a car needs its next
service stop, the heuristic first chooses a policy. A small neural network
then decides whether to keep that choice or switch to the other policy.
The selected policy produces the stop, including its pickup and dropoff lists.
Capacity and service-floor constraints remain the responsibility of the
existing routing code, not the network.

The network receives the original twelve car-local features (queue length,
occupancy, relative distances, direction, request age and related indicators
defined in `hybrid.h`) and five additional features defined in
`traffic_features.h`:

- Recent assigned arrivals per estimated car cycle.
- Recent assigned arrivals per cycle relative to capacity.
- Average age of waiting requests relative to an overdue-wait threshold.
- Fraction of waiting requests that are overdue.
- The heuristic's selected policy (insertion or LOOK).

Arrival intensity is estimated separately for each elevator. If an assignment
occurs at time `t`, the arrival accumulator is updated using

```text
M = M * exp(-(t - last_assignment) / 120) + 1
```

At a routing decision the same decay is applied up to the latest observed
request or boarding time; the estimated arrival rate is the decayed
accumulator divided by 120 seconds. This is an exponentially weighted
estimate, rather than a count in a strict 120-second window. It needs only
two values per car. The estimated cycle time is the travel time between the
car's lowest and highest served floors plus two door and two passenger
handling durations. The overdue threshold is the greater of 60 seconds
and twice this estimate. These are modeling choices, not building-specific
constants or guaranteed waiting-time limits.

The network has 17 inputs, two ReLU hidden layers (24 and 12 units), and a single
sigmoid output. The trained output threshold is 0.525. There are 745 learned
weights and biases (2,980 bytes if stored as 32-bit floats, excluding code and
other data). Inference is implemented in the shared C++ core; training,
collection and evaluation run on the PC. There is no Python or NumPy
dependency in the allocator or in ESP32 inference.

## Training data and labels

The native allocator records a snapshot of a car at each eligible routing
decision. The collection program runs the actual simulator and request
generator rather than sampling artificial car states. Behavior during
collection alternates among the existing heuristic, old neural selector,
and fixed hybrid LOOK across scenarios. The resulting traces include
assigned requests, occupants, configured car parameters and subsequent
assignments. Assignment here is an internal scheduling decision; passengers
do not choose a particular elevator.

The offline C++ teacher compares two continuations from each snapshot:

- Follow the heuristic at the first decision.
- Use the other policy at the first decision.

After that first stop, both continuations use the same heuristic. Both
receive the same recorded assignments for that car during the next 120
seconds; no new assignments are introduced beyond that window. All initial
and replayed passengers are then delivered. Snapshots too close to the end
of the request generation period are excluded to maintain the same future
window. The teacher uses the configured travel acceleration, speed, door
times, capacity and mean handling time.

Let `t0` denote the decision time, `a_i` the request time, `p_i`
the pickup time and `d_i` the dropoff time. The teacher minimizes

```text
cost = sum(d_i - max(t0, a_i))
     + 0.75 * sum(max(0, p_i - a_i - wait_limit))
     + 0.5 * max(p_i - a_i)
```

The first term counts remaining journey time for all passengers considered
by the rollout. The waiting penalties apply to pickups occurring during
the rollout, not passengers already aboard at the starting snapshot.
The final term is zero when there are no pickups. Costs are in seconds.
The weights express a preference for lower journey times while discouraging
very long waits. The teacher's better first action becomes the training
label. Equal-cost actions are labeled as keeping the heuristic and carry low training weight.

The training script uses weighted binary cross-entropy, giving greater
weight to choices with a larger cost difference; it selects the epoch and
override threshold using validation cost rather than test accuracy.
It is supervised learning from an approximate teacher, not reinforcement
learning. Future arrivals are available only to the teacher and are never
provided as network inputs during inference.

The teacher is a single-car approximation: it replays the original
behavior policy's assignment stream rather than simulating a new assignment
decision across the entire building. It also uses mean handling durations
instead of the simulator's individual random boarding/unloading times.
A locally better first stop therefore need not produce better full-building
results.

## Dataset and offline results

Each collection run generates requests for 1,200 simulated seconds and then
drains the building. The default scenarios use rates of 0.06, 0.12 and 0.20
requests per simulated second. The configurations are located in
`research/buildings/`; the main building configuration is unchanged.

| Split | Buildings | Seeds | Runs | Snapshots |
|---|---|---|---:|---:|
| Training | Tower, compact, zoned | 1001, 1002 | 18 | 3,302 |
| Validation | Tower, compact, zoned | 2001 | 9 | 1,678 |
| Test | Tower, compact, zoned, terraced | 3001 | 12 | 1,952 |
| Total | | | 39 | 6,932 |

The terraced configuration has sparse floor numbering, overlapping service
zones and small elevators. It was included in neither training nor
validation. Data is split by simulation seed so decisions from the same run
are not divided across splits.

The selected model (epoch 104 of 120) obtains 59.37% accuracy on the 571
non-tied test snapshots. It overrides the heuristic on 9.53% of all test
snapshots. Its aggregate teacher cost across the test snapshots is 0.075%
lower than following the heuristic everywhere. The small cost improvement
and modest non-tied accuracy show why success in offline training alone
is not sufficient evidence of a better controller.

The data manifest, selected hyperparameters and results are saved in
`research/traffic_training_report.json`.

## Full simulator comparison

The independent benchmark uses the tower and terraced configurations,
three fresh seeds (47, 48 and 49), and rates of 0.08, 0.12 and 0.18 requests
per second. Requests are generated for 1,800 simulated seconds, after
which the remaining passengers are delivered. All six controllers see
identical request streams within each comparison. These seeds are not
used for collecting or training the model.

There are 18 comparison groups and 108 complete runs. Request-stream hashes
were checked within every group. The event logs confirm that all 24,180
passenger journeys have exactly one assignment, pickup and dropoff, use a
consistent compatible elevator at the correct floors, maintain ordered event
times, and obey capacity. Each simulation finishes with no passengers left
aboard. Individual results and hashes are in
`research/traffic_benchmark.json`.

The table shows the mean average journey time (waiting plus riding), in
seconds, across the three seeds in each setting. Lower is better.

| Building | Arrival rate | LOOK | Hybrid insertion | Hybrid LOOK | Adaptive | First NN | Traffic NN |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tower | 0.08 | 89.54 | 69.07 | 74.44 | **68.01** | 69.02 | 68.35 |
| Tower | 0.12 | 127.35 | 155.24 | 122.81 | 121.60 | 128.53 | **121.35** |
| Tower | 0.18 | 192.23 | 485.83 | 182.52 | 186.72 | 188.47 | **177.90** |
| Terraced | 0.08 | 45.57 | 41.86 | 41.79 | 42.12 | 41.86 | **41.49** |
| Terraced | 0.12 | 65.13 | 56.19 | 59.99 | 56.83 | **56.06** | 58.31 |
| Terraced | 0.18 | 99.82 | 78.73 | 75.32 | **73.46** | 76.26 | 75.24 |

Equal-weight means across the 18 paired sessions (not pooled passenger means):

| Controller | AWT (s) | Average ride (s) | AJT (s) | Mean session maximum wait (s) | Mean session p95 wait (s) |
|---|---:|---:|---:|---:|---:|
| LOOK | 71.71 | 31.57 | 103.27 | 336.39 | 205.79 |
| Hybrid insertion | 120.77 | 27.05 | 147.82 | 381.97 | 265.38 |
| Hybrid LOOK | 62.88 | 29.93 | 92.81 | **201.24** | 147.91 |
| Adaptive heuristic | 61.05 | 30.40 | 91.46 | 263.24 | 146.59 |
| First neural selector | 63.10 | 30.27 | 93.37 | 286.95 | 159.80 |
| Traffic-aware selector | **59.03** | 31.41 | **90.44** | 253.77 | **146.37** |

In these runs the traffic-aware network reduces average journey time by
1.11% and average waiting time by 3.32% compared with the heuristic.
Compared with the first neural selector, the reductions are 3.13% and
6.45%, respectively. It wins 10 of the 18 paired comparisons against the
heuristic in average journey time, and 12 against the first neural selector.
It overrides 669 of 5,424 recorded policy choices (12.33%).

The benefit is not consistent across all settings. The biggest mean
journey-time improvement over the heuristic is in the tower at rate 0.18
(4.72%), where the traffic-aware controller nevertheless increases mean
session maximum wait from 399.85 to 463.45 seconds. The fixed hybrid
LOOK controller achieves the lowest overall mean session maximum wait.
On the terraced configuration the traffic-aware network loses to the
heuristic at the two higher rates. Its average riding time is also longer
than the heuristic's. The results are descriptive, not statistically
established improvements across arbitrary buildings or demand patterns.

## Reproducing the experiment

See the [research guide](../../research/README.md#traffic-aware-learning) for the build and training commands. Pretrained
weights are supplied, so training is optional. For a fresh comparison in
the normal simulator, after rebuilding the native executable:

```cmd
py main.py alg_look alg_hybrid_insertion alg_hybrid_look alg_adaptive alg_nn_adaptive alg_nn_traffic --headless 1800 --rate 0.18 --seed 50
```

The standard session files include the shared requests, individual
benchmarks and the combined benchmark. For this controller, each car's
`policy_stats.json` entry contains the insertion, LOOK and override counts.
Use `--config research/buildings/terraced.json` to repeat the comparison
in the sparse-service building.

The broader research script, `py -m research.evaluate_traffic`, uses
a direct native pipe to run the same simulator and generator in parallel
without the GUI or TCP transport overhead. Its raw sessions and generated
training data can be reproduced locally; they are not included in the
archive. The direct-pipe mode was checked against the standard PC simulator
using identical requests, event logs, benchmarks and policy counts.

The original PC implementation was compiled and tested with g++ and the
Python unittest suite. At the time of this experiment, the traffic-aware
firmware had not been timed on a physical board. The later
[ESP32 comparison](ESP32_Benchmark_Results.md) measured this controller
as part of complete allocation operations (not isolated inference latency).
The [building generalization](Building_Generalization_Results.md) and
[final PC benchmark](Final_Benchmark_Results.md) provide subsequent
workload evaluations. Use matching firmware to reproduce board operation.
