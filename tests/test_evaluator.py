from pathlib import Path

from blueprint.core.contracts import Archetype, RenderMode
from blueprint.evaluator import (
    DiskVLMCache,
    FailureClass,
    ReplayVLMProvider,
    ResilientVLMClient,
    VLMQueryResult,
    classify_failure,
    compute_cache_key,
    redact_secrets,
    run_benchmark,
)


def test_redact_secrets_scrubs_keys_and_tokens() -> None:
    raw = (
        "Error calling https://api.example.com?key=AIzaSyDummySecret123456 "
        "with sk-projDummyOpenAIKey12345 and Bearer eyJhbGciOi.payload.sig"
    )
    redacted = redact_secrets(raw)
    assert "AIzaSyDummySecret123456" not in redacted
    assert "sk-projDummyOpenAIKey12345" not in redacted
    assert "eyJhbGciOi.payload.sig" not in redacted
    assert "[REDACTED" in redacted


def test_disk_cache_hits_and_never_poisons_on_error(tmp_path: Path) -> None:
    cache_path = tmp_path / "cache.jsonl"
    cache = DiskVLMCache(cache_path)
    img = b"fake-png-bytes"
    key = compute_cache_key("m1", "v1", "reach", img)

    # Errors and PARSE_ERROR must NOT be cached
    cache.put(key, VLMQueryResult(source="error", model="m1", error="503 unavailable"))
    assert cache.get(key) is None
    cache.put(key, VLMQueryResult(source="live", model="m1", verdict="PARSE_ERROR"))
    assert cache.get(key) is None

    # Valid response IS cached and survives reload
    cache.put(key, VLMQueryResult(source="live", model="m1", verdict="PASS", reason="ok"))
    reloaded = DiskVLMCache(cache_path)
    hit = reloaded.get(key)
    assert hit is not None
    assert hit.source == "cache"
    assert hit.verdict == "PASS"


def test_resilient_client_falls_back_to_replay_on_error(tmp_path: Path) -> None:
    class FailingProvider:
        model_name = "failing-model"

        def query(self, image_bytes: bytes, prompt: str, *, task: str, cache_key_extra: str = ""):
            return VLMQueryResult(source="error", model=self.model_name, error="timeout")

    replay = ReplayVLMProvider(Path("data/demo_bundle/replay_index.json"))
    client_no_fb = ResilientVLMClient(
        primary=FailingProvider(),
        cache=DiskVLMCache(tmp_path / "c1.jsonl"),
        replay=replay,
        allow_replay_fallback=False,
    )
    err_res = client_no_fb.query(b"x", "p", task="reach", cache_key_extra="seed_00_invalid:callout")
    assert err_res.source == "error"

    client_fb = ResilientVLMClient(
        primary=FailingProvider(),
        cache=DiskVLMCache(tmp_path / "c2.jsonl"),
        replay=replay,
        allow_replay_fallback=True,
    )
    fb_res = client_fb.query(b"x", "p", task="reach", cache_key_extra="seed_00_invalid:callout")
    assert fb_res.source == "replay"
    assert fb_res.verdict == "PASS"

    # WP02-R01 regression: permuted case_id must NOT get stale base replay hit
    stale_res = client_fb.query(
        b"x", "p", task="reach", cache_key_extra="seed_00_invalid_mirror_x:callout"
    )
    assert stale_res.source == "error"


def test_failure_classifier_taxonomy() -> None:
    assert (
        classify_failure(
            expected_pass=False,
            ocr_ok=True,
            vlm_verdict="PASS",
            archetype=Archetype.CORRIDOR_PINCH,
        )
        is FailureClass.FALSE_SAFE
    )
    assert (
        classify_failure(
            expected_pass=True,
            ocr_ok=True,
            vlm_verdict="FAIL",
            archetype=Archetype.RACK_DETOUR_TRAP,
        )
        is FailureClass.DETOUR_BLINDNESS
    )
    assert (
        classify_failure(
            expected_pass=True,
            ocr_ok=True,
            vlm_verdict="FAIL",
            archetype=Archetype.CHOKE_PILLAR,
        )
        is FailureClass.BRANCH_LOGIC_COLLAPSE
    )
    assert (
        classify_failure(
            expected_pass=True,
            ocr_ok=False,
            vlm_verdict="FAIL",
            archetype=Archetype.CHOKE_PILLAR,
        )
        is FailureClass.OCR_ERROR
    )
    assert (
        classify_failure(
            expected_pass=True,
            ocr_ok=True,
            vlm_verdict="API_ERROR",
            archetype=Archetype.CHOKE_PILLAR,
            is_api_error=True,
        )
        is FailureClass.API_ERROR
    )


def test_replay_benchmark_reproduces_recorded_ten_seed_metrics() -> None:
    replay = ReplayVLMProvider(Path("data/demo_bundle/replay_index.json"))
    summary = run_benchmark(list(range(10)), mode=RenderMode.CALLOUT, provider=replay)
    assert summary.total_cases == 20
    assert summary.ocr_accuracy == 1.0
    assert summary.reach_accuracy == 0.75
    assert summary.pair_consistency == 0.5
    assert summary.api_errors == 0
    assert summary.failure_counts["FALSE_SAFE"] == 2
    assert summary.failure_counts["DETOUR_BLINDNESS"] == 2
    assert summary.failure_counts["BRANCH_LOGIC_COLLAPSE"] == 1
