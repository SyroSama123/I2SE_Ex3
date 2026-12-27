# Project documentation

This index is a starting point for reviewing the software engineering
assignment, the allocation methods, and the experimental evidence.
For practical installation and simulation commands, start with the
[project README](../README.md).

## Software engineering design

| Document | Description |
| --- | --- |
| [Problem definition](Problem_Definition.md) | Online optimization objective, modeled system, metrics and constraints. |
| [High-level design](High_Level_Design.md) | Main system components, deployment on PC/ESP32 and data flow. |
| [Low-level design](Low_Level_Design.md) | Component abstractions, classes, methods and their relationships. |
| [Contract](CONTRACT.md) | Configuration, requests, allocation responses and event format. |
| [Configuration reference](../config/README.md) and [JSON schema](../shared/elevator-contract.schema.json) | Building and elevator parameters, validation and an example. |
| [Testing strategy](Testing_Strategy.md) | Functional, regression, integration and hardware validation. |

## Allocation method

**[Soft Age Adaptive — final allocation algorithm](algorithms/soft_age.md)**

This is the chosen controller. The document explains the actual implemented
algorithm, including request assignment, motion estimates, the adaptive
insertion/LOOK policy, the soft age rule, boarding, computational cost, a
worked example and the basis for selecting it.

For earlier methods and their names, see the
[algorithm catalog](algorithms/README.md).

## Research and evaluation

| Document | Description |
| --- | --- |
| [Benchmarking methodology](Benchmarking_Methodology.md) | Shared traffic, reproducible sessions, metrics and comparisons. |
| [Research index](research/README.md) | Experimental approaches, protocols and results from the entire investigation. |
| [Research reproduction instructions](../research/README.md) | Executable experiments, training and parameter grids. |
| [Final PC benchmark](research/Final_Benchmark_Results.md) | Comparison across buildings and workloads with the selected controller. |
| [Selected controller on ESP32](research/Soft_Age_ESP32_Validation.md) | Physical-board validation, timings and platform agreement. |
| [Conclusion](Conclusion.md) | Main findings, chosen policy and scope limitations. |

## Running the system

- [Installation and terminal usage](../README.md#installation)
- [Simulator controls and comparison mode](../README.md#running-the-simulator)
- [Programming and connecting the ESP32](../esp32/README.md)
- [Session output and benchmarking files](../README.md#simulation-results)
