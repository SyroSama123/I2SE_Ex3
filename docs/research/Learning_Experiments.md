# Learning experiments

Earlier elevator simulations suggested that a scheduling method performing well
under light traffic may not perform equally well when requests accumulate.
This motivated testing whether a controller can choose between insertion-style
and directional scheduling using the state of an elevator.

## Training objective

This experiment uses supervised learning rather than reinforcement learning.
A teacher evaluates both fixed routing policies on the same synthetic elevator
snapshot. For each policy it repeatedly chooses stops, boards and unloads the
available passengers until the snapshot is empty. No further requests arrive.
The cost is the sum of estimated remaining completion times for every passenger
in the snapshot. Time already spent waiting or riding is constant between
the two candidate evaluations and does not affect which one has lower cost.
Movement uses the shared acceleration model; door opening is estimated as half
the total door duration, and handling uses the configured mean. The policy
with the lower cost supplies the target class (ties favor insertion).

This is an approximate teacher. It evaluates a single elevator and fixed
policies over closed snapshots, not an entire building receiving future
requests. A model performing well on these labels is not necessarily a better
real-time allocation algorithm.

The generated snapshots vary floor numbering, number of served floors, gaps
between floors, speed, acceleration, capacity, door/handling times, passenger
distribution, direction, waiting age and occupancy. They are sampled by a
separate seeded C++ program using the same routing functions as the allocator.
They are synthetic states, not passenger histories extracted from the previous
benchmark sessions.

## Model

The network has 12 scalar inputs, hidden layers of 16 and 8 ReLU units, and one
sigmoid output. Its 353 trainable parameters occupy 1,412 bytes when represented
as 32-bit floats (excluding code and alignment). Inputs are calculated locally
for each elevator, so the network has no fixed number of floors or elevators.

The inputs describe waiting load, occupancy, waiting count, pickups at the
current floor, agreement with the current direction, normalized mean pickup and
trip distances, concentration at the oldest request's source, normalized age of
the oldest request, mean onboard drop-off distance, relative travel/door time,
and capacity. Ratios are bounded; the exact features and order are defined
in `hybrid.h` and listed in the training report. Age at runtime is measured
against the most recent observed request or boarding timestamp, not wall time.

NumPy is used only during training. The network learns by weighted binary
cross-entropy and Adam updates. States where the wrong policy has greater
relative cost receive more weight. The training run used 6,000 snapshots
(seed 2027), 1,500 validation snapshots (seed 2028), and 1,500 test snapshots
(seed 2029). Training ran for 100 epochs; the saved weights come from epoch 80,
selected by the lowest aggregate validation excess cost. The untouched test
split was evaluated after selecting the weights.

## Initial results

| Metric on synthetic held-out snapshots | Result |
|---|---:|
| Test snapshots | 1,500 |
| Non-tied examples | 1,242 |
| Correct policy on non-tied examples | 73.11% |
| Model excess cost relative to teacher | 2.14% |
| Always use insertion: excess cost | 5.07% |
| Always use directional routing: excess cost | 4.63% |

Excess cost is the difference between the sum of selected-policy costs and
the sum of the minimum of both costs on each snapshot, divided by that latter
sum. The accuracy excludes ties. This shows the model learned useful
information about this teacher's synthetic decision problem. It does not show
that the model reduces real-time average waiting time by these percentages.

The complete numerical training record and source hashes are stored in
`research/training_report.json`. Training is repeatable with the same source,
compiler/toolchain and NumPy environment; different C++ standard library
implementations may generate different random sequences from the same seed.

## Simulator trial

Run the original algorithms and the new controllers on the same request
stream. The two fixed hybrid policies are important controls: unlike original
insertion and LOOK, they share the exact assignment rule and state representation
of the adaptive modes. Differences within this four-way comparison are
attributable to their scheduling policies, subject to randomness in handling times.

```cmd
py main.py alg_insertion alg_look alg_hybrid_insertion alg_hybrid_look alg_adaptive alg_nn_adaptive --headless 300 --rate 0.12 --seed 42
```

An exploratory PC run used the default building, seed 42, a 300-second request
generation period and rate 0.12 requests/s. All six algorithms finished all
36 requests.

| Algorithm | Mean waiting (s) | Mean journey (s) |
|---|---:|---:|
| Original insertion | 78.12 | 100.01 |
| Original LOOK | 52.45 | 79.39 |
| Fixed hybrid insertion | 64.26 | 88.16 |
| Fixed hybrid LOOK | 63.48 | 89.89 |
| Heuristic adaptive | 64.55 | 89.95 |
| Neural adaptive | 64.26 | 88.16 |

Original LOOK performed best in this trial. The neural controller chose
insertion 60 times and directional routing once; its metrics matched the
fixed hybrid insertion controller here. The heuristic selected insertion
50 times and directional routing 11 times. This single short run is a smoke
test rather than a conclusion about the most effective algorithm.

The original study identified a need to cover multiple independent seeds, arrival rates,
traffic patterns and building configurations. Record waiting time, journey
time, maximum and p95 waiting time, decision counts, unfinished requests,
and PC/ESP32 execution time and memory. The existing default limit of ten
parallel algorithms is unchanged. Reinforcement learning and demand
forecasting were not implemented. Subsequent studies evaluated the existing
supervised selectors in [Adaptive Benchmark Results](Adaptive_Benchmark_Results.md),
[Traffic-aware learning](Traffic_Aware_Learning.md) and the
[final comparison](Final_Benchmark_Results.md).
