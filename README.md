# ReleaseGuard

[Run a new rollout in your browser](https://youssefelaboudy.github.io/ReleaseGuard/#demo) · Choose a fleet size, seed, compatibility requirement, policy and fault. The browser uses a separate seeded JavaScript model with two agent profiles and in-memory state. Reloading clears the run. Recorded benchmarks use the Python engine and its own fleet generator.

**Validate before deployment. Detect failures early. Recover automatically.**

A deployment reliability lab for synthetic endpoint fleets. Submit a revision, watch the worker promote or pause it, and inspect the evidence it used to verify recovery.

[Open the experiment replay](https://youssefelaboudy.github.io/ReleaseGuard/) · [Measured benchmarks](BENCHMARKS.md) · [Architecture](ARCHITECTURE.md) · [Technical case study](CASE_STUDY.md)

## What happened in the lab?

| Experiment, 10,000 endpoints | Immediate | 1% canary |
|---|---:|---:|
| Endpoints affected by a widespread application fault, seed 42 | 10,000 | 100 |
| Endpoints affected by a legacy-profile fault, seed 42 | 107 | 107 |

Both policies promoted the second release. Only about 1% of the fleet ran the affected profile, so failures stayed below the aggregate error and p95 latency thresholds. A green release decision can coexist with real harm inside the model. The [raw observations](experiments/results.csv) include healthy, missed, detected and silent releases.

## Run the operator console

Use Python 3.12 from the repository root in a virtual environment.

```sh
python -m pip install -r requirements.txt
python -m uvicorn releaseguard.api:app --port 8000
```

Open [the console](http://127.0.0.1:8000) or [interactive OpenAPI](http://127.0.0.1:8000/docs). Docker users can run `docker compose up --build`. The database persists between launches. GitHub Codespaces users can open this repository in a codespace and start the same server with `--host 0.0.0.0`. Keep the forwarded port private.

## Two-minute walkthrough

1. Open **Create deployment**, initialize the default 10,000-endpoint fleet and start a healthy release. Watch its windows promote the candidate.
2. In **Validator**, change `min_agent` to 3. The fleet contains Windows v2 endpoints. Inspect the compatibility error before any assignment changes.
3. Return to **Create deployment**, change the name to `candidate-2`, select canary and widespread errors, and start the rollout. The runtime fault is a separate experiment input.
4. In **Live health**, follow the failed error and latency checks, restoration and fresh verification window. Inspect the changed fields in the incident.
5. Open **Benchmarks** and compare the recorded immediate and canary runs on the paired fleet. Switch to the legacy fault to see the limitation of a fleet-wide gate.

The public GitHub Pages site serves measured replay data. The local console runs new experiments and streams committed decisions. All endpoint observations are synthetic. This independent project uses public incident reporting as historical context. [Research notes](RESEARCH.md)

## Reproduce the evidence

```sh
python -m pytest -q
python -m experiments.benchmark
```

[Testing](TESTING.md) · [Design decisions](DESIGN_DECISIONS.md) · [API](API.md) · [Roadmap](ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)
