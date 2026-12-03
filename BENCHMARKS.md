# Measured benchmarks

108 paired-policy runs across 3 fleet sizes, 3 seeds and 4 scenarios. Each uses a fresh SQLite database on local storage. Measurements include admission and all worker ticks. Fleet creation, report rendering, HTTP, artificial worker dwell and browser costs are excluded.

Host: Windows-11-10.0.26300-SP0 · Intel64 Family 6 Model 189 Stepping 1, GenuineIntel · Python 3.12.14

Broad failure, 10,000 endpoints, median across three seeds.

| Strategy | Affected | Detection tick | Verified recovery ticks | Wall ms | CPU ms | Recovery ms |
|---|---:|---:|---:|---:|---:|---:|
| immediate | 10000 | 1 | 2 | 125.9 | 109.4 | 68.7 |
| canary | 100 | 1 | 2 | 78.5 | 62.5 | 27.1 |
| progressive | 100 | 1 | 2 | 83.9 | 62.5 | 33.8 |

See [all observations](experiments/results.csv), including rare-profile misses and missing telemetry. CPU is process time. Database bytes measure disk storage. Timing varies with hardware and caching. A restored synthetic endpoint costs one database update. These times cannot predict physical fleet recovery.

Repeat with `python -m experiments.benchmark` from the repository root.
