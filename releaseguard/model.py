"""Release rules shared by the worker, experiment runner and HTTP API."""

import hashlib
import json
import math
import random

PROFILES = ("Linux / v3", "Windows / v3", "macOS / v3", "Windows / v2")
STAGES = {"immediate": [100], "canary": [1, 100], "progressive": [1, 5, 25, 50, 100]}
BASE = {"schema": 1, "name": "baseline", "cache_mb": 32, "min_agent": 2}


def validate(config, profiles):
    if not isinstance(config, dict):
        return ["Expected a configuration object"]
    errors = []
    for key, example in BASE.items():
        if type(config.get(key)) is not type(example):
            errors.append(f"{key}: expected {type(example).__name__}")
    errors.extend(
        f"{key}: unknown field" for key in sorted(config.keys() - BASE.keys(), key=str)
    )
    if errors:
        return errors
    if config["schema"] != 1:
        errors.append("schema: supported version is 1")
    if not 1 <= len(config["name"].strip()) <= 80:
        errors.append("name: expected 1–80 characters")
    if not 1 <= config["cache_mb"] <= 512:
        errors.append("cache_mb: expected 1–512")
    if config["min_agent"] not in (2, 3):
        errors.append("min_agent: expected 2 or 3")
    elif config["min_agent"] == 3 and PROFILES[3] in profiles:
        errors.append("min_agent: Windows / v2 cannot apply this revision")
    return errors


def revision(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:16]


def fleet(size, seed):
    if type(size) is not int or not 1 <= size <= 10000:
        raise ValueError("size must be 1–10000")
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("seed must be a nonnegative 31-bit integer")
    rng = random.Random(seed)
    rows = [(i, rng.choices(PROFILES, weights=(45, 40, 14, 1))[0]) for i in range(size)]
    rng.shuffle(rows)
    return rows


def policy(strategy, stages=None):
    if strategy not in STAGES:
        raise ValueError("unknown deployment strategy")
    if stages is None:
        stages = [
            dict(
                percent=p, max_error=0.02, min_coverage=0.95, max_latency=200, windows=2
            )
            for p in STAGES[strategy]
        ]
    if not isinstance(stages, list) or not 1 <= len(stages) <= 20:
        raise ValueError("expected 1–20 stages")
    previous = 0
    for stage in stages:
        if not isinstance(stage, dict) or set(stage) != {
            "percent",
            "max_error",
            "min_coverage",
            "max_latency",
            "windows",
        }:
            raise ValueError("invalid stage fields")
        for key, low, high in (
            ("percent", previous + 1, 100),
            ("windows", 1, 20),
            ("max_latency", 1, 10000),
        ):
            if type(stage[key]) is not int or not low <= stage[key] <= high:
                raise ValueError(f"invalid {key}")
        for key in ("max_error", "min_coverage"):
            if type(stage[key]) not in (int, float) or not 0 <= stage[key] <= 1:
                raise ValueError(f"invalid {key}")
        previous = stage["percent"]
    if previous != 100:
        raise ValueError("final stage must cover 100%")
    return stages


def observe(rows, fault, tick, seed):
    """Each endpoint offers 100 requests per logical window."""
    affected = []
    latency = []
    errors = cpu = missing = 0
    for ident, profile in rows:
        jitter = ((ident * 2654435761 + seed + tick * 97) % 997) % 17
        if fault == "silent":
            missing += 1
            continue
        failed = fault == "broad" or (fault == "rare" and profile == PROFILES[3])
        if failed:
            affected.append(ident)
            errors += 30
        latency.append((330 if failed else 45) + jitter)
        cpu += (75 if failed else 20) + jitter
    latency.sort()
    reporting = len(latency)
    return dict(
        endpoints=len(rows),
        reporting=reporting,
        errors=errors,
        requests=100 * reporting,
        coverage=reporting / len(rows),
        error_rate=errors / (100 * reporting) if reporting else None,
        availability=1 - errors / (100 * reporting) if reporting else None,
        latency_p95=latency[math.ceil(0.95 * reporting) - 1] if reporting else None,
        cpu_pct=round(cpu / reporting, 2) if reporting else None,
        affected=affected,
    )
