from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path

from blueprint.evaluator.core import (
    PROMPT_VERSION,
    DiskVLMCache,
    VLMProvider,
    compute_cache_key,
    parse_json_payload,
)
from blueprint.evaluator.models import VLMQueryResult
from blueprint.evaluator.redaction import redact_secrets


def _build_query_result(
    *,
    raw_text: str,
    task: str,
    source: str,
    model: str,
    latency_ms: float,
) -> VLMQueryResult:
    try:
        parsed = parse_json_payload(raw_text)
    except Exception:
        return VLMQueryResult(
            verdict="PARSE_ERROR" if task == "reach" else "",
            raw_text=raw_text,
            source=source,  # type: ignore[arg-type]
            model=model,
            latency_ms=latency_ms,
        )

    if task == "ocr":
        cd = parsed.get("cart_diameter_m")
        dc = parsed.get("dimension_callout_m")
        return VLMQueryResult(
            cart_diameter_m=float(cd) if cd is not None else None,
            dimension_callout_m=float(dc) if dc is not None else None,
            raw_text=raw_text,
            source=source,  # type: ignore[arg-type]
            model=model,
            latency_ms=latency_ms,
        )

    verdict = str(parsed.get("verdict", "")).strip().upper()
    if verdict not in {"PASS", "FAIL"}:
        verdict = "PARSE_ERROR"
    reason = parsed.get("reason")
    return VLMQueryResult(
        verdict=verdict,
        reason=str(reason) if reason is not None else None,
        raw_text=raw_text,
        source=source,  # type: ignore[arg-type]
        model=model,
        latency_ms=latency_ms,
    )


class GeminiVLMProvider:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        model_name: str | None = None,
        timeout_ms: int = 30_000,
        max_retries: int = 2,
    ) -> None:
        self.api_key = (
            api_key
            if api_key is not None
            else (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "")
        )
        self.model_name = model_name or os.getenv("GEMINI_VLM_MODEL", "gemini-3.1-flash-lite")
        self.timeout_ms = timeout_ms
        self.max_retries = max_retries

    def query(
        self,
        image_bytes: bytes,
        prompt: str,
        *,
        task: str,
        cache_key_extra: str = "",
    ) -> VLMQueryResult:
        if not self.api_key.strip():
            return VLMQueryResult(
                source="error",
                model=self.model_name,
                error="GEMINI_API_KEY is not configured",
            )
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(api_version="v1beta", timeout=self.timeout_ms),
        )
        last_err = ""
        t0 = time.perf_counter()
        for attempt in range(self.max_retries + 1):
            try:
                resp = client.models.generate_content(
                    model=self.model_name,
                    contents=[
                        types.Part.from_bytes(data=image_bytes, mime_type="image/png"),
                        prompt,
                    ],
                    config=types.GenerateContentConfig(temperature=0.0),
                )
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                return _build_query_result(
                    raw_text=resp.text or "",
                    task=task,
                    source="live",
                    model=self.model_name,
                    latency_ms=latency_ms,
                )
            except Exception as exc:
                last_err = redact_secrets(str(exc))
                if attempt < self.max_retries:
                    time.sleep(1.5 * (attempt + 1))

        return VLMQueryResult(
            source="error",
            model=self.model_name,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            error=last_err,
        )


class OpenAIVLMProvider:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        model_name: str | None = None,
        timeout_s: float = 30.0,
        max_retries: int = 2,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("OPENAI_API_KEY", "")
        self.model_name = model_name or os.getenv("OPENAI_VLM_MODEL", "gpt-4o")
        self.timeout_s = timeout_s
        self.max_retries = max_retries

    def query(
        self,
        image_bytes: bytes,
        prompt: str,
        *,
        task: str,
        cache_key_extra: str = "",
    ) -> VLMQueryResult:
        if not self.api_key.strip():
            return VLMQueryResult(
                source="error",
                model=self.model_name,
                error="OPENAI_API_KEY is not configured",
            )
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, timeout=self.timeout_s, max_retries=0)
        b64 = base64.b64encode(image_bytes).decode("ascii")
        last_err = ""
        t0 = time.perf_counter()
        for attempt in range(self.max_retries + 1):
            try:
                resp = client.chat.completions.create(
                    model=self.model_name,
                    temperature=0.0,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": f"data:image/png;base64,{b64}"},
                                },
                            ],
                        }
                    ],
                )
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                return _build_query_result(
                    raw_text=resp.choices[0].message.content or "",
                    task=task,
                    source="live",
                    model=self.model_name,
                    latency_ms=latency_ms,
                )
            except Exception as exc:
                last_err = redact_secrets(str(exc))
                if attempt < self.max_retries:
                    time.sleep(1.5 * (attempt + 1))

        return VLMQueryResult(
            source="error",
            model=self.model_name,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            error=last_err,
        )


class ReplayVLMProvider:
    """Serves real previously recorded VLM outputs from data/demo_bundle/replay_index.json."""

    def __init__(self, replay_path: Path) -> None:
        self.replay_path = replay_path
        self.model_name = "replay:gemini-3.1-flash-lite"
        self._records: dict[str, dict] = {}
        if replay_path.is_file():
            data = json.loads(replay_path.read_text(encoding="utf-8"))
            self.model_name = str(data.get("model", self.model_name))
            self._records = data.get("entries", {})

    def query(
        self,
        image_bytes: bytes,
        prompt: str,
        *,
        task: str,
        cache_key_extra: str = "",
    ) -> VLMQueryResult:
        entry = self._records.get(cache_key_extra)
        if entry is None:
            return VLMQueryResult(
                source="error",
                model=self.model_name,
                error=f"No recorded replay entry for key '{cache_key_extra}'",
            )
        if task == "ocr":
            ocr = entry.get("ocr_parsed", {})
            return VLMQueryResult(
                cart_diameter_m=ocr.get("cart_diameter_m"),
                dimension_callout_m=ocr.get("dimension_callout_m"),
                raw_text=json.dumps(ocr),
                source="replay",
                model=self.model_name,
            )
        if task == "reach_repeat":
            verdict = entry.get("repeat_verdict") or entry.get("vlm_verdict", "")
            return VLMQueryResult(
                verdict=str(verdict),
                reason=entry.get("vlm_reason"),
                raw_text=json.dumps({"verdict": verdict, "reason": entry.get("vlm_reason")}),
                source="replay",
                model=self.model_name,
            )
        return VLMQueryResult(
            verdict=str(entry.get("vlm_verdict", "")),
            reason=entry.get("vlm_reason"),
            raw_text=json.dumps(
                {"verdict": entry.get("vlm_verdict", ""), "reason": entry.get("vlm_reason")}
            ),
            source="replay",
            model=self.model_name,
        )


class ResilientVLMClient:
    """Combines primary VLMProvider, DiskVLMCache, and optional explicit replay fallback."""

    def __init__(
        self,
        *,
        primary: VLMProvider,
        cache: DiskVLMCache | None = None,
        replay: ReplayVLMProvider | None = None,
        allow_replay_fallback: bool = False,
    ) -> None:
        self.primary = primary
        self.cache = cache
        self.replay = replay
        self.allow_replay_fallback = allow_replay_fallback
        self.model_name = primary.model_name

    def query(
        self,
        image_bytes: bytes,
        prompt: str,
        *,
        task: str,
        cache_key_extra: str = "",
    ) -> VLMQueryResult:
        key = compute_cache_key(self.primary.model_name, PROMPT_VERSION, task, image_bytes)
        if self.cache is not None:
            hit = self.cache.get(key)
            if hit is not None:
                return hit

        res = self.primary.query(image_bytes, prompt, task=task, cache_key_extra=cache_key_extra)
        if res.error is None:
            if self.cache is not None:
                self.cache.put(key, res)
            return res

        if self.allow_replay_fallback and self.replay is not None:
            rep = self.replay.query(image_bytes, prompt, task=task, cache_key_extra=cache_key_extra)
            if rep.error is None:
                return rep

        return res
