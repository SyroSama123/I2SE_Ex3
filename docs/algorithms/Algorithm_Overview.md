# Allocation algorithms

The project retains 22 algorithm identifiers for comparative research.
The interactive simulator can select any of them, or they can be passed
explicitly on the terminal.

**Selected final controller: [Soft Age Adaptive](soft_age.md)**
(`alg_soft_age_adaptive`). Read that document for a detailed description of
the chosen method, implementation, measured results and limitations.
For a comparison of the computational costs of all 22 controllers, see
[Complexity analysis](Complexity_Analysis.md).

## Catalog

| Identifier | Brief description / method |
| --- | --- |
| `alg_1` | Original simple queued-job baseline. |
| `alg_linear` | Linear sweep that visits the car's served floors in direction order and reverses at its endpoints. |
| `alg_nearest` | Choose the nearest compatible elevator; see [Nearest](alg_nearest.md). |
| `alg_scan` | Directional SCAN, including service-range turnaround stops; see [SCAN](alg_scan.md). |
| `alg_look` | Directional LOOK, turning at outstanding work rather than unused endpoints; see [LOOK](alg_look.md). |
| `alg_eta` | Estimated pickup-time allocation; see [Advanced methods](advanced.md). |
| `alg_insertion` | Minimum-cost insertion into the pending route; see [Advanced methods](advanced.md). |
| `alg_standby_greedy` | Idle repositioning based on a greedy recent-demand score. |
| `alg_standby_linear` | Standby repositioning with linear demand decay. |
| `alg_standby_exp` | Standby repositioning with exponential demand decay. |
| `alg_standby_quadratic` | Standby repositioning with quadratic demand decay. |
| `alg_standby_clean` | Quadratic standby with door-free empty repositioning. |
| `alg_standby_look` | Directional LOOK with standby repositioning when idle. |
| `alg_hybrid_insertion` | Common hybrid assignment, fixed bounded insertion. |
| `alg_hybrid_look` | Common hybrid assignment, fixed directional LOOK. |
| `alg_adaptive` | Heuristic selector between hybrid insertion and LOOK. |
| `alg_nn_adaptive` | Supervised neural network selector between insertion and LOOK. |
| `alg_nn_traffic` | Traffic-aware supervised model that may override the heuristic policy choice. |
| `alg_age_adaptive` | Adaptive controller with hard age-priority intervention. |
| `alg_age_look` | Hybrid LOOK with hard age-priority intervention. |
| `alg_soft_age_look` | Hybrid LOOK with the bounded age-based direction preference. |
| **`alg_soft_age_adaptive`** | **Final chosen controller**: adaptive insertion/LOOK with the soft age preference for an empty car's LOOK decisions. |

## Original testing baselines

- **`alg_1`:** Estimate the queued work of each eligible elevator using the sum
  of each queued job’s travel distance plus a fixed two-floor-equivalent
  stop penalty, add the distance to the new source, and divide by configured
  maximum speed. Choose the lowest score, breaking ties by elevator ID. At
  planning time, take consecutive jobs from the same source up to effective
  capacity, then visit their destinations in order of distance from that
  source (lower floor first on a tie). This score is a simple proxy, not
  exact predicted travel time.
- **`alg_linear`:** Assign calls round-robin among cars serving both endpoints.
  Each car starts by opening at its served starting floor, then visits its
  own served floors in order, reversing at its endpoints. At each stop it
  unloads matching destinations and boards assigned, waiting passengers
  heading in the next sweep direction, subject to capacity. It opens at
  every visited floor even without passengers while generation is active.
  After generation stops it continues sweeping while it has passenger work
  and finishes committed movement before idling.

## Further method descriptions

- [Advanced allocation and standby variants](advanced.md)
- [Adaptive scheduling and supervised selection](adaptive.md)
- [Traffic-aware learning](../research/Traffic_Aware_Learning.md)
- [Hard age-based priority](age_sensitive.md)
- [Final Soft Age Adaptive design](soft_age.md)

All policies run in the shared C++ native core. The PC executable and ESP32
firmware use that core, rather than separate implementations of the algorithms.

Run a selected method from the project root, for example:

```cmd
py main.py alg_soft_age_adaptive
```

For explicit comparisons, list the desired names:

```cmd
py main.py alg_soft_age_adaptive alg_adaptive alg_look --headless 1800 --rate 0.08 --seed 42
```

The default parallel limit is 10. The `all` selector takes the first names
alphabetically up to that limit, so it is preferable to explicitly choose
the intended comparison group for research. See
[terminal usage](../../README.md#terminal-reference) and
[research results](../../research/README.md).
