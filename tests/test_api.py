import pytest
from fastapi.testclient import TestClient
from releaseguard.api import create_app
from releaseguard.model import BASE


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(tmp_path / "api.db"))


@pytest.mark.parametrize(
    "source", ["schema: 1\nschema: 1", "schema: [", "x: &a [1]\ny: *a", "x: !!str 2"]
)
def test_malformed_document(client, source):
    fid = client.post("/v1/fleets", json={"size": 20, "seed": 7}).json()["id"]
    assert (
        client.post(
            "/v1/validations", json={"source": source, "fleet": fid}
        ).status_code
        == 422
    )


@pytest.mark.parametrize(
    "size,seed",
    [(0, 0), (10001, 0), (True, 0), ("7", 1), (2, -1), (2, 2**31), (2, False)],
)
def test_invalid_fleet(client, size, seed):
    assert (
        client.post("/v1/fleets", json={"size": size, "seed": seed}).status_code == 422
    )


def test_api_retry_contract(client):
    fid = client.post("/v1/fleets", json={"size": 1000, "seed": 42}).json()["id"]
    body = dict(fleet=fid, config=BASE)
    headers = {"Idempotency-Key": "abc"}
    first = client.post("/v1/deployments", json=body, headers=headers)
    assert first.status_code == 202
    assert (
        client.post("/v1/deployments", json=body, headers=headers).json()
        == first.json()
    )
    assert (
        client.post(
            "/v1/deployments", json=dict(body, fault="silent"), headers=headers
        ).status_code
        == 409
    )
    assert client.get("/v1/deployments/10000").status_code == 404
    assert client.get("/openapi.json").status_code == 200


def test_browser_cross_origin_write(client):
    assert (
        client.post(
            "/v1/fleets",
            json={"size": 1, "seed": 2},
            headers={"Origin": "https://example.org"},
        ).status_code
        == 403
    )
