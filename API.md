# Operator API

Launch the service and visit /docs for generated OpenAPI, including request models. Download /openapi.json for tooling.

| Route | Behavior |
|---|---|
| POST /v1/fleets | Supply size 1–10,000 and a nonnegative 31-bit seed. Returns 201 and an ID. |
| GET /v1/fleets and /v1/fleets/{id} | Fleet list and grouped profile/revision counts. |
| POST /v1/validations | Supply fleet ID and a JSON/YAML source string. Returns validation errors or normalized data and a diff against the initialization baseline. |
| POST /v1/deployments | Supply fleet, config, strategy, fault and optional stages. Send Idempotency-Key. Returns 202 with ID. Admission revalidates configuration. |
| GET /v1/deployments and /v1/deployments/{id} | History and atomic detail snapshot, including revision differences against actual captured baselines. |
| POST /v1/deployments/{id}/rollback | Pauses a running release. Repeated recovery requests are idempotent. Completed healthy releases require a new deployment. |
| GET /v1/deployments/{id}/events | SSE. Last-Event-ID resumes strictly after the supplied sequence number. |
| GET /v1/deployments/{id}/incident | Incident history, configuration changes, failed checks, affected IDs per window, actions and recovery time. |
| GET /metrics | Prometheus text exposition, run counts by state. |

Example deployment body (supply an existing fleet ID):

```json
{"fleet":1,"strategy":"canary","fault":"broad","config":{"schema":1,"name":"candidate","cache_mb":64,"min_agent":2}}
```

Custom stages are cumulative and finish at 100 percent. Each contains percent, windows, max_error, min_coverage and max_latency in milliseconds. Invalid requests return 422, missing resources 404 and conflicting operations 409.

