from concurrent.futures import ThreadPoolExecutor

import pytest

from releaseguard.model import BASE, STAGES, revision
from releaseguard.store import Conflict, Store, TERMINAL


@pytest.mark.parametrize("size", [1, 101, 1000])
@pytest.mark.parametrize("strategy", list(STAGES))
@pytest.mark.parametrize(
    "fault,state",
    [("none", "healthy"), ("broad", "recovered"), ("silent", "recovered")],
)
def test_run_matrix(tmp_path, size, strategy, fault, state):
    path = tmp_path / "test.db"
    store = Store(path)
    fid = store.new_fleet(size, 42)
    cfg = dict(BASE, name="new")
    run = store.launch(fid, cfg, strategy, fault, "key")
    store.step(run)
    store = Store(path)
    while store.step(run) not in TERMINAL:
        pass
    report = store.report(run)
    assert report["state"] == state
    assert report["affected"] == (report["exposed"] if fault == "broad" else 0)
    assert [e["seq"] for e in report["events"]] == list(range(report["tick"] + 1))
    with store.connection() as db:
        assert {r[0] for r in db.execute("SELECT revision FROM endpoints")} == {
            revision(cfg if state == "healthy" else BASE)
        }
    assert store.step(run) == state
    assert store.report(run) == report


@pytest.mark.parametrize("same_key", [True, False])
def test_concurrent_admission(tmp_path, same_key):
    db = Store(tmp_path / "test.db")
    fid = db.new_fleet(20, 0)

    def submit(i):
        try:
            return db.launch(fid, BASE, "canary", "none", "key" if same_key else str(i))
        except Conflict:
            return None

    with ThreadPoolExecutor(max_workers=4) as executor:
        ids = list(executor.map(submit, range(4)))
    assert ids.count(1) == (4 if same_key else 1)
    with pytest.raises(Conflict):
        db.launch(
            fid,
            dict(BASE, name="other"),
            "canary",
            "none",
            "key" if same_key else "another",
        )


def test_interrupted_tick_is_atomic(tmp_path, monkeypatch):
    db = Store(tmp_path / "test.db")
    fid = db.new_fleet(10, 42)
    run = db.launch(fid, dict(BASE, name="candidate"), "immediate", "broad", "one")
    before = db.report(run)

    def fail(*args):
        raise RuntimeError("worker interrupted before event commit")

    with monkeypatch.context() as m:
        m.setattr(db, "event", fail)
        with pytest.raises(RuntimeError):
            db.step(run)
    assert db.report(run) == before
    with db.connection() as conn:
        assert conn.execute(
            "SELECT count(DISTINCT revision),min(revision) FROM endpoints"
        ).fetchone()[1] == revision(BASE)
    assert db.step(run) == "paused"


def test_verification_mismatch_blocks_release(tmp_path):
    db = Store(tmp_path / "test.db")
    fid = db.new_fleet(10, 0)
    run = db.launch(fid, dict(BASE, name="new"), "immediate", "broad", "one")
    assert db.step(run) == "paused"
    db.rollback(run)
    assert db.step(run) == "verifying"
    with db.connection(True) as conn:
        conn.execute(
            "UPDATE endpoints SET revision=? WHERE rank=0",
            (revision(dict(BASE, name="new")),),
        )
    assert db.step(run) == "recovery_failed"
    with pytest.raises(Conflict):
        db.launch(fid, BASE, "immediate", "none", "two")


def test_repeated_rollback_before_exposure(tmp_path):
    db = Store(tmp_path / "test.db")
    run = db.launch(db.new_fleet(1, 0), BASE, "canary", "none", "one")
    db.rollback(run)
    db.rollback(run)
    db.step(run)
    assert db.step(run) == "recovered"
    assert db.report(run)["exposed"] == 0


def test_restore_each_endpoints_prior_revision(tmp_path):
    import json

    db = Store(tmp_path / "mixed.db")
    fid = db.new_fleet(100, 42)
    old = dict(BASE, name="previous-canary")
    with db.connection(True) as conn:
        conn.execute(
            "INSERT INTO revisions VALUES (?,?)", (revision(old), json.dumps(old))
        )
        conn.execute("UPDATE endpoints SET revision=? WHERE rank<10", (revision(old),))
    run = db.launch(fid, dict(BASE, name="next"), "immediate", "broad", "mixed")
    while db.step(run) not in TERMINAL:
        pass
    with db.connection() as conn:
        assert [
            r[0] for r in conn.execute("SELECT revision FROM endpoints ORDER BY rank")
        ] == [revision(old)] * 10 + [revision(BASE)] * 90
