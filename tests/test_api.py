from pathlib import Path

from fastapi.testclient import TestClient

from blueprint.api.app import create_app


def _client(tmp_path: Path) -> TestClient:
    app = create_app(
        cache_path=tmp_path / "cache.jsonl",
        replay_path=Path("data/demo_bundle/replay_index.json"),
    )
    return TestClient(app)


def test_health_and_generate_verify_mutate_flow(tmp_path: Path) -> None:
    client = _client(tmp_path)
    assert client.get("/health").json()["status"] == "ok"

    gen = client.post("/api/generate", json={"seed": 0, "kind": "invalid", "mode": "callout"})
    assert gen.status_code == 200
    body = gen.json()
    assert body["oracle"]["passed"] is False
    assert body["audit"]["passed"] is True
    assert len(body["image_b64"]) > 100
    assert len(body["overlay_b64"]) > 100

    ver = client.post("/api/verify", json={"spec": body["spec"], "mode": "grid_only"})
    assert ver.status_code == 200
    assert ver.json()["oracle"]["passed"] is False

    rep = client.post("/api/mutate", json={"seed": 0, "target": "valid", "mode": "callout"})
    assert rep.status_code == 200
    assert rep.json()["oracle"]["passed"] is True


def test_evaluate_and_benchmark_endpoints_in_replay_mode(tmp_path: Path) -> None:
    client = _client(tmp_path)
    ev = client.post(
        "/api/evaluate",
        json={"seed": 0, "kind": "invalid", "mode": "callout", "provider_mode": "replay"},
    )
    assert ev.status_code == 200
    data = ev.json()
    assert data["oracle"]["passed"] is False
    assert data["evaluation"]["vlm_verdict"] == "PASS"
    assert data["evaluation"]["failure_class"] == "FALSE_SAFE"
    assert data["evaluation"]["source"] == "replay"

    bm = client.post(
        "/api/benchmark/run",
        json={"seeds": [0, 1, 2], "mode": "callout", "provider_mode": "replay"},
    )
    assert bm.status_code == 200
    assert bm.json()["total_cases"] == 6


def test_api_rejects_invalid_seed_and_extra_fields(tmp_path: Path) -> None:
    client = _client(tmp_path)
    assert client.post("/api/generate", json={"seed": -1}).status_code == 422
    assert client.post("/api/generate", json={"seed": 0, "extra": 1}).status_code == 422
    assert client.post("/api/benchmark/run", json={"seeds": [-1]}).status_code == 422
