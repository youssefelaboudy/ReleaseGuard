# When a green rollout hides 107 failing endpoints

A staged release limits initial exposure. Its value depends on which endpoints enter the first stage and which observations can stop promotion. ReleaseGuard tests both conditions with controlled application failures. The [research](RESEARCH.md) compares Argo Rollouts and Flagger and traces the project's inspiration to the July 2024 incident.

## Experiment

Use one ordered synthetic fleet per seed. Change only the policy. A reporting endpoint offers 100 requests per observation window. The broad fault fails 30 requests at every exposed endpoint. The rare fault has the same effect only on legacy Windows endpoints. The silent fault removes telemetry. The default gate permits a 2% aggregate error rate, requires 95% coverage, and checks p95 latency against 200 ms. Two passing windows complete a stage.

At seed 42 with 10,000 endpoints, immediate deployment exposed the full fleet to the broad fault before the first decision. Canary and progressive policies each stopped at 100. Recovery took two additional logical ticks: restore, then verify. With the rare fault, all three policies reached the end with 107 affected endpoints. At full exposure those endpoints generate 3,210 failures in 1,000,000 offered requests, or 0.321%. The p95 statistic likewise hides a subgroup this small. A representative sample alone cannot fix the gate's aggregation rule. [Measurements](BENCHMARKS.md)

## Engineering challenges

A retry after a lost response can duplicate a deployment. ReleaseGuard binds its retry key to a canonical manifest and enforces fleet exclusivity in SQL. A crash between assignment and event persistence could leave the operator looking at an impossible timeline. Both changes commit in one transaction. Recovery reads the actual per-endpoint baseline, then checks current revisions and a fresh synthetic window. A mismatch leaves the fleet blocked for inspection.

## Interview discussion

**Why can deterministic replay matter more than faster rollback?** It lets a reviewer reproduce why a policy approved the release, change one threshold and examine the decision again.

**Which metric would you add next?** Per-profile error rates with explicit minimum sample sizes and a policy for insufficient evidence. Compare missed failures and false pauses across paired seeds.

**What can the numbers support?** Comparisons inside this model on the measured host. Physical device availability, real deployment throughput and cross-region recovery require different experiments. The simulator clears the injected release fault on restoration. Persistent environmental faults require an independent recovery-fault model.

