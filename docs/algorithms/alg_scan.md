# Directional SCAN

Nearest-compatible dispatch (same as LOOK) and one committed stop at a time. Maintain direction, waiting and onboard lists per car. Select nearest forward destination or compatible-direction pickup with capacity available. When no forward stop remains, travel to the configured service endpoint before reversing. Idle cars with no jobs stay idle. The current simulator opens doors at endpoint turnaround stops even without passengers; this is a SCAN variant, not a door-free turnaround implementation.

At door opening, unload destination passengers, then board waiting passengers travelling in the current direction, up to capacity. At endpoints reverse direction. A fallback selects an outstanding origin or destination if no directional stop is available. All destinations follow pickup, and only eligible cars receive requests. No global optimality claim.

Planning scans O(R) pending/onboard requests per car; boarding scans these requests but vector erasure can cause quadratic worst-case shifting. Nearest-compatible dispatch takes O(E log(F+1)) for sorted service floors. Space O(R+EF). Non-preemptive movement means new requests cannot interrupt a committed leg.

Background: https://medium.com/@anuragkumbhare2043/designing-a-smart-elevator-system-lift-scheduling-at-scale-b9b26e008e88

See [Complexity analysis](Complexity_Analysis.md) for the detailed time
and space bounds for this method and the remaining controllers.
