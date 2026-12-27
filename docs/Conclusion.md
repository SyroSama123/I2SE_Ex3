# Conclusion

The project implements a complete software prototype for online destination
dispatch. A seeded request generator produces feasible trips, the building
simulator models car movement and passenger handling, and the allocation
controller runs the same C++ implementation on either a PC or an ESP32 over
Wi-Fi. The 3D GUI visualizes the simulation, while headless comparisons make
larger experiments practical.

We evaluated classical routing, estimated-time and standby methods,
route insertion, hybrid routing, heuristic and neural policy selection,
and age-based priority. The final PC benchmark compared ten selected methods
in 180 paired sessions across ten building configurations, six workload
conditions and three fresh seeds. All 1,800 simulations completed, accounting
for 291,700 journeys.

| Algorithm | Average waiting (s) | Average journey (s) |
| --- | ---: | ---: |
| Soft Age Adaptive | 42.53 | 65.27 |
| Adaptive | 42.63 | 65.41 |
| Hybrid LOOK | 44.10 | 66.52 |
| Classical LOOK | 56.71 | 81.44 |
| Original baseline | 280.98 | 297.72 |

These are equal-weight means across the 180 sessions. Soft Age Adaptive
had the lowest overall observed waiting and journey times, reducing
average journey time by 78.08% relative to the original baseline. Its
advantage over ordinary Adaptive was only 0.14 seconds. It is the selected
controller because of its overall measured performance and bounded,
interpretable scheduling decisions, not because it is proven optimal.
The neural controllers were competitive, and traffic-aware learning had
better results on some tail measures. Classical LOOK was particularly
effective in the heavily loaded single-car subset.

The selected controller was subsequently tested on the physical ESP32
in four workloads (tower, zoned high-rise, and two single-car residential
traffic patterns). All 367 requests completed on each platform, with no invalid assignments
or recorded capacity violations. The high-rise and both residential passenger
event and stop logs were byte-identical. The tower reproduced a small
insertion-route ordering difference, changing AWT by 0.083 s and AJT by
0.006 s. Maximum observed non-empty planning time was 37.943 ms, and at
least 243.7 KiB of sampled free heap remained. The entire headless simulation
ran faster than real time in all four cases. Both insertion and LOOK were exercised; the targeted residential
down-peak run recorded five soft-age direction switches on both platforms
and byte-identical event and stop logs. All 14 automated regression tests passed (29.804 s).

These results support the selected controller's practical use on the
ESP32 with the PC simulator. They apply to our synthetic traffic model,
tested configurations and seeds; they do not establish global optimality,
a strict bound on long waits, worst-case computation time or safe operation
of a physical elevator. The remaining tower route discrepancy is documented rather than
treated as exact platform equivalence.

For the complete sequence of experiments and the reasoning behind the
final selection, see the [research process](research/Research_Process.md).
For the theoretical computation and memory bounds, see the
[complexity analysis](algorithms/Complexity_Analysis.md).
Further details are in the
[final PC benchmark](research/Final_Benchmark_Results.md),
[earlier ESP32 results](research/ESP32_Benchmark_Results.md) and
[selected-controller ESP32 validation](research/Soft_Age_ESP32_Validation.md).
