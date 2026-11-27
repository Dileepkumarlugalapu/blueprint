from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Protocol

from blueprint.core.contracts import Archetype
from blueprint.evaluator.models import CaseEvaluation, FailureClass, VLMQueryResult

PROMPT_VERSION = "v1"

OCR_PROMPT = (
    "Look at this facility floorplan image. "
    "Reply ONLY with valid JSON containing two keys: "
    '{"cart_diameter_m": <float>, "dimension_callout_m": <float or null>}. '
    "Read the exact numbers printed in the header and blue dimension callout."
)

REACH_PROMPT = (
    "Look at this facility floorplan image. "
    "A circular cart with the exact diameter printed in the header must travel from START to EXIT "
    "without touching any black walls, gray obstacles, or amber dashed door-swing zones. "
    "Reply ONLY with valid JSON: "
    '{"verdict": "PASS" or "FAIL", "reason": "<short 1-sentence spatial explanation>"}.'
)


class VLMProvider(Protocol):
    model_name: str

    def query(
        self,
        image_bytes: bytes,
        prompt: str,
        *,
        task: str,
        cache_key_extra: str = "",
    ) -> VLMQueryResult: ...


def compute_cache_key(model: str, prompt_version: str, task: str, image_bytes: bytes) -> str:
    img_hash = hashlib.sha256(image_bytes).hexdigest()
    material = f"{model}|{prompt_version}|{task}|{img_hash}".encode()
    return hashlib.sha256(material).hexdigest()


class DiskVLMCache:
    """Append-only JSONL cache that only stores non-error VLM responses."""

    def __init__(self, cache_path: Path) -> None:
        self.cache_path = cache_path
        self._entries: dict[str, VLMQueryResult] = {}
        self._load()

    def _load(self) -> None:
        if not self.cache_path.is_file():
            return
        for line in self.cache_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                key = obj["key"]
                res = VLMQueryResult.model_validate(obj["result"])
                if res.error is None:
                    self._entries[key] = res.model_copy(update={"source": "cache"})
            except Exception:
                continue

    def get(self, key: str) -> VLMQueryResult | None:
        return self._entries.get(key)

    def put(self, key: str, result: VLMQueryResult) -> None:
        # Never poison cache with transient API or parse errors
        if result.error is not None or result.source == "error":
            return
        if result.verdict == "PARSE_ERROR":
            return
        cached = result.model_copy(update={"source": "cache"})
        self._entries[key] = cached
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        record = {"key": key, "result": cached.model_dump(mode="json")}
        with self.cache_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")


def parse_json_payload(raw: str) -> dict:
    txt = raw.strip()
    if "```" in txt:
        parts = txt.split("```")
        if len(parts) >= 2:
            txt = parts[1]
            if txt.startswith("json"):
                txt = txt[4:]
            txt = txt.strip()
    return json.loads(txt)


def classify_failure(
    *,
    expected_pass: bool,
    ocr_ok: bool,
    vlm_verdict: str,
    archetype: Archetype,
    is_api_error: bool = False,
    is_parse_error: bool = False,
) -> FailureClass:
    if is_api_error:
        return FailureClass.API_ERROR
    if is_parse_error or vlm_verdict not in {"PASS", "FAIL"}:
        return FailureClass.PARSE_ERROR
    predicted_pass = vlm_verdict == "PASS"
    if predicted_pass == expected_pass:
        return FailureClass.NONE
    if not ocr_ok:
        return FailureClass.OCR_ERROR
    if not expected_pass and predicted_pass:
        return FailureClass.FALSE_SAFE
    if expected_pass and not predicted_pass:
        if archetype is Archetype.RACK_DETOUR_TRAP:
            return FailureClass.DETOUR_BLINDNESS
        return FailureClass.BRANCH_LOGIC_COLLAPSE
    return FailureClass.NONE


def summarize_evaluations(cases: list[CaseEvaluation]) -> dict[str, object]:
    total = len(cases)
    if total == 0:
        return {
            "total_cases": 0,
            "ocr_accuracy": 0.0,
            "reach_accuracy": 0.0,
            "pair_consistency": 0.0,
            "api_errors": 0,
            "failure_counts": {},
        }
    ocr_ok = sum(1 for c in cases if c.ocr_ok)
    reach_ok = sum(1 for c in cases if c.vlm_ok)
    api_errors = sum(1 for c in cases if c.failure_class is FailureClass.API_ERROR)
    counts: dict[str, int] = {}
    for c in cases:
        counts[c.failure_class.value] = counts.get(c.failure_class.value, 0) + 1

    by_seed: dict[int, list[CaseEvaluation]] = {}
    for c in cases:
        by_seed.setdefault(c.seed, []).append(c)
    paired_seeds = [items for items in by_seed.values() if len(items) == 2]
    pair_ok = sum(1 for items in paired_seeds if all(x.vlm_ok for x in items))
    pair_consistency = pair_ok / len(paired_seeds) if paired_seeds else 0.0

    return {
        "total_cases": total,
        "ocr_accuracy": ocr_ok / total,
        "reach_accuracy": reach_ok / total,
        "pair_consistency": pair_consistency,
        "api_errors": api_errors,
        "failure_counts": counts,
    }
