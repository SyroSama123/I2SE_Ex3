# Traffic-aware learning: follow-up benchmark

The original traffic-aware learning experiment used three seeds for each building
and traffic rate. To obtain a more informative comparison at high traffic, we
ran five further independent seeds on the same tower configuration, using the
same trained model. This report supplements `Traffic_Aware_Learning.md`; the
original benchmark results have not been replaced.

## Experimental setup

- PC simulator, Ariel Tower, two elevators serving floors -2 through 20.
- Arrival rate: 0.18 requests per simulated second.
- Request-generation duration: 1,800 simulated seconds, followed by draining
  the building.
- Original benchmark seeds: 47, 48 and 49; follow-up seeds: 50 through 54.
- All six controllers receive identical requests within each seed.
- Source hashes recorded in the five follow-up sessions match the supplied
  traffic-learning project, including the trained model. These are source
  hashes, not hashes of the compiled executable.

| Session | Seed | Requests |
|---|---:|---:|
| 13 | 50 | 335 |
| 14 | 51 | 295 |
| 15 | 52 | 317 |
| 16 | 53 | 314 |
| 17 | 54 | 325 |

The five follow-up comparisons contain 1,586 distinct requests and 9,516
completed passenger journeys across six controllers. All 30 runs finished.
The per-algorithm request files match the shared input, the individual
benchmarks match their combined reports, and the event logs confirm one
assignment, pickup and dropoff for every passenger, correct pickup and
dropoff floors, a consistent elevator, chronological events and occupancy
within the configured capacity. Average waiting, riding, journey and
maximum waiting times were independently checked against those logs.

## Five follow-up seeds alone (50–54)

| Algorithm | AWT (s) | Ride (s) | AJT (s) | Mean maximum wait (s) | Mean p95 wait (s) | Mean duration (s) |
|---|---:|---:|---:|---:|---:|---:|
| `alg_nn_traffic` | 129.53 | 57.15 | 186.69 | 527.68 | 300.95 | 2044.17 |
| `alg_adaptive` | 128.69 | 55.67 | 184.36 | 458.91 | 304.10 | 2027.75 |
| `alg_hybrid_look` | 133.19 | 55.11 | 188.29 | 359.89 | 300.14 | 2033.36 |
| `alg_nn_adaptive` | 146.32 | 55.78 | 202.10 | 659.49 | 332.75 | 2067.41 |
| `alg_look` | 143.70 | 57.50 | 201.20 | 749.16 | 359.70 | 2068.61 |
| `alg_hybrid_insertion` | 485.84 | 36.09 | 521.93 | 1237.91 | 1048.44 | 2953.63 |

In these five follow-up comparisons, the adaptive heuristic wins three
sessions by average journey time and the traffic-aware neural network wins
two. The network reduces average waiting time by 11.47% and average journey
time by 7.63% relative to the original neural selector. Compared with the
heuristic, average waiting time increases by 0.66% and average journey time
by 1.26%. Thus the follow-up results favor the traffic-aware model over the first neural
selector, but do not show a benefit over the heuristic.

## Combined results (47–54)

The combined eight comparisons cover 2,509 requests per algorithm,
or 15,054 completed passenger journeys across the six algorithms. The
three original simulations per algorithm are taken from
`research/traffic_benchmark.json`; the remaining five use the uploaded
session reports. Each session is weighted equally, regardless of the number
of passengers in the session.

| Algorithm | AWT (s) | Ride (s) | AJT (s) | Mean maximum wait (s) | Mean p95 wait (s) | Mean duration (s) |
|---|---:|---:|---:|---:|---:|---:|
| `alg_nn_traffic` | 126.60 | 56.79 | 183.39 | 503.59 | 295.43 | 2033.77 |
| `alg_adaptive` | 130.51 | 54.73 | 185.24 | 436.76 | 303.22 | 2032.62 |
| `alg_hybrid_look` | 131.91 | 54.22 | 186.13 | 357.24 | 300.69 | 2023.08 |
| `alg_nn_adaptive` | 142.26 | 54.73 | 196.99 | 617.38 | 331.74 | 2066.02 |
| `alg_look` | 141.06 | 56.77 | 197.84 | 698.48 | 358.79 | 2091.95 |
| `alg_hybrid_insertion` | 472.33 | 36.05 | 508.39 | 1193.74 | 1000.13 | 2908.00 |

| Seed | LOOK | Hybrid insertion | Hybrid LOOK | Adaptive | First NN | Traffic NN |
|---|---:|---:|---:|---:|---:|---:|
| 47 | 202.45 | 438.57 | 185.17 | 191.00 | 181.43 | **177.13** |
| 48 | **159.16** | 396.17 | 163.16 | 174.11 | 179.22 | 162.98 |
| 49 | 215.08 | 622.74 | 199.22 | 195.03 | 204.75 | **193.60** |
| 50 | 218.66 | 632.97 | 201.76 | **199.19** | 220.36 | 206.30 |
| 51 | 193.96 | 368.99 | 176.80 | 164.00 | 176.06 | **163.36** |
| 52 | 202.58 | 523.02 | 181.87 | 189.19 | 202.53 | **176.36** |
| 53 | 202.57 | 522.76 | 182.43 | **181.28** | 204.60 | 188.21 |
| 54 | 188.24 | 561.88 | 198.62 | **188.16** | 206.95 | 199.20 |

The second table displays average journey time in seconds for each seed.
The traffic-aware controller wins four of the eight comparisons overall.
It beats the heuristic in five of eight paired comparisons and the first
neural selector in all eight. Relative to the heuristic, mean AWT is 2.99%
lower and AJT is 1.00% lower, but the mean session maximum waiting time is
15.30% higher. Relative to the original neural network, AWT is 11.01% lower
and AJT is 6.90% lower.

The paired average journey-time saving relative to the heuristic is only
1.85 seconds per passenger, with a standard deviation of 9.83 seconds
across the eight paired differences. An illustrative 95% paired t interval
is -6.37 to +10.07 seconds (positive means a saving). The interval assumes
independent seed-level differences and is imprecise with such a small
sample. In contrast, the paired mean saving relative to the old neural
model is 13.59 seconds, with an illustrative interval of 8.12 to 19.07
seconds. These intervals describe this particular setting, not arbitrary
buildings, and are exploratory rather than confirmatory.

## Interpretation

The new selector improves substantially on the first neural model at this
traffic rate. Its advantage over the adaptive heuristic, however, is small
and inconsistent, particularly on the five newly collected seeds. The
fixed hybrid LOOK policy achieves the lowest mean maximum waiting time.
The traffic-aware controller's longer rides and worse maximum waiting
times than the heuristic show that optimizing mean waiting time alone
misses an important part of the scheduling problem.

The trained selector overrode the heuristic 465 times in 3,022 recorded
routing decisions (15.39%) across the eight simulations. This indicates
that the model intervenes selectively, but does not establish that each
intervention was helpful.

We should retain all existing controllers and stop tuning against these
evaluation seeds. The next research question is whether an age-sensitive
routing or assignment strategy can improve long-wait behavior without
sacrificing the mean journey-time improvements. Before making a change,
inspect individual long-wait cases and test the current controller on
other building configurations and traffic rates. Any newly tuned approach
must be evaluated on fresh, unused seeds.

The later [generalization benchmark](Building_Generalization_Results.md) and
[hard-age experiment](Age_Sensitive_Benchmark_Results.md) evaluated these
follow-up questions.

## Reproduction

After rebuilding the native allocator, the complete high-traffic suite can
be rerun in Windows CMD from the project root:

```cmd
for /L %s in (47,1,54) do py main.py alg_look alg_hybrid_insertion alg_hybrid_look alg_adaptive alg_nn_adaptive alg_nn_traffic --headless 1800 --rate 0.18 --seed %s
```

The above command is for reproduction, not a new independent test. The
benchmark measures simulation performance on the PC, not ESP32 inference
speed or real passenger behavior.
