# Soft age-based routing

The hard age-based policies were meant to reduce excessive waits. In
sessions 54–71 they instead increased average journey time and the
number of very long waits compared with their respective baselines.
See [Age-sensitive benchmark results](../research/Age_Sensitive_Benchmark_Results.md).

A possible explanation is that repeatedly overriding a directional
route sacrifices shared service opportunities. The following experiment
asks whether a smaller, continuous preference for old requests can
help without interfering with trips already in progress.

Two modes use the same soft preference:

- `alg_soft_age_look`: uses hybrid LOOK with the new direction choice.
- `alg_soft_age_adaptive`: keeps the original adaptive insertion/LOOK
  selector. Insertion decisions and insertion boarding are unchanged.
  The soft preference is used only when the selector chooses LOOK.

Both use the same elevator-assignment rule as the existing hybrid
controllers. The request generator, simulator motion and handling,
and dynamic boarding rules are unchanged. This is not a neural network
or a reinforcement-learning algorithm.

## Where age can influence the route

If passengers are onboard, the elevator follows ordinary hybrid LOOK
(or the original adaptive insertion policy when selected). The soft rule
does not interrupt a trip to redirect the car toward an older request.
It affects only LOOK decisions with an empty car and waiting passengers.

At such a decision, evaluate ordinary LOOK twice, starting with the
previous direction and with its opposite. LOOK may itself turn around
when there are no suitable stops ahead. The two results are therefore
the ordinary LOOK choice and one possible alternative, not necessarily
two distinct floors. Their boarding directions are included in the
comparison.

At each candidate stop, estimate the group of passengers that would be
picked up by normal LOOK boarding: people waiting at that floor, going
in the selected direction, in queue order, up to the car's capacity.
Do not count passengers whose requests are not yet available. If either
candidate has no eligible group, or both choices are identical, retain
the ordinary LOOK result.

## Cost and age preference

Use the car's existing estimated service cycle, denoted by C:

```text
C = max(1, travel_time(lowest_served_floor, highest_served_floor)
           + 2 * door_time + 2 * mean_handling_time)
```

This is the same configuration-dependent estimate used in the hybrid
and hard age-based algorithms. It is not a measured round-trip time.

For a candidate that can board n passengers, define its immediate
service cost:

```text
cost = (travel_time(current_floor, candidate_floor) + door_time) / n
       + mean_handling_time
```

This approximates the travel and door overhead per passenger served at
the next stop. It is not a forecast of the total route or journey time.
The travel-time calculation accounts for configured acceleration and
maximum speed. Dividing by the boardable group size favors efficient
shared service rather than treating every pickup as a separate trip.

Let a be the age of the oldest passenger in the candidate's boardable
group (latest observed simulated time minus request timestamp, bounded
below by zero). The age bonus is:

```text
bonus(a) = 0.5 * C * a / (a + C)
```

At age zero the bonus is zero. At age C it is 0.25 C, and at age 3 C
it is 0.375 C. It approaches 0.5 C as age increases, so the bonus cannot
grow without bound. The constants are initial design choices, fixed
before benchmarking, not learned or fitted parameters.

Compare the alternative with the ordinary LOOK choice:

```text
extra_cost = max(0, cost_alternative - cost_baseline)
penalty    = 0.1 * C
bonus_gain = bonus_alternative - bonus_baseline

choose alternative if bonus_gain > extra_cost + penalty
```

The direction-choice penalty avoids changing the default route merely
because there is a small age difference. Clamping extra cost at zero
ensures that an alternative with no positive age advantage cannot win
even if its immediate estimated service cost is lower. Ties retain the
baseline. Both choices obey the normal LOOK boarding direction; new
arrivals before the doors open may join the group under the usual
boarding and capacity rules.

Unlike the hard priority mechanism, no single waiting-time threshold
forces a routing change, and no relief or exclusive delivery stops are
introduced. This conservative policy still has limitations: an older
request beyond the next candidate stop is not directly scored; the
bonus difference can shrink if both groups have waited a long time;
and if an elevator rarely becomes empty the rule has few opportunities
to affect its decisions. It does not guarantee a bound on waiting time
or prevent starvation in all possible arrival streams. The experiment
will show whether this limited intervention is useful.

## Implementation and observability

The shared C++ implementation is in
`allocation_algorithm/native/soft_age.h`. It reuses the original
hybrid LOOK, travel-time and cycle-time functions. Computing the two
candidates and their groups takes linear time in the car's waiting
queue and needs constant extra space (the candidate stops contain
no passenger lists). It does not copy the waiting queue, search
complete routes or perform model inference.

The PC native executable and ESP32 firmware include the same core.
Both modes retain dynamic boarding and the existing building-specific
assignment and capacity rules. As with the previous age-sensitive
controller, the age calculation uses the allocator's observed event
clock, not the wall clock. The clock can lag the current simulated
time between events.

The existing `policy_stats.json` output now includes all four
age-sensitive algorithms. For each car, the soft modes report:

- `insertion`: ordinary adaptive insertion decisions.
- `look`: LOOK decisions, including any soft age direction choices.
- `soft_age_comparisons`: decisions with an empty car where the two
  candidate choices are distinct and both have an eligible group.
- `soft_age_switches`: comparisons where the alternative is selected.

The last count is a subset of comparisons, which is itself a subset
of LOOK decisions. Comparing these counts helps determine whether the
new preference affects behavior at all. Zero comparisons means there
was no eligible two-choice decision, not necessarily that passengers
never waited a long time. The hard age variants report ordinary
`insertion`, `look` and `priority` decision counts as before, but these
are now written to the session files. Counts refer to decisions, not
to passengers or durations.

## Experiment

After rebuilding the native executable, run from Windows CMD:

```cmd
research\run_soft_age_experiments.bat
```

The default comparison grid covers the same three buildings as the
hard-age experiment, the same two arrival rates (0.08 and 0.18
requests/s), and fresh seeds 61–63. The ten algorithms include the
eight hard-age experiment participants and the two soft variants.
This produces 18 comparison sessions (180 individual runs) of 1,800
simulated seconds of request generation plus the drain period.

The direct paired comparisons are soft adaptive vs adaptive and
soft LOOK vs hybrid LOOK. Compare each soft variant with its hard
age counterpart as well. Use AWT, AJT, p95 and maximum waiting time,
the counts of waits over 300 and 600 seconds, and simulation duration.
Use the decision statistics to interpret the outcomes. A low switch
rate and identical metrics would indicate little behavioral change,
not evidence that soft priority solved long waits.

If the parameters are subsequently tuned, use different seeds for
the next evaluation. The subsequent PC [soft age experiment](../research/Soft_Age_Benchmark_Results.md) and
[final benchmark](../research/Final_Benchmark_Results.md) evaluate these modes.
[ESP32 results](../research/ESP32_Benchmark_Results.md) cover Soft Age LOOK;
the [selected-controller hardware validation](../research/Soft_Age_ESP32_Validation.md)
then tested Soft Age Adaptive across four workloads and three buildings.
The targeted residential down-peak run recorded five actual soft-age
direction switches on both platforms, with identical event and stop logs.
