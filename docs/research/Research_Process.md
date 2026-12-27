# Research process and algorithm selection

This document follows the development of the allocation algorithm, from
the first working implementation to the controller selected for the
standalone release. It explains why we introduced each family of algorithms,
what we learned from the comparisons and how those findings influenced
the next experiment. The linked reports contain the detailed test
conditions, tables, analysis and reproduction instructions.

## The starting point

Our objective was to minimize the total time passengers spend getting
from their call to their destination, while making online allocation
decisions on an ESP32 as well as on a PC. An elevator must serve both
requested floors and respect its own speed, acceleration, service range
and capacity. Future calls are not known to the allocator.

We first built a working system with three separate components: a request
generator, a building simulator and a basic allocation algorithm
(`alg_1`). The initial allocator assigned each request to a compatible
car using a simple estimate of its queued work. It grouped consecutive
requests with the same source floor, up to capacity, before delivering
them. This gave us a baseline rather than an attempt at an optimal solution.

To compare algorithms fairly, we added parallel simulations that share
the same generated requests, a headless mode for longer experiments,
separate session folders and combined benchmark reports. We distinguish
waiting time (call to pickup) from riding time (pickup to destination).
Their sum is journey time, the assignment's main optimization objective.
For a completed shared workload, minimizing mean journey time (AJT) is
equivalent to minimizing total journey time. We also track average
waiting time (AWT), the maximum wait and the 95th percentile of waiting
times, since an acceptable average can hide unusually long individual
waits.

The simulator and request generator remained on the PC when we added the
ESP32-S3-Zero. Using Wi-Fi and a shared C++ allocation core allowed us to
compare the same algorithms on both platforms without maintaining
independent Python and firmware implementations. The system was developed
as a simulator prototype, not as a physical elevator safety controller.

See the [problem definition](../Problem_Definition.md),
[system design](../High_Level_Design.md) and
[benchmarking methodology](../Benchmarking_Methodology.md).

## Classical routing, insertion and standby

The original baseline and nearest-car strategy were simple but did not
make good enough use of opportunities to carry passengers together.
We introduced directional methods (SCAN and LOOK) and more informed
allocation and routing strategies (ETA and minimum-cost insertion).
The linear testing controller, which visits every served floor in a
continuous sweep, also provided a deliberately simple reference behavior.

We investigated standby positioning: instead of leaving an idle elevator
where its last journey ended, it could reposition according to recent
source-floor demand and distance. We experimented with greedy and
weighted-distance floor selection using linear, exponential and quadratic
history decay. We also introduced door-free standby positioning with ETA
and combined standby positioning with LOOK. These are our own implemented
variants, not claims of exact reproduction of a published method.

The early comparisons gave an important indication that traffic intensity
matters. In the reported 309-request session, ordinary LOOK achieved an AJT
of 175.42 s, against 438.99 s for insertion and 1,427.46 s for the original
baseline. In the lighter 83-request session, insertion was faster than
LOOK (37.83 vs. 47.68 s). The original standby strategies did not improve
on ETA in the two higher-demand sessions. These early values are historical
transcriptions; the original run metadata and raw archives were not
available to recheck all of them.

This suggested that insertion can be effective with a small number of
requests, whereas directional routing can make better use of shared
trips when there is a backlog. Idle repositioning has limited opportunity
to help when cars are busy. We treated these as hypotheses to investigate
rather than assuming that any one method or fixed switching threshold
would be best for every building.

See [Preliminary experiments](Preliminary_Experiments.md),
[Advanced methods](../algorithms/advanced.md) and the
[algorithm catalog](../algorithms/Algorithm_Overview.md).

## The adaptive routing hypothesis

The next question was whether we could combine the strengths of insertion
and LOOK. We introduced a common hybrid assignment rule, using estimated
travel and an approximation of the work already assigned to each car.
Two fixed variants used this same assignment but different routing policies:
`alg_hybrid_insertion` and `alg_hybrid_look`. They provided controls
against which policy switching could be evaluated without also changing
the assignment rule.

The heuristic `alg_adaptive` chooses bounded insertion for relatively
small waiting queues and low occupancy, and LOOK when the queue is larger.
Insertion searches only a limited set of waiting requests and sends the next
stop, rather than committing a lengthy route. The LOOK policy groups
direction-compatible passengers. The choice is made again for each car
when it needs another stop. The thresholds are simple rules, not an
optimized traffic classification system.

We then asked whether a trained policy selector could make better routing
choices than our rule. The first neural model (`alg_nn_adaptive`) used
supervised learning on synthetic elevator snapshots, with a teacher that
evaluated insertion and LOOK until each snapshot was empty. It had 12
inputs, hidden layers of 16 and 8 units and one output (353 parameters).
The held-out synthetic test showed 73.11% classification accuracy on
non-tied decisions and an aggregate excess cost of 2.14% above the teacher's
best choice. The model was deliberately small enough for the target
microcontroller; training occurred offline.

The full simulator gave a less favorable result. Across 15 comparisons
on the original tower, with five seeds and three arrival rates, the
ordinary adaptive heuristic had the lowest mean AJT at every tested rate.
At the highest rate (0.18 requests/s), it achieved 188.60 s compared with
202.59 s for the network. At the lowest rate, the network tied fixed
hybrid insertion in every session. Training accuracy alone was therefore
not a reliable indication of improved online elevator service. A likely
limitation of the teacher was that its closed snapshots contained no
future arrivals.

See [Adaptive scheduling](../algorithms/adaptive.md),
[Learning experiments](Learning_Experiments.md) and
[Adaptive benchmark results](Adaptive_Benchmark_Results.md).

## Learning from ongoing traffic

We wanted to give learning a more realistic test before deciding whether
to use it in the final algorithm. The second neural selector
(`alg_nn_traffic`) starts from the adaptive heuristic and can override its
next routing choice. It has 17 inputs. Its training snapshots were collected
from the running simulator instead of only synthetic closed queues. A
teacher compared the two actions while replaying a common stream of
future assignments for 120 simulated seconds and then draining the
elevator; the cost also discouraged long waits. The network never sees
future requests during inference.

The teacher remained an approximation of the individual elevator's
scheduling problem. We split the data by simulation seed and included a
separate test building. The held-out model reduced teacher cost by only
0.075% relative to always following the heuristic.

The independent simulator comparison (18 groups, 108 runs) initially
looked promising: average journey time was 90.44 s for the traffic-aware
selector and 91.46 s for ordinary Adaptive, averaged equally across
sessions. Under heavy tower traffic it also improved substantially over
the first neural selector. However, across five additional seeds at that traffic rate, the
network’s mean AJT was 1.26% higher than the heuristic’s. Combining the
original three high-rate tower seeds and those five new seeds gave the
traffic-aware network a small 1.00% AJT advantage over the heuristic,
while its mean session maximum wait was 15.30% higher.

The lesson was not that machine learning cannot help, but that the
observed gain over a well-chosen heuristic was small and inconsistent.
We needed tests outside the original building and a closer look at the
distribution of waiting times.

See [Traffic-aware learning](Traffic_Aware_Learning.md) and its
[follow-up benchmark](Traffic_Aware_Followup_Benchmark.md).

## Generalizing to different buildings

A solution tuned only for Ariel Tower would not meet our design goal of
supporting arbitrary valid building and elevator configurations. We
introduced six additional test buildings with different layouts, capacities,
speeds, floor sets and elevator service zones, including a small
single-car residential building and a zoned high-rise.

We retained the existing controllers and both trained networks unchanged.
The generalization study used two arrival rates and three new seeds for
each building: 36 comparison sessions, 216 simulations and 49,968
completed journeys. Ordinary Adaptive led mean journey time at 113.62 s.
The first neural selector achieved 116.87 s and the traffic-aware network
118.04 s, although the latter reduced some tail waiting metrics.

The best choice depended on the workload; in particular, small elevators
could develop long queues even when the same nominal request rate was
manageable in a larger building. These results challenged the favorable
tower-only observations about the learned selector and suggested a new
question: could we reduce unusually long waits without disrupting the
routing behavior that gave good overall throughput?

See [Building generalization](Building_Generalization.md) and its
[results](Building_Generalization_Results.md).

## Hard age priority

We tried two age-sensitive controllers (`alg_age_adaptive` and
`alg_age_look`). In these variants, the oldest unresolved request takes
priority once its age reaches a threshold based on the elevator's
estimated service cycle, with a minimum of 120 seconds. The car can then
override its ordinary routing choice to reach that request.

The experiment compared eight algorithms on three buildings with fresh
seeds: 18 sessions, 144 simulations and 34,272 completed journeys. The
intervention did not work as intended. Mean journey time was 376.59 s
for hard age-adaptive versus 183.17 s for ordinary Adaptive. Hard age-LOOK
was similarly worse than its corresponding hybrid LOOK baseline.
In this implementation, forcing priority could interfere with
directional grouping and efficient service, making congestion and long
waits worse instead of relieving them.

We decided not to use hard priority as the final method. The experiment
also suggested that age should influence routing as a preference rather
than replace the normal decision whenever a threshold is crossed.

See the [hard age algorithm](../algorithms/age_sensitive.md) and
[benchmark results](Age_Sensitive_Benchmark_Results.md).

## Soft age priority

The next approach was deliberately less disruptive. The two soft age
variants retain the normal hybrid routing policies. Only when an empty
car uses LOOK do they compare the standard LOOK choice with a candidate
starting in the opposite direction. A bounded bonus for the waiting
ages of the passengers that could board is compared against the
estimated additional service cost and a direction-choice penalty.
Insertion and the routing of onboard passengers are unchanged.

We evaluated ten algorithms on the same three buildings as the hard-age
study, using new seeds: 18 sessions, 180 simulations and 42,330
completed journeys. This largely avoided the severe performance loss
of the hard intervention. In that same experiment, soft age-adaptive
had an AJT of 180.31 s, compared with 351.66 s for hard age-adaptive
and 179.22 s for ordinary Adaptive. Soft age-LOOK slightly improved
mean session maximum wait relative to hybrid LOOK.

This did not yet establish a meaningful advantage over ordinary
Adaptive or LOOK. The soft preference is only applicable to certain
routing decisions, especially when a car is empty, so it may have few
opportunities to help a heavily loaded elevator. Rather than repeatedly
tuning on these same results, we retained the new variants and prepared
a broader final benchmark.

See the [soft age algorithm description](../algorithms/soft_age.md) and
[soft age benchmark](Soft_Age_Benchmark_Results.md).

## Hardware feasibility before the final comparison

The ESP32 requirement was part of the design throughout this research.
Before making the final selection, we measured six of the controllers
on the physical ESP32-S3-Zero using a common tower workload of 21 requests,
including both neural selectors. The tests completed, indicating that
even the compact neural policies were practical for this workload.
We measured allocation operation time, sampled free heap and Wi-Fi RPC
latency separately.

The comparison also exposed a repeatable PC/ESP32 insertion-order
difference in the adaptive family. Assignment remained valid and the
aggregate journey times were almost identical, but some individual
event times and service order differed. Thus the shared implementation
does not establish exact platform equivalence. These results were a
feasibility check on one workload, not a worst-case latency or hardware
stress test. Soft Age Adaptive itself was not part of that six-controller
batch.

See [ESP32 performance evaluation](ESP32_Performance.md) and
[ESP32 benchmark results](ESP32_Benchmark_Results.md).

## The final comparison

Instead of another narrowly targeted experiment, we chose ten controllers
from the research and tested them across ten building configurations.
The design used three new seeds (64–66), mixed traffic at 0.04, 0.08 and
0.18 requests/s, and uniform, up-peak and down-peak traffic at
0.08 requests/s. This produced 180 shared-request comparisons, 1,800
individual PC simulations and 291,700 completed passenger journeys.
The traffic-pattern comparison is only at the middle rate, not a complete
factorial grid. Repeated seeds also share arrival-time sequences across
conditions.

The final results were as follows, in simulated seconds (equal-weight
means of the 180 session averages):

| Controller | AWT | AJT |
| --- | ---: | ---: |
| Soft Age Adaptive | 42.53 | 65.27 |
| Adaptive | 42.63 | 65.41 |
| NN Adaptive | 43.29 | 66.02 |
| Soft Age LOOK | 44.03 | 66.33 |
| Traffic-aware NN | 43.25 | 66.37 |
| Hybrid LOOK | 44.10 | 66.52 |
| Standby LOOK | 51.13 | 74.81 |
| Classical LOOK | 56.71 | 81.44 |
| Hybrid Insertion | 69.82 | 91.72 |
| Original baseline | 280.98 | 297.72 |

Soft Age Adaptive achieved the lowest overall AWT and AJT under both
equal-weight and passenger-weighted aggregation. Its mean journey time
was 78.08% lower than the original baseline, and 19.86% lower than
classical LOOK. Ordinary Adaptive was only 0.14 s behind it, so the
difference between the two is small. The broader results also confirmed
the value of the alternatives: traffic-aware learning performed well on
several tail metrics, and ordinary LOOK or standby LOOK performed best
in the heavily loaded single-car residential subset.

We selected Soft Age Adaptive (`alg_soft_age_adaptive`) for the release
because it had the best observed overall passenger service performance
in the final study, with interpretable, bounded routing searches and no
dependency on learned weights for its decisions. We retain the simpler
Adaptive as a close baseline and do not claim that the extra age
preference is guaranteed to improve every workload.

See the [final benchmark protocol](Final_Benchmark.md) and the complete
[final results](Final_Benchmark_Results.md).

## Validation of the selected controller on the ESP32

Selection based on PC simulation alone was not enough. We ran the final
controller on the physical board and compared it with the PC in four
workloads: the tower, a five-car zoned high-rise, a heavily loaded
single-car residential building, and a down-peak residential case in
which the soft age preference had intervened on the PC.

All 367 requests completed on each platform. The high-rise and both
residential comparisons had matching passenger events and stop logs.
The down-peak workload also recorded five matching soft-age switches.
The tower reproduced the earlier route-order discrepancy, with an
aggregate AJT difference of approximately 0.006 s despite larger
individual timestamp differences.

The maximum measured non-empty planning time was 37.943 ms and the
minimum sampled free heap was 243.7 KiB. These results support operating
the selected allocation method on the ESP32 in our simulator under the
tested workloads. They are not guarantees of worst-case computation
time, long-duration stability, temperature, or real-world elevator safety.

See [Soft Age Adaptive — ESP32 validation](Soft_Age_ESP32_Validation.md).

## Outcome and remaining limitations

The research led from basic dispatching to a configuration-driven,
adaptive online algorithm suitable for the PC and ESP32 prototype.
The unsuccessful and mixed experiments were important: the early
standby rules did not consistently help, neither neural selector
demonstrated a robust mean-time advantage across buildings, and hard
age priority substantially harmed service. Soft age priority provided
a more restrained intervention and was ultimately selected using the
broader benchmark rather than a single favorable experiment.

Our result is empirical, not proof of global optimality. The traffic
and buildings are synthetic, the comparisons share some arrival-time
sequences, and extreme waits can still occur under heavy load. The
hardware workload coverage is narrower than the PC study. Further
investigation could focus on the heavily loaded single-car case and
the reproducible cross-platform route-order difference.

For the final method itself, see [Soft Age Adaptive](../algorithms/soft_age.md).
The [complexity analysis](../algorithms/Complexity_Analysis.md) compares the
computational bounds of every implemented controller and explains why the
final method limits speculative route search.
The research repository retains the alternative controllers, scripts,
fixtures and reports for reproducibility. The
[standalone release](https://github.com/SyroSama123/I2SE_Ex3/releases/latest)
uses the selected controller for normal use on Windows and Linux.

The [research guide](../../research/README.md) indexes the complete
experiment record and reproduction commands.
