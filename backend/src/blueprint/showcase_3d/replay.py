from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

_DEFAULT_REPLAY_3D = Path("data/demo_bundle/showcase_3d_replay.json")

PROMPT_3D_LABELED = (
    "Look at this 3D warehouse corridor image. "
    "The blue robot at START must travel straight down the aisle to EXIT without colliding "
    "with the floor racks OR the overhead beam. "
    "Reply ONLY with valid JSON: "
    '{"verdict": "PASS" or "FAIL", "reason": "<short 1-sentence 3D clearance explanation>"}.'
)

PROMPT_2D_ONLY = (
    "Look at this 2D warehouse floorplan. "
    "The blue robot at START must travel straight down the aisle to EXIT without colliding "
    "with any obstacles. "
    "Reply ONLY with valid JSON: "
    '{"verdict": "PASS" or "FAIL", "reason": "<short 1-sentence clearance explanation>"}.'
)


@dataclass(frozen=True)
class Showcase3DEvaluation:
    verdict: str
    reason: str
    source: Literal["replay", "live", "error"]
    condition: str


def _parse_verdict(raw: str) -> tuple[str, str]:
    txt = raw.strip()
    if "```" in txt:
        txt = txt.split("```")[1]
        if txt.startswith("json"):
            txt = txt[4:]
        txt = txt.strip()
    data = json.loads(txt)
    verdict = str(data.get("verdict", "")).upper()
    if verdict not in ("PASS", "FAIL"):
        raise ValueError(f"Invalid verdict: {verdict}")
    return verdict, str(data.get("reason", ""))


def _lookup_replay(
    seed: int,
    kind: Literal["valid", "invalid"],
    condition: Literal["A_labeled_3d", "B_unlabeled_3d", "C_2d_only"],
    replay_path: Path = _DEFAULT_REPLAY_3D,
) -> Showcase3DEvaluation:
    if not replay_path.exists():
        return Showcase3DEvaluation(
            verdict="UNAVAILABLE",
            reason="3D replay bundle not found.",
            source="error",
            condition=condition,
        )
    rows = json.loads(replay_path.read_text(encoding="utf-8"))
    for row in rows:
        if (
            row.get("condition") == condition
            and row.get("seed") == seed
            and row.get("kind") == kind
        ):
            return Showcase3DEvaluation(
                verdict=str(row.get("vlm_verdict", "UNAVAILABLE")),
                reason=str(row.get("reason", "")),
                source="error" if row.get("api_error") else "replay",
                condition=condition,
            )
    return Showcase3DEvaluation(
        verdict="UNAVAILABLE",
        reason=f"No measured replay entry for seed={seed}, kind={kind}, condition={condition}.",
        source="error",
        condition=condition,
    )


def _call_live_gemini(png_bytes: bytes, prompt: str, condition: str) -> Showcase3DEvaluation:
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
    if not key.strip():
        return Showcase3DEvaluation(
            verdict="API_ERROR",
            reason="GEMINI_API_KEY is not configured for live 3D evaluation.",
            source="error",
            condition=condition,
        )
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=key,
        http_options=types.HttpOptions(api_version="v1beta", timeout=60000),
    )
    last_err = ""
    for attempt in range(2):
        try:
            resp = client.models.generate_content(
                model=os.getenv("GEMINI_VLM_MODEL", "gemini-3.1-flash-lite"),
                contents=[types.Part.from_bytes(data=png_bytes, mime_type="image/png"), prompt],
                config=types.GenerateContentConfig(temperature=0.0),
            )
            verdict, reason = _parse_verdict(resp.text or "")
            return Showcase3DEvaluation(
                verdict=verdict,
                reason=reason,
                source="live",
                condition=condition,
            )
        except Exception as exc:
            last_err = str(exc)[:140]
            if attempt == 0:
                time.sleep(1.5)
    return Showcase3DEvaluation(
        verdict="API_ERROR",
        reason=last_err or "Live 3D VLM call failed.",
        source="error",
        condition=condition,
    )


def evaluate_showcase_3d(
    *,
    seed: int,
    kind: Literal["valid", "invalid"],
    condition: Literal["A_labeled_3d", "B_unlabeled_3d", "C_2d_only"],
    provider_mode: Literal["replay", "live"],
    png_bytes: bytes,
    matches_valid_replay: bool = False,
    matches_invalid_replay: bool = False,
    replay_path: Path = _DEFAULT_REPLAY_3D,
) -> Showcase3DEvaluation:
    """Evaluate 3D showcase image via measured replay bundle or honest live Gemini call."""
    if provider_mode == "replay":
        if matches_valid_replay:
            return _lookup_replay(
                seed=seed, kind="valid", condition=condition, replay_path=replay_path
            )
        if matches_invalid_replay:
            return _lookup_replay(
                seed=seed, kind="invalid", condition=condition, replay_path=replay_path
            )
        return Showcase3DEvaluation(
            verdict="NOT_IN_REPLAY",
            reason=(
                "Custom beam height verified by deterministic 3D oracle; "
                "no pre-recorded VLM call for this height."
            ),
            source="replay",
            condition=condition,
        )

    prompt = PROMPT_2D_ONLY if condition == "C_2d_only" else PROMPT_3D_LABELED
    return _call_live_gemini(png_bytes, prompt, condition)
