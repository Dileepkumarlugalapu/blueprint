from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import Field

from blueprint.core.contracts import Archetype, RenderMode, StrictModel


class FailureClass(StrEnum):
    NONE = "NONE"
    FALSE_SAFE = "FALSE_SAFE"
    DETOUR_BLINDNESS = "DETOUR_BLINDNESS"
    BRANCH_LOGIC_COLLAPSE = "BRANCH_LOGIC_COLLAPSE"
    OCR_ERROR = "OCR_ERROR"
    PARSE_ERROR = "PARSE_ERROR"
    API_ERROR = "API_ERROR"


class VLMQueryResult(StrictModel):
    verdict: str = ""
    reason: str | None = None
    cart_diameter_m: float | None = None
    dimension_callout_m: float | None = None
    raw_text: str = ""
    source: Literal["live", "cache", "replay", "error"] = "live"
    model: str = ""
    latency_ms: float = Field(default=0.0, ge=0.0)
    error: str | None = None


class CaseEvaluation(StrictModel):
    seed: int = Field(ge=0)
    archetype: Archetype
    kind: Literal["valid", "invalid"]
    mode: RenderMode
    expected_pass: bool
    ocr_ok: bool
    vlm_verdict: str
    vlm_ok: bool
    repeat_verdict: str | None = None
    failure_class: FailureClass
    source: Literal["live", "cache", "replay", "error"]
    reason: str | None = None
    ocr_raw: str = ""
    reach_raw: str = ""


class BenchmarkSummary(StrictModel):
    total_cases: int = Field(ge=0)
    ocr_accuracy: float = Field(ge=0.0, le=1.0)
    reach_accuracy: float = Field(ge=0.0, le=1.0)
    pair_consistency: float = Field(ge=0.0, le=1.0)
    api_errors: int = Field(ge=0)
    failure_counts: dict[str, int]
    cases: tuple[CaseEvaluation, ...]
