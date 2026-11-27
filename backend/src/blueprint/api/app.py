from __future__ import annotations

import base64
from pathlib import Path
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import Field

from blueprint import __version__
from blueprint.core.contracts import (
    BlueprintSpec,
    LayoutAudit,
    OracleResult,
    RenderMode,
    StrictModel,
)
from blueprint.evaluator import (
    BenchmarkSummary,
    CaseEvaluation,
    DiskVLMCache,
    GeminiVLMProvider,
    ReplayVLMProvider,
    ResilientVLMClient,
    evaluate_blueprint_case,
    run_benchmark,
)
from blueprint.generator import generate_pair
from blueprint.oracle import verify_blueprint
from blueprint.renderer import render_blueprint_png_bytes

_DEFAULT_CACHE = Path("data/vlm_cache.jsonl")
_DEFAULT_REPLAY = Path("data/demo_bundle/replay_index.json")


class GenerateRequest(StrictModel):
    seed: int = Field(default=0, ge=0, le=100_000)
    kind: Literal["valid", "invalid"] = "valid"
    mode: RenderMode = RenderMode.CALLOUT


class VerifyRequest(StrictModel):
    spec: BlueprintSpec
    mode: RenderMode = RenderMode.CALLOUT


class MutateRequest(StrictModel):
    seed: int = Field(default=0, ge=0, le=100_000)
    target: Literal["valid", "invalid"]
    mode: RenderMode = RenderMode.CALLOUT


class EvaluateRequest(StrictModel):
    seed: int = Field(default=0, ge=0, le=100_000)
    kind: Literal["valid", "invalid"] = "invalid"
    mode: RenderMode = RenderMode.CALLOUT
    provider_mode: Literal["replay", "live"] = "replay"


class BenchmarkRequest(StrictModel):
    seeds: list[Annotated[int, Field(ge=0, le=100_000)]] = Field(
        default_factory=lambda: list(range(10)), min_length=1, max_length=50
    )
    mode: RenderMode = RenderMode.CALLOUT
    provider_mode: Literal["replay", "live"] = "replay"


class BlueprintArtifactResponse(StrictModel):
    spec: BlueprintSpec
    oracle: OracleResult
    audit: LayoutAudit
    image_b64: str
    overlay_b64: str


class EvaluateResponse(StrictModel):
    spec: BlueprintSpec
    oracle: OracleResult
    evaluation: CaseEvaluation
    image_b64: str
    overlay_b64: str


def _render_bundle(
    spec: BlueprintSpec, mode: RenderMode
) -> tuple[OracleResult, LayoutAudit, str, str]:
    oracle = verify_blueprint(spec)
    img_bytes, audit = render_blueprint_png_bytes(spec, mode=mode, show_overlay=False)
    ov_bytes, _ = render_blueprint_png_bytes(spec, mode=mode, oracle_res=oracle, show_overlay=True)
    return (
        oracle,
        audit,
        base64.b64encode(img_bytes).decode("ascii"),
        base64.b64encode(ov_bytes).decode("ascii"),
    )


def create_app(
    *,
    cache_path: Path = _DEFAULT_CACHE,
    replay_path: Path = _DEFAULT_REPLAY,
) -> FastAPI:
    load_dotenv()
    app = FastAPI(title="Blueprint Spatial-Constraint Verification", version=__version__)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def _get_provider(provider_mode: Literal["replay", "live"]):
        replay = ReplayVLMProvider(replay_path)
        if provider_mode == "replay":
            return replay
        return ResilientVLMClient(
            primary=GeminiVLMProvider(),
            cache=DiskVLMCache(cache_path),
            replay=replay,
            allow_replay_fallback=False,
        )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.post("/api/generate", response_model=BlueprintArtifactResponse)
    def api_generate(req: GenerateRequest) -> BlueprintArtifactResponse:
        pair = generate_pair(req.seed)
        spec = pair.valid if req.kind == "valid" else pair.invalid
        oracle, audit, img_b64, ov_b64 = _render_bundle(spec, req.mode)
        return BlueprintArtifactResponse(
            spec=spec, oracle=oracle, audit=audit, image_b64=img_b64, overlay_b64=ov_b64
        )

    @app.post("/api/verify", response_model=BlueprintArtifactResponse)
    def api_verify(req: VerifyRequest) -> BlueprintArtifactResponse:
        oracle, audit, img_b64, ov_b64 = _render_bundle(req.spec, req.mode)
        return BlueprintArtifactResponse(
            spec=req.spec, oracle=oracle, audit=audit, image_b64=img_b64, overlay_b64=ov_b64
        )

    @app.post("/api/mutate", response_model=BlueprintArtifactResponse)
    def api_mutate(req: MutateRequest) -> BlueprintArtifactResponse:
        pair = generate_pair(req.seed)
        spec = pair.valid if req.target == "valid" else pair.invalid
        oracle, audit, img_b64, ov_b64 = _render_bundle(spec, req.mode)
        return BlueprintArtifactResponse(
            spec=spec, oracle=oracle, audit=audit, image_b64=img_b64, overlay_b64=ov_b64
        )

    @app.post("/api/evaluate", response_model=EvaluateResponse)
    def api_evaluate(req: EvaluateRequest) -> EvaluateResponse:
        pair = generate_pair(req.seed)
        spec = pair.valid if req.kind == "valid" else pair.invalid
        oracle, _, img_b64, ov_b64 = _render_bundle(spec, req.mode)
        ev = evaluate_blueprint_case(
            spec,
            kind=req.kind,
            mode=req.mode,
            provider=_get_provider(req.provider_mode),
        )
        return EvaluateResponse(
            spec=spec, oracle=oracle, evaluation=ev, image_b64=img_b64, overlay_b64=ov_b64
        )

    @app.post("/api/benchmark/run", response_model=BenchmarkSummary)
    def api_benchmark_run(req: BenchmarkRequest) -> BenchmarkSummary:
        return run_benchmark(
            req.seeds,
            mode=req.mode,
            provider=_get_provider(req.provider_mode),
        )

    return app


app = create_app()
