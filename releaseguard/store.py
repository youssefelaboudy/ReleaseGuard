"""A committed simulation tick is the unit of crash recovery."""

import json
import math
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from .model import BASE, fleet, observe, policy, revision, validate

TERMINAL = {"healthy", "recovered", "recovery_failed"}


class Conflict(ValueError):
    pass


class Store:
    def __init__(self, path):
        self.path = path
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(Path(__file__).with_name("schema.sql").read_text())

    @contextmanager
    def connection(self, write=False):
        db = sqlite3.connect(self.path, timeout=20)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def new_fleet(self, size, seed):
        rows = fleet(size, seed)
        with self.connection(True) as db:
            base = revision(BASE)
            db.execute(
                "INSERT OR IGNORE INTO revisions VALUES (?,?)", (base, json.dumps(BASE))
            )
            fid = db.execute(
                "INSERT INTO fleets(seed,size) VALUES (?,?)", (seed, size)
            ).lastrowid
            db.executemany(
                "INSERT INTO endpoints VALUES (?,?,?,?,?)",
                (
                    (fid, rank, ident, profile, base)
                    for rank, (ident, profile) in enumerate(rows)
                ),
            )
            return fid

    def launch(self, fid, config, strategy, fault, token, stages=None):
        stages = policy(strategy, stages)
        if fault not in ("none", "broad", "rare", "silent"):
            raise ValueError("unknown synthetic fault")
        if not isinstance(token, str) or not 1 <= len(token) <= 128:
            raise ValueError("an idempotency key of 1–128 characters is required")
        manifest = json.dumps(
            dict(
                fleet=fid,
                config=config,
                strategy=strategy,
                fault=fault,
                stages=stages,
                model=1,
            ),
            sort_keys=True,
        )
        with self.connection(True) as db:
            old = db.execute(
                "SELECT id,manifest FROM runs WHERE token=?", (token,)
            ).fetchone()
            if old:
                if old["manifest"] != manifest:
                    raise Conflict("retry key already belongs to a different manifest")
                return old["id"]
            profiles = {
                r[0]
                for r in db.execute(
                    "SELECT DISTINCT profile FROM endpoints WHERE fleet=?", (fid,)
                )
            }
            if not profiles:
                raise ValueError("unknown fleet")
            errors = validate(config, profiles)
            if errors:
                raise ValueError(" / ".join(errors))
            target = revision(config)
            db.execute(
                "INSERT OR IGNORE INTO revisions VALUES (?,?)",
                (target, json.dumps(config)),
            )
            try:
                rid = db.execute(
                    "INSERT INTO runs(fleet,token,manifest,target,state,started) VALUES (?,?,?,?,'running',?)",
                    (fid, token, manifest, target, time.time()),
                ).lastrowid
            except sqlite3.IntegrityError as exc:
                raise Conflict("fleet already has an active deployment") from exc
            db.execute(
                "INSERT INTO assignments SELECT ?,rank,revision FROM endpoints WHERE fleet=?",
                (rid, fid),
            )
            self.event(db, rid, 0, "accepted", dict(revision=target))
            return rid

    @staticmethod
    def event(db, rid, seq, kind, detail):
        db.execute(
            "INSERT INTO events VALUES (?,?,?,?)", (rid, seq, kind, json.dumps(detail))
        )

    def rollback(self, rid):
        with self.connection(True) as db:
            row = db.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            if not row:
                raise KeyError(rid)
            if row["state"] == "healthy":
                raise Conflict("release has already completed")
            if row["state"] == "running":
                seq = row["tick"] + 1
                self.event(
                    db, rid, seq, "paused", dict(reason="operator requested rollback")
                )
                db.execute(
                    "UPDATE runs SET state='paused',tick=?,rollback_started=? WHERE id=?",
                    (seq, time.time(), rid),
                )

    def step(self, rid):
        with self.connection(True) as db:
            run = db.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            if not run:
                raise KeyError(rid)
            state = run["state"]
            if state in TERMINAL:
                return state
            fid, tick = run["fleet"], run["tick"] + 1
            info = db.execute(
                "SELECT size,seed FROM fleets WHERE id=?", (fid,)
            ).fetchone()
            manifest = json.loads(run["manifest"])
            plan = manifest["stages"]
            index, windows, count = run["stage"], run["windows"], run["exposed"]
            detail = {}
            if state == "running":
                gate = plan[index]
                count = math.ceil(info["size"] * gate["percent"] / 100)
                db.execute(
                    "UPDATE endpoints SET revision=? WHERE fleet=? AND rank>=? AND rank<?",
                    (run["target"], fid, run["exposed"], count),
                )
                rows = db.execute(
                    "SELECT id,profile FROM endpoints WHERE fleet=? AND rank<? ORDER BY rank",
                    (fid, count),
                )
                detail = observe(rows.fetchall(), manifest["fault"], tick, info["seed"])
                checks = []
                if detail["coverage"] < gate["min_coverage"] or not detail["requests"]:
                    checks.append("telemetry coverage")
                if detail["requests"] and detail["error_rate"] > gate["max_error"]:
                    checks.append("error rate")
                if detail["requests"] and detail["latency_p95"] > gate["max_latency"]:
                    checks.append("p95 latency")
                detail.update(stage_pct=gate["percent"], failed_checks=checks)
                kind = "window"
                if checks:
                    state = kind = "paused"
                    db.execute(
                        "UPDATE runs SET rollback_started=? WHERE id=?",
                        (time.time(), rid),
                    )
                elif windows + 1 >= gate["windows"]:
                    windows = 0
                    if index + 1 == len(plan):
                        state = kind = "healthy"
                    else:
                        index += 1
                        kind = "promoted"
                else:
                    windows += 1
            elif state == "paused":
                db.execute(
                    """UPDATE endpoints SET revision=(SELECT prior FROM assignments
                           WHERE run=? AND assignments.rank=endpoints.rank) WHERE fleet=? AND rank<?""",
                    (rid, fid, count),
                )
                state = "verifying"
                kind = "restored"
                detail = dict(restored=count)
            else:
                mismatch = db.execute(
                    """SELECT count(*) FROM endpoints e JOIN assignments a ON e.rank=a.rank
                                      WHERE a.run=? AND e.fleet=? AND e.revision!=a.prior""",
                    (rid, fid),
                ).fetchone()[0]
                rows = db.execute(
                    "SELECT id,profile FROM endpoints WHERE fleet=? AND rank<? ORDER BY rank",
                    (fid, count),
                ).fetchall()
                detail = observe(rows, "none", tick, info["seed"]) if rows else {}
                detail["revision_mismatches"] = mismatch
                state = kind = (
                    "recovery_failed"
                    if mismatch or detail.get("errors", 0)
                    else "recovered"
                )
            self.event(db, rid, tick, kind, detail)
            db.execute(
                "UPDATE runs SET state=?,stage=?,windows=?,tick=?,exposed=?,finished=? WHERE id=?",
                (
                    state,
                    index,
                    windows,
                    tick,
                    count,
                    time.time() if state in TERMINAL else None,
                    rid,
                ),
            )
            return state

    def report(self, rid):
        with self.connection() as db:
            db.execute("BEGIN")
            row = db.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            if not row:
                raise KeyError(rid)
            run = dict(row)
            run.pop("token")
            run["manifest"] = json.loads(run["manifest"])
            run["events"] = [
                dict(seq=r[0], kind=r[1], detail=json.loads(r[2]))
                for r in db.execute(
                    "SELECT seq,kind,detail FROM events WHERE run=? ORDER BY seq",
                    (rid,),
                )
            ]
            run["affected"] = len(
                {i for e in run["events"] for i in e["detail"].get("affected", [])}
            )
            run["recovery_seconds"] = (
                run["finished"] - run["rollback_started"]
                if run["finished"] and run["rollback_started"]
                else None
            )
            prior = db.execute(
                """SELECT DISTINCT config FROM revisions JOIN assignments ON prior=revisions.id
                               WHERE run=?""",
                (rid,),
            )
            target = run["manifest"]["config"]
            run["changes"] = [
                {k: [old[k], v] for k, v in target.items() if old[k] != v}
                for old in (json.loads(r[0]) for r in prior)
            ]
            run["follow_up"] = (
                "Inspect failed windows and replay with the same fleet seed before promotion."
                if run["rollback_started"]
                else None
            )
            return run
