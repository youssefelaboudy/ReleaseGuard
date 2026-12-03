# Architecture

```mermaid
flowchart LR
 Browser -->|JSON commands| API[FastAPI]
 API -->|transactions| DB[(SQLite WAL)]
 Worker[Background worker] -->|one atomic tick| DB
 Worker --> Model[Endpoint and policy functions]
 DB -->|ordered events| API
 API -->|SSE| Browser
 API -->|metrics| Scraper[Prometheus-compatible scraper]
 Runner[Benchmark CLI] --> WorkerCore[Same Store.step transaction]
 WorkerCore --> DB
 Runner --> Artifact[CSV and public replay JSON]
```

A fleet is a reproducible ordering of profiles. Admission validates the frozen fleet, captures each endpoint's previous revision and inserts the run in one write transaction. A partial unique index permits only one active release per fleet. Client retry keys identify the full canonical manifest. An identical retry returns the original run. A changed request with the same key returns a conflict.

Each tick starts a write transaction, reads the persisted state, applies the exposure change, records the window and advances the cursor. SQLITE serializes writers. Killing the process before commit discards the entire tick; restarting the worker queries unfinished runs. The API streams committed sequence numbers and supports Last-Event-ID. SQLite's read snapshot keeps reports internally consistent.

```mermaid
erDiagram
 FLEETS ||--o{ ENDPOINTS : contains
 FLEETS ||--o{ RUNS : owns
 REVISIONS ||--o{ ENDPOINTS : installed
 REVISIONS ||--o{ RUNS : target
 RUNS ||--o{ ASSIGNMENTS : snapshots
 REVISIONS ||--o{ ASSIGNMENTS : prior
 RUNS ||--o{ EVENTS : records
```

```mermaid
sequenceDiagram
 participant C as Client
 participant A as API
 participant W as Worker
 participant D as SQLite
 C->>A: Submit candidate and retry key
 A->>D: Validate and capture prior revisions
 A-->>C: 202 with run ID
 W->>D: Apply first cohort and record failed window
 W->>D: Restore touched ranks to individual prior revisions
 W->>D: Compare revisions and sample fresh synthetic health
 C->>A: Subscribe from last committed sequence
 A-->>C: Timeline and verification result
```

The initial schema is in `releaseguard/schema.sql` and sets database user_version 1. Future schema changes require ordered migrations. Monotonic clocks measure benchmark duration. Stored wall timestamps support audit and approximate elapsed recovery across restarts.

