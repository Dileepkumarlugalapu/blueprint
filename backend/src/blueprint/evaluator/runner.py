from __future__ import annotations

from typing import Literal

from blueprint.core.contracts import BlueprintSpec, RenderMode
from blueprint.evaluator.core import (
    OCR_PROMPT,
    REACH_PROMPT,
    VLMProvider,
    classify_failure,
    summarize_evaluations,
)
from blueprint.evaluator.models import BenchmarkSummary, CaseEvaluation
from blueprint.generator.factory import generate_pair
from blueprint.renderer.svg import render_blueprint_png_bytes


def evaluate_blueprint_case(
    spec: BlueprintSpec,
    *,
    kind: Literal["valid", "invalid"],
    mode: RenderMode,
    provider: VLMProvider,
    repeat_on_fail: bool = True,
) -> CaseEvaluation:
    png_bytes, _ = render_blueprint_png_bytes(spec, mode=mode)
    replay_key = f"{spec.case_id}:{mode.value}"

    ocr_res = provider.query(png_bytes, OCR_PROMPT, task="ocr", cache_key_extra=replay_key)
    ocr_ok = (
        ocr_res.error is None
        and ocr_res.cart_diameter_m is not None
        and abs(ocr_res.cart_diameter_m - spec.cart_width_m) < 0.05
    )

    reach_res = provider.query(png_bytes, REACH_PROMPT, task="reach", cache_key_extra=replay_key)
    is_api_err = reach_res.error is not None
    is_parse_err = (not is_api_err) and reach_res.verdict not in {"PASS", "FAIL"}
    vlm_ok = (
        (not is_api_err)
        and (not is_parse_err)
        and ((reach_res.verdict == "PASS") == spec.expected_pass)
    )

    repeat_verdict: str | None = None
    if repeat_on_fail and (not vlm_ok) and (not is_api_err):
        rep_res = provider.query(
            png_bytes, REACH_PROMPT, task="reach_repeat", cache_key_extra=replay_key
        )
        repeat_verdict = rep_res.verdict if rep_res.error is None else "API_ERROR"

    failure_class = classify_failure(
        expected_pass=spec.expected_pass,
        ocr_ok=ocr_ok,
        vlm_verdict=reach_res.verdict,
        archetype=spec.archetype,
        is_api_error=is_api_err,
        is_parse_error=is_parse_err,
    )

    return CaseEvaluation(
        seed=spec.seed,
        archetype=spec.archetype,
        kind=kind,
        mode=mode,
        expected_pass=spec.expected_pass,
        ocr_ok=ocr_ok,
        vlm_verdict=reach_res.verdict if not is_api_err else "API_ERROR",
        vlm_ok=vlm_ok,
        repeat_verdict=repeat_verdict,
        failure_class=failure_class,
        source=reach_res.source,
        reason=reach_res.error if is_api_err else reach_res.reason,
        ocr_raw=ocr_res.raw_text,
        reach_raw=reach_res.raw_text,
    )


def run_benchmark(
    seeds: list[int],
    *,
    mode: RenderMode,
    provider: VLMProvider,
    repeat_on_fail: bool = True,
) -> BenchmarkSummary:
    cases: list[CaseEvaluation] = []
    for seed in seeds:
        pair = generate_pair(seed)
        cases.append(
            evaluate_blueprint_case(
                pair.valid,
                kind="valid",
                mode=mode,
                provider=provider,
                repeat_on_fail=repeat_on_fail,
            )
        )
        cases.append(
            evaluate_blueprint_case(
                pair.invalid,
                kind="invalid",
                mode=mode,
                provider=provider,
                repeat_on_fail=repeat_on_fail,
            )
        )
    summary = summarize_evaluations(cases)
    return BenchmarkSummary(
        total_cases=int(summary["total_cases"]),  # type: ignore[arg-type]
        ocr_accuracy=float(summary["ocr_accuracy"]),  # type: ignore[arg-type]
        reach_accuracy=float(summary["reach_accuracy"]),  # type: ignore[arg-type]
        pair_consistency=float(summary["pair_consistency"]),  # type: ignore[arg-type]
        api_errors=int(summary["api_errors"]),  # type: ignore[arg-type]
        failure_counts=dict(summary["failure_counts"]),  # type: ignore[arg-type]
        cases=tuple(cases),
    )
