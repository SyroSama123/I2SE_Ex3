# Nearest Elevator

For each request, filter elevators by source and destination service coverage, then minimize absolute distance from the last passed floor to the source. Break ties by elevator ID. Retain the original FIFO batch route policy and configured capacity.

Pseudocode: filter eligible cars; select minimum (distance, ID); append request to selected car's queue.

With E elevators and F maximum service floors, both endpoint checks use binary search in each car’s sorted served floors, so filtering and selection take O(E log(F+1)) time, excluding amortized queue growth. Queue storage is O(R) for R pending requests. The policy is feasible but not globally optimal; it ignores workload and speed. No external paper is required for this elementary baseline.

See [Complexity analysis](Complexity_Analysis.md) for the detailed time
and space bounds for this method and the remaining controllers.
