# Benchmarking methodology

## Fair comparison

Use identical building configuration, rate, traffic pattern, generated
requests and generation duration. Each comparison shares one request
generator; every algorithm has its own simulator and allocator state.
Stop generation at the same simulated time and drain all passengers.
Check generated, assigned, picked-up and dropped-off counts before comparing
results. Use multiple seeds and heterogeneous buildings; preserve metadata
and executable/source fingerprints. Repeated seeds across buildings or
patterns need not be independent arrival-time samples.

Each simulator has a separate handling-time random stream initialized with
the building seed. Different stop orders can associate different samples
with individual passengers; a shared input stream does not imply identical
per-passenger handling durations.

## Metrics

All passenger-service times are measured in simulated seconds. With request
time t, pickup time p and drop-off time q:

- Waiting time = p - t.
- Riding time = q - p.
- Journey time = q - t = waiting + riding.
- Total journey time = sum of each completed passenger's journey time
  (the optimization objective).
- AWT and AJT = mean waiting and journey time respectively.
- P95 = sorted waiting samples at one-based rank ceil(0.95 × count).
- Maximum waiting time = largest individual waiting time in the run.
- Simulation duration = elapsed simulated time until generation has stopped
  and all cars are idle with no pending passengers.

The current event records use the original request timestamp for ASSIGN
and the full door-open timestamp for PICKUP and DROPOFF. Empty samples report
null for averages, maximum and percentile; passenger counts and summed
passenger waiting/journey times are zero. Final session metadata is marked complete after all comparison
participants finish. Real elapsed computation and network times are separate
from simulated passenger service.

## Aggregation and interpretation

Within a shared completed workload, total journey time and AJT have the
same ranking when all algorithms serve the same number of passengers.
Across workloads, distinguish equal-weight session means from pooled
passenger means. A mean of session p95 values is not the pooled p95;
likewise averaging session maximums is not the worst observed wait.

Rank lower times first (the simulator reports exact numeric ties; research
analyses document their own numerical tolerances). Record incomplete runs
separately. No empirical result proves global optimality, platform equivalence
for all inputs or a guaranteed maximum waiting time.

For actual experiment protocols and results, see the
[research guide](../research/README.md#research-reports).

For theoretical running time and memory requirements, see the
[algorithm complexity analysis](algorithms/Complexity_Analysis.md). Big-O
bounds describe allocator operations; they are not passenger service times
or measured hardware latencies.
