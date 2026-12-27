# Generalization to different buildings

The previous comparison evaluated the traffic-aware controller with a
small set of building configurations. The following configurations are
new, synthetic test cases. None was used to train or select either model
in this experiment. The existing building files and default configuration
are unchanged.

| Configuration | Floors | Elevators | Effective capacities (people) | Main difference |
|---|---:|---:|---|---|
| `residential_single` | 9 (-1–7) | 1 | 6 | One slow, small car |
| `hotel_twin` | 17 (-2–14) | 2 | 4, 14 | Large differences in speed and capacity |
| `hospital_three` | 14 (-2–11) | 3 | 18, 12, 8 | Overlapping partial-service zones, longer handling, lobby at floor 1 |
| `office_four` | 28 (-3–24) | 4 | 8, 12, 16, 20 | Several full-service cars with distinct motion and handling parameters |
| `highrise_zoned` | 43 (-4–38) | 5 | 10, 14, 16, 18, 22 | Lower and upper zones plus a sparse express car |
| `split_level_sparse` | 9, nonconsecutive (-6 to 31) | 3 | 5, 9, 10 | Sparse floor numbering, overlapping zones, weight-limited third car |

Effective capacity is the smaller of maximum persons and
`max(1, floor(max_weight_kg / 75))` under the nominal passenger-weight model.
For example, the last car in the split-level building permits 12 people
by count but has a 750 kg weight limit, so it carries at most 10 simulated
passengers. All elevator parameters are specified in the JSON files under
`research/buildings/`.

## Comparison protocol

Compare the six algorithms used in the earlier experiments:

- `alg_look`
- `alg_hybrid_insertion`
- `alg_hybrid_look`
- `alg_adaptive`
- `alg_nn_adaptive`
- `alg_nn_traffic`

The default experiment grid uses the six buildings, rates of 0.08 and 0.18
requests per simulated second, and three fresh seeds (55, 56 and 57), for
36 paired comparisons (216 individual simulation runs). For each comparison
generate requests for 1,800 simulated seconds, then drain the system before
recording the final results.

The generation rate is held constant across buildings, not adjusted for
building size or carrying capacity. Thus the same absolute rate represents
different service loads in different buildings. Heavy demand in a small
building may produce long queues and a long drain period; this is an
intentional stress case, not a reason to discard the result.

The request generator only generates trips that at least one elevator
can serve directly, including in the zoned buildings; it does not model
passengers transferring between elevators. The standard traffic-pattern
generator is unchanged. Although the configurations are named after building
types, they are not calibrated traffic models for real hotels or hospitals.
The comparison tests generalization to physical configurations rather than
measured demand specific to each building type.

The neural networks, classical algorithms, simulator, training data and
default parallel limit are not changed for this experiment. Do not retrain
on these evaluation seeds if comparing the original models.

## Running the experiments

Run the commands from the project root, after building the native
allocator as described in the README. In Windows CMD:

```cmd
research\run_building_experiments.bat
```

The batch file runs the full experiment grid sequentially, with six local
algorithms sharing the same generated requests in each comparison. Every
comparison creates a new `sessions/session_x` directory. The session
metadata identifies its configuration, rate and seed. The script prints
the selected building, rate and seed before each comparison, and stops
on a reported error without deleting earlier sessions.

For a shorter first batch of one seed and both rates across all six buildings:

```cmd
research\run_building_experiments.bat "residential_single hotel_twin hospital_three office_four highrise_zoned split_level_sparse" "55" "0.08 0.18"
```

To run just one configuration and one rate:

```cmd
research\run_building_experiments.bat highrise_zoned 55 0.18
```

The optional arguments are space-separated building filenames without
the .json suffix, space-separated seeds, and space-separated rates, in
that order. Quote arguments that contain spaces. The default 30-minute
generation duration is set at the top of the batch file.

A normal command can also specify any building:

```cmd
py main.py alg_look alg_hybrid_insertion alg_hybrid_look alg_adaptive alg_nn_adaptive alg_nn_traffic --config research/buildings/hotel_twin.json --headless 1800 --rate 0.18 --seed 55
```

Remove the headless option to observe a graphical simulation. For the
research comparison, keep headless mode so generation duration is
consistent.

## Result checks

Before comparing waiting and journey times, check each session for a
completed benchmark, an identical request CSV for every algorithm, matching
passenger counts, and pickups and dropoffs at compatible floors without
exceeding each car's effective capacity. Record failed or incomplete runs
separately rather than treating them as completed measurements. Compare
mean and tail waiting time, average journey time, ride time, and drain
duration within each building and rate. Report the seed-level variation
rather than claiming a winner from one simulation.

This document records the original experiment protocol. All 36 comparisons
were subsequently completed; see [Building Generalization Results](Building_Generalization_Results.md).
