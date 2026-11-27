from __future__ import annotations

import random

from fastapi.testclient import TestClient

from blueprint.api.app import create_app
from blueprint.showcase_3d.oracle import Box3D, Scene3D, verify_scene_3d


def _scene_with_beam_z(
    z_min: float,
    *,
    robot_height: float = 1.80,
    beam_w: float = 0.60,
    beam_x: float = 4.80,
    extra_boxes: tuple[Box3D, ...] = (),
    start: tuple[float, float] = (1.2, 2.2),
    exit_pt: tuple[float, float] = (8.8, 2.2),
) -> Scene3D:
    boxes = (
        Box3D("r1", 2.0, 0.2, 6.0, 0.8, 0.0, 2.6, "R1", is_overhead=False),
        Box3D("r2", 2.0, 3.4, 6.0, 0.8, 0.0, 2.6, "R2", is_overhead=False),
        Box3D("beam", beam_x, 0.2, beam_w, 4.0, z_min, z_min + 0.35, "BEAM", is_overhead=True),
    ) + extra_boxes
    return Scene3D(
        case_id=f"boundary_{z_min:.3f}",
        seed=0,
        room_w=10.0,
        room_d=4.4,
        room_h=3.2,
        robot_width=1.20,
        robot_height=robot_height,
        start=start,
        exit_pt=exit_pt,
        boxes=boxes,
        expected_2d_pass=True,
        expected_3d_pass=(z_min >= robot_height - 1e-6),
    )


def test_3d_exact_touching_and_1cm_penetration_boundaries() -> None:
    res_touch = verify_scene_3d(_scene_with_beam_z(1.80))
    assert res_touch.floor_2d_passed is True
    assert res_touch.volumetric_3d_passed is True
    assert res_touch.vertical_penetration_m == 0.0

    res_clear = verify_scene_3d(_scene_with_beam_z(1.81))
    assert res_clear.volumetric_3d_passed is True

    res_1cm = verify_scene_3d(_scene_with_beam_z(1.79))
    assert res_1cm.floor_2d_passed is True
    assert res_1cm.volumetric_3d_passed is False
    assert res_1cm.vertical_penetration_m == 0.01

    res_flag = verify_scene_3d(_scene_with_beam_z(1.45))
    assert res_flag.floor_2d_passed is True
    assert res_flag.volumetric_3d_passed is False
    assert res_flag.vertical_penetration_m == 0.35


def test_3d_floor_collision_blocks_both_2d_and_3d() -> None:
    blocker = Box3D("floor_crate", 4.5, 1.0, 0.8, 2.4, 0.0, 1.0, "CRATE", is_overhead=False)
    res = verify_scene_3d(_scene_with_beam_z(2.20, extra_boxes=(blocker,)))
    assert res.floor_2d_passed is False
    assert res.volumetric_3d_passed is False


def test_3d_positive_clearance_above_robot_passes_both() -> None:
    res = verify_scene_3d(_scene_with_beam_z(2.20))
    assert res.floor_2d_passed is True
    assert res.volumetric_3d_passed is True
    assert res.vertical_penetration_m == 0.0
    assert res.min_vertical_clearance_m == 0.40


def test_3d_continuous_swept_movement_no_sampling_gap() -> None:
    res = verify_scene_3d(_scene_with_beam_z(1.50, beam_w=0.04, beam_x=4.83))
    assert res.floor_2d_passed is True
    assert res.volumetric_3d_passed is False
    assert res.vertical_penetration_m == 0.30


def test_3d_invalid_geometry_start_out_of_bounds_fails_gracefully() -> None:
    res = verify_scene_3d(_scene_with_beam_z(2.20, start=(-0.5, 2.2)))
    assert res.floor_2d_passed is False
    assert res.volumetric_3d_passed is False


def test_3d_randomized_property_invariants() -> None:
    rng = random.Random(42)
    for _ in range(25):
        robot_h = round(rng.uniform(1.20, 2.20), 2)
        beam_z = round(rng.uniform(0.80, 2.60), 2)
        res = verify_scene_3d(_scene_with_beam_z(beam_z, robot_height=robot_h))
        assert res.floor_2d_passed is True
        assert res.volumetric_3d_passed is (beam_z >= robot_h - 1e-6)
        assert res.vertical_penetration_m == round(max(0.0, robot_h - beam_z), 3)


def test_showcase3d_endpoint_detect_explain_repair_verify() -> None:
    client = TestClient(create_app())

    # 1. Detect 2D false-safe contradiction on seed=0 invalid (beam 1.45m vs 1.80m robot)
    r1 = client.post(
        "/api/showcase3d/evaluate",
        json={"seed": 0, "kind": "invalid", "condition": "C_2d_only", "provider_mode": "replay"},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["oracle"]["floor_2d_passed"] is True
    assert d1["oracle"]["volumetric_3d_passed"] is False
    assert d1["oracle"]["vertical_penetration_m"] == 0.35
    assert d1["evaluation"]["verdict"] == "PASS"
    assert d1["evaluation"]["source"] == "replay"
    assert len(d1["image_2d_b64"]) > 100
    assert len(d1["image_3d_dual_b64"]) > 100

    # 2. Repair: raise beam to 2.15m and verify PASS
    r2 = client.post(
        "/api/showcase3d/evaluate",
        json={
            "seed": 0,
            "kind": "invalid",
            "condition": "A_labeled_3d",
            "provider_mode": "replay",
            "beam_z_min_m": 2.15,
        },
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["beam_z_min_m"] == 2.15
    assert d2["oracle"]["floor_2d_passed"] is True
    assert d2["oracle"]["volumetric_3d_passed"] is True
    assert d2["oracle"]["vertical_penetration_m"] == 0.0
    assert d2["evaluation"]["verdict"] == "PASS"


def test_showcase3d_endpoint_invalid_inputs_rejected() -> None:
    client = TestClient(create_app())
    assert (
        client.post(
            "/api/showcase3d/evaluate",
            json={"seed": -1, "kind": "invalid", "condition": "C_2d_only"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/showcase3d/evaluate",
            json={"seed": 0, "kind": "invalid", "beam_z_min_m": 0.10},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/showcase3d/evaluate",
            json={"seed": 0, "kind": "invalid", "condition": "UNKNOWN"},
        ).status_code
        == 422
    )
