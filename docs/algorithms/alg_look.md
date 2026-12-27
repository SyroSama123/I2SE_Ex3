# Directional LOOK

Uses the same nearest-compatible dispatch and dynamic boarding as SCAN. Select the nearest eligible forward stop. When none remains, reverse without travelling to the service boundary; if opposite-direction origins lie ahead, travel to the furthest such origin and reverse there. A fallback reaches an outstanding origin or destination if neither directional search yields a stop. Idle cars stay idle.

Capacity and service restrictions are configuration-driven. Stops are committed one at a time, with no mid-leg preemption. Planning scans O(R) requests; boarding can have quadratic worst-case vector-shifting cost, nearest-compatible dispatch O(E log(F+1)), storage O(R+EF), where R is pending/onboard requests, E elevators, F maximum service floors. No global optimality guarantee.

Background: https://medium.com/@anuragkumbhare2043/designing-a-smart-elevator-system-lift-scheduling-at-scale-b9b26e008e88

See [Complexity analysis](Complexity_Analysis.md) for the detailed time
and space bounds for this method and the remaining controllers.
