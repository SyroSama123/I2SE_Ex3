# Advanced allocation algorithms

The ETA, insertion and four original standby variants use the shared C++ core. Elevator eligibility requires both endpoints to be served. Travel estimates use configured acceleration a and maximum speed v: for distance d <= v²/a, T=2 sqrt(d/a); otherwise T=d/v+v/a. Stop estimates include configured door times and mean handling time per passenger. Estimates use last-passed floor and remaining committed stops, not exact velocity or remaining door time.

## ETA
Append pickup and dropoff to each candidate's pending route; choose the smallest estimated pickup time, including remaining committed and pending routes. Ties use elevator ID. Routes already sent to the simulator are immutable. Assignment time is $O(E\log(F+1)+E(R+1))$, where $E$ is the number of elevators, $F$ the maximum served-floor count and $R$ the largest combined pending/committed route length among cars.

## Minimum-cost insertion
For each eligible car enumerate all ordered pickup/dropoff insertion positions in its pending route. Reject candidates whose simulated occupancy exceeds capacity. Minimize incremental sum of estimated dropoff times plus the committed-route delay for the new passenger. Existing passengers' request times cancel when comparing incremental cost. This is a heuristic with an immutable committed prefix, not a global optimum. Separate stops at the same floor are not merged. Assignment time is $O(E\log(F+1)+E(R+1)^3)$, with $O(R+1)$ auxiliary route storage.

## Standby variants
The four original standby variants use the ETA dispatcher. When an idle car has no pending work, choose a permitted standby floor from recent source-floor demand. Keep at most 256 requests; evaluate age relative to the most recent request timestamp. Window W=max(60,14400/(1+history size)) seconds. With z=age/W, decay is max(0,1-z) for linear, exp(-z) for exponential, max(0,1-z²) for quadratic and greedy. Weight at floor x is 0.7 times summed decayed demand plus 0.3 exp(-(x-current floor)²/2). Greedy maximizes weight; the other three minimize sum of weight times absolute distance across accessible floors. Ties prefer shorter repositioning. Complexity O(H log(F+1) + F²) per weighted-distance standby decision, or O(H log(F+1) + F) for the greedy variant, with H<=256 and F accessible floors. This is a bounded-history adaptation, not an exact replication of the published standby strategy. It uses immediate idle repositioning rather than an idle threshold; cars may choose the same standby floor. The simulator currently treats empty repositioning stops as normal door cycles. The simulator stops initiating empty standby movements once generation is stopped and there is no remaining passenger work; already committed moves finish.

## Session comparison
For a completed comparison, its root benchmark.json includes every participating algorithm, ascending metric rankings, first-ranked algorithm per metric, exact-tie groups, and percent reduction relative to alg_1 if included and the baseline metric is nonzero. Null metrics are excluded from rankings. Default parallel limit remains 10; select subsets explicitly to compare algorithms beyond that limit.

## Additional standby variants

`alg_standby_clean` uses the same ETA dispatcher and quadratic standby scoring as `alg_standby_quadratic`. The simulator skips the door cycle for an empty repositioning trip. `alg_standby_look` uses the existing LOOK assignment and directional boarding logic, with the same quadratic standby score when a car has no assigned or onboard passengers. Repositioning trips are committed until arrival; requests arriving during the trip are served afterward. The old variants retain their door cycles. The new variants use the same three-element stop representation; the simulator identifies empty standby trips using the selected algorithm and passenger state. No contract schema changes are required. The history clock remains the most recent request timestamp, not continuously advancing time.

The LOOK standby variant is an experimental combination, not a reproduction of a published algorithm. The standby variants do not switch between insertion and LOOK; that capability belongs to the separate [adaptive controllers](adaptive.md).

See [Complexity analysis](Complexity_Analysis.md) for the derivation, including
capacity checks, route copies, standby history maintenance and other operations.
