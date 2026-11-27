from __future__ import annotations

import json
from pathlib import Path

from blueprint.core.contracts import RenderMode
from blueprint.evaluator import REACH_PROMPT, ReplayVLMProvider, evaluate_blueprint_case
from blueprint.generator import generate_pair
from blueprint.oracle import verify_blueprint
from blueprint.renderer import write_blueprint_png

OUT_DIR = Path("data/dataset")
REPLAY_PATH = Path("data/demo_bundle/replay_index.json")


def export_dataset(seeds: list[int] | None = None) -> Path:
    seeds = list(range(10)) if seeds is None else seeds
    images_dir = OUT_DIR / "images"
    traces_dir = OUT_DIR / "traces"
    images_dir.mkdir(parents=True, exist_ok=True)
    traces_dir.mkdir(parents=True, exist_ok=True)

    replay = ReplayVLMProvider(REPLAY_PATH)
    entries: list[dict] = []

    for seed in seeds:
        pair = generate_pair(seed)
        for variant, spec in (("valid", pair.valid), ("invalid", pair.invalid)):
            oracle = verify_blueprint(spec)
            img_rel = f"images/{spec.case_id}.png"
            ov_rel = f"images/{spec.case_id}_verified.png"
            trace_rel = f"traces/{spec.case_id}.json"

            write_blueprint_png(spec, OUT_DIR / img_rel, mode=RenderMode.CALLOUT)
            write_blueprint_png(
                spec,
                OUT_DIR / ov_rel,
                mode=RenderMode.CALLOUT,
                oracle_res=oracle,
                show_overlay=True,
            )

            trace_payload = {
                "case_id": spec.case_id,
                "spec": spec.model_dump(mode="json"),
                "oracle": oracle.model_dump(mode="json"),
            }
            (OUT_DIR / trace_rel).write_text(json.dumps(trace_payload, indent=2), encoding="utf-8")

            ev = evaluate_blueprint_case(
                spec, kind=variant, mode=RenderMode.CALLOUT, provider=replay
            )
            entries.append(
                {
                    "dataset_version": "1.0",
                    "case_id": spec.case_id,
                    "task_family": "2d_clearance",
                    "variant": variant,
                    "image": img_rel,
                    "verified_overlay": ov_rel,
                    "question": REACH_PROMPT,
                    "ground_truth": {
                        "answer": oracle.passed,
                        "reason": "clear" if oracle.passed else "continuous_clearance_violation",
                        "detail": oracle.reason if oracle.passed else spec.violation_note,
                    },
                    "oracle": {
                        "engine": "continuous_swept_capsule",
                        "verified": True,
                        "min_obstacle_clearance_m": oracle.min_obstacle_clearance_m,
                        "swept_collision_area": oracle.swept_collision_area,
                        "trace": trace_rel,
                    },
                    "generation": {
                        "seed": seed,
                        "archetype": spec.archetype.value,
                        "cart_width_m": spec.cart_width_m,
                    },
                    "evaluation": {
                        "model": "gemini-3.1-flash-lite",
                        "source": ev.source,
                        "raw_response": ev.reach_raw,
                        "normalized_answer": ev.vlm_verdict,
                        "ocr_ok": ev.ocr_ok,
                        "correct": ev.vlm_ok,
                        "failure_class": ev.failure_class.value,
                    },
                }
            )

    manifest_path = OUT_DIR / "blueprint_v1.json"
    manifest_path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return manifest_path


if __name__ == "__main__":
    path = export_dataset()
    print(f"Exported verifiable dataset to {path}")
