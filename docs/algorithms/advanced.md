# Advanced allocation algorithms

All six use the shared C++ core. Elevator eligibility requires both endpoints to be served. Travel estimates use configured acceleration a and maximum speed v: for distance d <= v²/a, T=2 sqrt(d/a); otherwise T=d/v+v/a. Stop estimates include configured door times and mean handling time per passenger. Estimates use last-passed floor and remaining committed stops, not exact velocity or remaining door time.

## ETA
Append pickup and dropoff to each candidate's pending route; choose the smallest estimated pickup time, including remaining committed and pending routes. Ties use elevator ID. Routes already sent to the simulator are immutable. Complexity O(E R), where R is route length.

## Minimum-cost insertion
For each eligible car enumerate all ordered pickup/dropoff insertion positions in its pending route. Reject candidates whose simulated occupancy exceeds capacity. Minimize incremental sum of estimated dropoff times plus the committed-route delay for the new passenger. Existing passengers' request times cancel when comparing incremental cost. This is a heuristic with an immutable committed prefix, not a global optimum. Separate stops at the same floor are not merged. Time O(E R³), temporary route storage O(R).

## Standby variants
All use the ETA dispatcher. When an idle car has no pending work, choose a permitted standby floor from recent source-floor demand. Keep at most 256 requests; evaluate age relative to the most recent request timestamp. Window W=max(60,14400/(1+history size)) seconds. With z=age/W, decay is max(0,1-z) for linear, exp(-z) for exponential, max(0,1-z²) for quadratic and greedy. Weight at floor x is 0.7 times summed decayed demand plus 0.3 exp(-(x-current floor)²/2). Greedy maximizes weight; the other three minimize sum of weight times absolute distance across accessible floors. Ties prefer shorter repositioning. Complexity O(H log F + F²) per standby decision, with H<=256 and F accessible floors. This is a bounded-history adaptation, not an exact replication of the published standby strategy. It uses immediate idle repositioning rather than an idle threshold; cars may choose the same standby floor. The simulator currently treats empty repositioning stops as normal door cycles. No repositioning is initiated after request generation stops and waiting passengers are exhausted.

## Session comparison
The root benchmark.json includes all completed participating algorithms, metric rankings (ascending), first-ranked algorithm per metric, and percent reduction relative to alg_1 if included and baseline is nonzero. Null metrics are excluded from rankings. Default parallel limit remains 10; select subsets explicitly to compare the eleventh algorithm.
