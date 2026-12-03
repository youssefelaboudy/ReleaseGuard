# Engineering milestones

| Milestone | Code to study or implement manually | Acceptance evidence |
|---|---|---|
| Validate revisions | model.validate and API document parsing | Predict each invalid fixture and explain compatibility against an actual profile set. |
| Simulate staged releases | model.fleet, observe and Store.step | Reproduce seed 42 and explain why one rare subgroup passes the gate. |
| Recover transactionally | Store.launch, rollback and schema.sql | Race admissions and interrupt a tick. Inspect rollback and persisted sequence numbers. |
| Operate and measure | site/app.js, experiments/ and the publish workflow | Trace a live browser command through SSE and compare with the CSV. |
| Next: stratified policy | Implement per-profile sample floors and insufficient-evidence handling | Compare paired outcomes for at least 20 seeds, including false pauses. |
| Next: recovery independence | Inject sustained post-restore health faults and stale telemetry | Verify recovery cannot pass on stale evidence. |
| Next: distributed workers | Benchmark concurrent fleet workloads and prototype PostgreSQL claims | Publish lock wait, throughput and failover results before adopting a broker. |

Blue-green needs an explicit second environment and traffic switch. This version models in-place endpoint assignments, so immediate, canary and progressive are the supported strategies.

