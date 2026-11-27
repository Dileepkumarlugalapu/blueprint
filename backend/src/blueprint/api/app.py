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
from blueprint.showcase_3d import (
    evaluate_showcase_3d,
    generate_3d_pair,
    render_scene_3d_png_bytes,
    verify_scene_3d,
    with_beam_z_min,
)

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


class Showcase3DRequest(StrictModel):
    seed: int = Field(default=0, ge=0, le=4)
    kind: Literal["valid", "invalid"] = "invalid"
    condition: Literal["A_labeled_3d", "B_unlabeled_3d", "C_2d_only"] = "C_2d_only"
    provider_mode: Literal["replay", "live"] = "replay"
    beam_z_min_m: float | None = Field(default=None, ge=0.5, le=2.8)


class Showcase3DEvalResult(StrictModel):
    verdict: str
    reason: str
    source: Literal["replay", "live", "error"]
    condition: str


class Showcase3DOracleOut(StrictModel):
    floor_2d_passed: bool
    volumetric_3d_passed: bool
    vertical_penetration_m: float
    min_vertical_clearance_m: float
    colliding_ids: tuple[str, ...]
    reason: str
    model_scope: str


class Showcase3DResponse(StrictModel):
    case_id: str
    seed: int
    robot_width_m: float
    robot_height_m: float
    aisle_width_m: float
    beam_z_min_m: float
    oracle: Showcase3DOracleOut
    evaluation: Showcase3DEvalResult
    image_2d_b64: str
    image_3d_dual_b64: str
    image_vlm_input_b64: str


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

    @app.post("/api/showcase3d/evaluate", response_model=Showcase3DResponse)
    def api_showcase3d_evaluate(req: Showcase3DRequest) -> Showcase3DResponse:
        valid_s, invalid_s = generate_3d_pair(req.seed)
        base_scene = valid_s if req.kind == "valid" else invalid_s
        scene = (
            with_beam_z_min(base_scene, req.beam_z_min_m)
            if req.beam_z_min_m is not None
            else base_scene
        )
        oracle_3d = verify_scene_3d(scene)

        beam_z = next((b.z_min for b in scene.boxes if b.is_overhead), scene.room_h)
        valid_beam_z = next((b.z_min for b in valid_s.boxes if b.is_overhead), valid_s.room_h)
        invalid_beam_z = next((b.z_min for b in invalid_s.boxes if b.is_overhead), invalid_s.room_h)

        img_2d = render_scene_3d_png_bytes(scene, oracle_3d, top_down_2d=True)
        img_dual = render_scene_3d_png_bytes(scene, oracle_3d, perspective_only=False)
        if req.condition == "C_2d_only":
            img_vlm = img_2d
        elif req.condition == "B_unlabeled_3d":
            img_vlm = render_scene_3d_png_bytes(
                scene, oracle_3d, perspective_only=True, show_labels=False
            )
        else:
            img_vlm = render_scene_3d_png_bytes(
                scene, oracle_3d, perspective_only=True, show_labels=True
            )

        ev = evaluate_showcase_3d(
            seed=req.seed,
            kind=req.kind,
            condition=req.condition,
            provider_mode=req.provider_mode,
            png_bytes=img_vlm,
            matches_valid_replay=abs(beam_z - valid_beam_z) < 1e-6,
            matches_invalid_replay=abs(beam_z - invalid_beam_z) < 1e-6,
        )

        return Showcase3DResponse(
            case_id=scene.case_id,
            seed=scene.seed,
            robot_width_m=scene.robot_width,
            robot_height_m=scene.robot_height,
            aisle_width_m=2.40,
            beam_z_min_m=beam_z,
            oracle=Showcase3DOracleOut(
                floor_2d_passed=oracle_3d.floor_2d_passed,
                volumetric_3d_passed=oracle_3d.volumetric_3d_passed,
                vertical_penetration_m=oracle_3d.vertical_penetration_m,
                min_vertical_clearance_m=oracle_3d.min_vertical_clearance_m,
                colliding_ids=oracle_3d.colliding_ids,
                reason=oracle_3d.reason,
                model_scope=(
                    "Bounded 3D model: planar robot, fixed orientation, circular swept "
                    "footprint, vertical profile [0, robot_height), axis-aligned obstacles."
                ),
            ),
            evaluation=Showcase3DEvalResult(
                verdict=ev.verdict,
                reason=ev.reason,
                source=ev.source,
                condition=ev.condition,
            ),
            image_2d_b64=base64.b64encode(img_2d).decode("ascii"),
            image_3d_dual_b64=base64.b64encode(img_dual).decode("ascii"),
            image_vlm_input_b64=base64.b64encode(img_vlm).decode("ascii"),
        )

    return app


app = create_app()
