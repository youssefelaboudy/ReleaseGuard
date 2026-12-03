# Verification

Run `python -m pytest -q`, `ruff check .`, `mypy --check-untyped-defs releaseguard` and `node --check site/app.js`. The suite covers invalid configuration types and ranges, profile compatibility, rollout bounds, deterministic fleets, successful promotion, broad and silent faults, conflicts across real SQLite connections, replayed submissions, interruption before event commit, recovery mismatch and API contracts. Restart tests reopen the database between ticks.

For browser verification install Playwright with `pip install playwright`, run `python -m playwright install chromium`, then `python -m experiments.browser_check`. To use installed Edge, set RG_BROWSER_CHANNEL to msedge. This test starts an ephemeral server, initializes a fleet through the console, deploys a failing canary and waits for a verified recovery. The public replay uses the same renderer and a checked-in data export.

Run `python -m experiments.benchmark` for the 10,000-endpoint scale test. Raw CSV rows retain timings and final outcomes for each seed. Load testing here measures synthetic fleet processing. Multi-client HTTP saturation, disk-full recovery and multi-host failover remain open.

