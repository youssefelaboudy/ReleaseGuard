# Design decisions

| Choice | Reason | Cost and revisit condition |
|---|---|---|
| SQLite WAL with BEGIN IMMEDIATE | Admission, assignment updates, events and state share a transaction. One file makes the experiment portable. | Writers serialize across fleets. Measure multi-fleet lock wait before migrating to PostgreSQL with per-run claims. |
| Worker in the API lifespan, durable cursor in SQL | The worker resumes after application restart. A separate broker would add a second durable write. | One slow fleet can delay another. Use one API process for the supported timing model. |
| Seeded fleet order and deterministic endpoint jitter | A paired experiment sees the same profile placement under each policy. | Logical time and correlated synthetic signals simplify real-world behavior. |
| Restore each captured revision | A heterogeneous baseline can be recovered without assuming a fleet-wide prior version. | Snapshot storage scales linearly with fleet size. |
| Immediate pause on missing telemetry | Missing or empty windows provide insufficient promotion evidence. | Transient data loss can cause a false rollback. A bounded hold policy is a future comparison. |
| SSE and native browser modules | Server-to-client event updates and ten small views need little client state. No frontend build or Node service is needed. | Larger editing workflows may justify React, TypeScript and component tests. |
| Prometheus exposition with bounded state labels | Counts can be scraped without a metrics database dependency. | Grafana provisioning and time-series retention are future integrations. |
| Public recorded replay and private live console | Reviewers can inspect real measured evidence immediately. Running the simulator locally preserves isolation. | Pages cannot execute Python or persist SQL changes. |

