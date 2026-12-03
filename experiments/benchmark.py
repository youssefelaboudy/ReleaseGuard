"""Paired policy runs with real database writes. Emit a compact public replay."""

import csv
import json
import platform
import statistics
import tempfile
import time
from pathlib import Path

from experiments.traces import export_traces
from releaseguard.model import BASE, STAGES
from releaseguard.store import Store, TERMINAL


def benchmark():
    results, examples = [], []
    for size in (100, 1000, 10000):
        for seed in (17, 42, 91):
            for fault in ("none", "broad", "rare", "silent"):
                strategies = list(STAGES)
                for strategy in strategies[seed % 3 :] + strategies[: seed % 3]:
                    with tempfile.TemporaryDirectory() as tmp:
                        db = Store(Path(tmp) / "lab.db")
                        fid = db.new_fleet(size, seed)
                        start = time.perf_counter()
                        cpu = time.process_time()
                        rid = db.launch(
                            fid,
                            dict(BASE, name="candidate", cache_mb=64),
                            strategy,
                            fault,
                            "bench",
                        )
                        while db.step(rid) not in TERMINAL:
                            pass
                        elapsed = time.perf_counter() - start
                        cpu_time = time.process_time() - cpu
                        run = db.report(rid)
                        detection = next(
                            (e["seq"] for e in run["events"] if e["kind"] == "paused"),
                            None,
                        )
                        row = dict(
                            size=size,
                            seed=seed,
                            strategy=strategy,
                            fault=fault,
                            state=run["state"],
                            exposed=run["exposed"],
                            affected=run["affected"],
                            detect_tick=detection,
                            recovery_ticks=run["tick"] - detection
                            if detection
                            else None,
                            seconds=round(elapsed, 6),
                            cpu_seconds=round(cpu_time, 6),
                            recovery_seconds=run["recovery_seconds"],
                            database_bytes=(Path(tmp) / "lab.db").stat().st_size,
                        )
                        results.append(row)
                        if seed == 42 and size == 10000:
                            for event in run["events"]:
                                ids = event["detail"].pop("affected", [])
                                event["detail"]["affected_count"] = len(ids)
                            examples.append(
                                dict(
                                    **row, events=run["events"], changes=run["changes"]
                                )
                            )
    with open("experiments/results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)
    export_traces(examples)
    Path("site/replay.json").write_text(json.dumps(dict(runs=examples), indent=2))
    lines = [
        "# Measured benchmarks",
        "",
        "108 paired-policy runs across 3 fleet sizes, 3 seeds and 4 scenarios. "
        "Each uses a fresh SQLite database on local storage. Measurements include admission and all worker ticks. "
        "Fleet creation, report rendering, HTTP, artificial worker dwell and browser costs are excluded.",
        "",
        "Host: "
        + platform.platform()
        + " · "
        + platform.processor()
        + " · Python "
        + platform.python_version(),
        "",
        "Broad failure, 10,000 endpoints, median across three seeds.",
        "",
        "| Strategy | Affected | Detection tick | Verified recovery ticks | Wall ms | CPU ms | Recovery ms |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for strategy in STAGES:
        rows = [
            r
            for r in results
            if r["size"] == 10000
            and r["fault"] == "broad"
            and r["strategy"] == strategy
        ]

        def med(k):
            return statistics.median(r[k] for r in rows)

        lines.append(
            f"| {strategy} | {med('affected')} | {med('detect_tick')} | {med('recovery_ticks')} | "
            f"{1000 * med('seconds'):.1f} | {1000 * med('cpu_seconds'):.1f} | {1000 * med('recovery_seconds'):.1f} |"
        )
    lines.extend(
        [
            "",
            "See [all observations](experiments/results.csv), including rare-profile misses and missing telemetry. "
            "CPU is process time. Database bytes measure disk storage. Timing varies with hardware and caching. "
            "A restored synthetic endpoint costs one database update. These times cannot predict physical fleet recovery.",
            "",
            "Repeat with `python -m experiments.benchmark` from the repository root.",
        ]
    )
    Path("BENCHMARKS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    benchmark()
