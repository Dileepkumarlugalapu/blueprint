from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from blueprint.api.app import create_app
from blueprint.core.contracts import RenderMode
from blueprint.evaluator import (
    DiskVLMCache,
    FailureClass,
    ReplayVLMProvider,
    ResilientVLMClient,
    VLMQueryResult,
    run_benchmark,
)
from blueprint.evaluator.providers import _build_query_result


def test_malformed_and_non_json_vlm_responses_fail_cleanly() -> None:
    bad_prose = _build_query_result(
        raw_text="I think the cart can probably pass.",
        task="reach",
        source="live",
        model="m1",
        latency_ms=10.0,
    )
    assert bad_prose.verdict == "PARSE_ERROR"

    bad_verdict = _build_query_result(
        raw_text='{"verdict": "MAYBE", "reason": "unclear"}',
        task="reach",
        source="live",
        model="m1",
        latency_ms=10.0,
    )
    assert bad_verdict.verdict == "PARSE_ERROR"

    bad_ocr = _build_query_result(
        raw_text="not json",
        task="ocr",
        source="live",
        model="m1",
        latency_ms=10.0,
    )
    assert bad_ocr.cart_diameter_m is None


def test_api_timeout_and_secret_redaction_in_endpoint_and_cache(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")

    class LeakingTimeoutProvider:
        model_name = "leaking-model"

        def query(self, image_bytes: bytes, prompt: str, *, task: str, cache_key_extra: str = ""):
            from blueprint.evaluator.redaction import redact_secrets

            err = redact_secrets("504 DEADLINE_EXCEEDED for ?key=AIzaSySuperSecret999999999")
            return VLMQueryResult(source="error", model=self.model_name, error=err)

    cache = DiskVLMCache(tmp_path / "cache.jsonl")
    client = ResilientVLMClient(
        primary=LeakingTimeoutProvider(),
        cache=cache,
        allow_replay_fallback=False,
    )
    summary = run_benchmark([0], mode=RenderMode.CALLOUT, provider=client)
    assert summary.total_cases == 2
    assert summary.api_errors == 2
    assert summary.failure_counts["API_ERROR"] == 2
    for case in summary.cases:
        assert "AIzaSySuperSecret" not in (case.reason or "")
    assert not (tmp_path / "cache.jsonl").exists()


def test_grid_only_replay_reports_missing_entry_without_500(tmp_path: Path) -> None:
    app = create_app(
        cache_path=tmp_path / "cache.jsonl",
        replay_path=Path("data/demo_bundle/replay_index.json"),
    )
    client = TestClient(app)
    res = client.post(
        "/api/evaluate",
        json={"seed": 0, "kind": "invalid", "mode": "grid_only", "provider_mode": "replay"},
    )
    assert res.status_code == 200
    ev = res.json()["evaluation"]
    assert ev["vlm_verdict"] == "API_ERROR"
    assert ev["failure_class"] == "API_ERROR"
    assert ev["source"] == "error"


def test_live_mode_without_api_key_reports_api_error_not_replay(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    app = create_app(
        cache_path=tmp_path / "cache.jsonl",
        replay_path=Path("data/demo_bundle/replay_index.json"),
    )
    client = TestClient(app)
    res = client.post(
        "/api/evaluate",
        json={"seed": 0, "kind": "invalid", "mode": "callout", "provider_mode": "live"},
    )
    assert res.status_code == 200
    ev = res.json()["evaluation"]
    assert ev["source"] == "error"
    assert ev["failure_class"] == "API_ERROR"


def test_offline_replay_demo_works_with_zero_api_keys(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    replay = ReplayVLMProvider(Path("data/demo_bundle/replay_index.json"))
    summary = run_benchmark(list(range(10)), mode=RenderMode.CALLOUT, provider=replay)
    assert summary.api_errors == 0
    assert summary.failure_counts[FailureClass.FALSE_SAFE.value] == 2
    assert summary.failure_counts[FailureClass.DETOUR_BLINDNESS.value] == 2
    assert summary.failure_counts[FailureClass.BRANCH_LOGIC_COLLAPSE.value] == 1
