# Optimization problem

## System model

A building contains a set of floors $F$ and a set of elevators $E$. Each
elevator $e$ serves a configured subset $F_e$ of those floors, has an initial
position, maximum speed and acceleration, door timings and capacity. Floors
may be negative or nonconsecutive. A passenger submits a destination call
before entering a car. The passenger does not select the car.

Represent a request $i$ as $(id_i, t_i, s_i, d_i)$: identifier, simulated
arrival time, source floor and destination floor. The set of requests is not
known in advance. Upon arrival the allocator has to choose a compatible
elevator and subsequently decide its route based on its current state and
the requests known so far. Future calls are not available to the online
algorithm.

The request generator only emits pairs for which at least one elevator
serves both floors. A single request is a direct trip; transfer routing
between elevators is not modeled.

## Objective

Let $p_i$ be the pickup time and $q_i$ the dropoff time of passenger $i$.
The assignment refers to the complete journey as waiting time. To avoid
ambiguity, the implementation distinguishes three measurements:

```math
W_i=p_i-t_i,qquad R_i=q_i-p_i,qquad J_i=q_i-t_i=W_i+R_i.
```

The optimization problem is to minimize:

```math
\min \sum_{i=1}^{N} J_i
```

subject to the constraints below. Average journey time (AJT) is the same
objective divided by the number of passengers $N$. On a shared workload
where every request completes, minimizing one minimizes the other. Average
waiting time (AWT) in the simulator specifically means the pre-boarding
component $W_i$, not the entire journey. We also record riding time,
maximum wait, the 95th percentile of waits, and the time until the final car
becomes idle after the workload drains.

## Constraints

- Each request is allocated to one car whose service floors contain both
  source and destination.
- Pickup must occur at its source, after the request arrives; dropoff must
  occur at its destination, after pickup. The current implementation keeps
  the assigned car for the entire request, including when a car is full. No
  replacement request or transfer is generated.
- Cabin occupancy cannot exceed configured maximum persons or weight. The
  modeled weight is 75 kg per person, capped by the individual car's weight
  limit. The effective capacity is the minimum of the person limit and
  max(1, floor(weight limit / 75)).
- The included allocation algorithms select stops from their permitted service floors. It moves continuously
  between stops with configured acceleration and speed limits, decelerating
  to rest before opening doors.
- Door opening and closing take time. Passenger handling adds time for
  every boarding and unloading passenger. Pickup and dropoff event times
  are measured at full door opening, not the end of handling.
- Requests arrive online, and a finite benchmark is complete only after
  every generated passenger has been served.

## Practical optimization

An offline optimum with advance knowledge of future calls can be used as a
reference, but it is unavailable to an online controller. Exhaustive search
over assignments and stop permutations is expensive. An online controller instead uses
a cost estimate and bounded local routing decisions, appropriate for running
on a microcontroller. We do not claim global optimality or a strict upper
bound on passenger waiting time.

The chosen method is Soft Age Adaptive. It uses common hybrid assignment,
switches between bounded insertion and directional LOOK, and applies a
limited age-dependent preference to empty-car LOOK decisions. See
[the method](algorithms/soft_age.md) and
[the final evaluation](research/Final_Benchmark_Results.md).

The scope is a discrete-time software simulation and a physical ESP32
allocation controller communicating with that simulation. Actual lift
mechanics, safety interlocks, passenger weight sensors, elevator transfers,
failover and physical energy usage are outside this implementation.
