"""Reconstruct the first 40 rollout ranks using the same fleet and observer."""
import json
from pathlib import Path

from releaseguard.model import fleet, observe


def export_traces(runs):
    traces = {}
    for run in runs:
        rows = fleet(run["size"], run["seed"])
        for event in run["events"]:
            detail = event["detail"]
            if "coverage" not in detail:
                continue
            fault = "none" if event["kind"] == "recovered" else run["fault"]
            sample = rows[:min(40, detail["endpoints"])]
            key = f"{run['seed']}/{fault}/{event['seq']}/{len(sample)}"
            if key in traces:
                continue
            observations = []
            for endpoint in sample:
                pair = []
                for scenario in ("none", fault):
                    result = observe([endpoint], scenario, event["seq"], run["seed"])
                    pair.append([result["latency_p95"], result["cpu_pct"]])
                observations.append(pair)
            traces[key] = observations
    Path("site/traces.json").write_text(json.dumps(traces,separators=(",",":")))


if __name__ == "__main__":
    export_traces(json.loads(Path("site/replay.json").read_text())["runs"])
