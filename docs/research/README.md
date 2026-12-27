# Allocation algorithm research

The executable experiment definitions, building fixtures and reproduction
instructions live in [research/](../../research/README.md). The reports here
retain the findings from each comparison, including approaches that did not
improve results.

| Topic | Method / protocol | Results |
| --- | --- | --- |
| Classical and standby controllers | [Preliminary experiments](Preliminary_Experiments.md) | Recorded in the same report |
| Adaptive and learned policy selection | [Learning experiments](Learning_Experiments.md) | [Adaptive results](Adaptive_Benchmark_Results.md) |
| Traffic-aware learning | [Traffic-aware learning](Traffic_Aware_Learning.md) | [Follow-up benchmark](Traffic_Aware_Followup_Benchmark.md) |
| Building generalization | [Building generalization](Building_Generalization.md) | [Results](Building_Generalization_Results.md) |
| Hard age priority | [Method](../algorithms/age_sensitive.md) | [Results](Age_Sensitive_Benchmark_Results.md) |
| Soft age priority | [Method](../algorithms/soft_age.md) | [Results](Soft_Age_Benchmark_Results.md) |
| Final PC benchmark | [Protocol](Final_Benchmark.md) | [Final results](Final_Benchmark_Results.md) |
| Physical ESP32 performance | [Protocol](ESP32_Performance.md) | [Results](ESP32_Benchmark_Results.md) |
| Selected controller on ESP32 | [Testing strategy](../Testing_Strategy.md) | [Validation](Soft_Age_ESP32_Validation.md) |

The final PC report identifies Soft Age Adaptive as the selected controller.
Earlier physical ESP32 measurements tested six controllers. A subsequent
four-workload validation tested Soft Age Adaptive; all 367 requests per
platform completed successfully. The report records the three exact matches,
the tower discrepancy and five matching soft-age direction switches in the
targeted down-peak run.

See also the common [benchmarking methodology](../Benchmarking_Methodology.md).
