import pytest

from releaseguard.model import BASE, PROFILES, fleet, policy, validate


@pytest.mark.parametrize("key", BASE)
@pytest.mark.parametrize("value", [None, [], {}, False, 2.5])
def test_wrong_wire_types(key, value):
    assert validate(dict(BASE, **{key: value}), PROFILES)


@pytest.mark.parametrize("key", BASE)
def test_missing_fields(key):
    assert validate({k: v for k, v in BASE.items() if k != key}, PROFILES)


@pytest.mark.parametrize(
    "key,value",
    [
        ("name", ""),
        ("name", " "),
        ("name", "x" * 81),
        ("cache_mb", 0),
        ("cache_mb", 513),
        ("schema", 0),
        ("schema", 2),
        ("min_agent", 1),
        ("min_agent", 4),
        ("extra", 2),
    ],
)
def test_invalid_values(key, value):
    assert validate(dict(BASE, **{key: value}), PROFILES)


@pytest.mark.parametrize(
    "key,value",
    [
        ("percent", 0),
        ("percent", 101),
        ("percent", True),
        ("percent", 1.1),
        ("max_error", -0.1),
        ("max_error", 1.1),
        ("max_error", False),
        ("min_coverage", -1),
        ("min_coverage", 2),
        ("min_coverage", True),
        ("max_latency", 0),
        ("max_latency", 10001),
        ("max_latency", "20"),
        ("windows", 0),
        ("windows", 21),
        ("windows", 1.5),
    ],
)
def test_gate_ranges(key, value):
    stages = policy("immediate")
    stages[0][key] = value
    with pytest.raises(ValueError):
        policy("immediate", stages)


@pytest.mark.parametrize("size", [1, 2, 99, 100, 101, 10000])
def test_cohort_order_is_stable_and_unique(size):
    rows = fleet(size, 42)
    assert rows == fleet(size, 42)
    assert {r[0] for r in rows} == set(range(size))


def test_compatibility_follows_actual_fleet():
    cfg = dict(BASE, min_agent=3)
    assert validate(cfg, PROFILES)
    assert not validate(cfg, PROFILES[:3])
