from __future__ import annotations

import random

from blueprint.showcase_3d.oracle import Box3D, Scene3D, verify_scene_3d


def with_beam_z_min(scene: Scene3D, beam_z_min_m: float) -> Scene3D:
    """Return a copy of `scene` with overhead beam(s) moved to `beam_z_min_m`."""
    new_boxes: list[Box3D] = []
    for b in scene.boxes:
        if b.is_overhead:
            thickness = b.z_max - b.z_min
            new_boxes.append(
                Box3D(
                    obs_id=b.obs_id,
                    x=b.x,
                    y=b.y,
                    w=b.w,
                    d=b.d,
                    z_min=beam_z_min_m,
                    z_max=round(beam_z_min_m + thickness, 3),
                    label=f"BEAM ({beam_z_min_m:.2f}m)",
                    is_overhead=True,
                )
            )
        else:
            new_boxes.append(b)

    expected_3d = beam_z_min_m >= scene.robot_height - 1e-6
    return Scene3D(
        case_id=f"{scene.case_id}_z{beam_z_min_m:.2f}",
        seed=scene.seed,
        room_w=scene.room_w,
        room_d=scene.room_d,
        room_h=scene.room_h,
        robot_width=scene.robot_width,
        robot_height=scene.robot_height,
        start=scene.start,
        exit_pt=scene.exit_pt,
        boxes=tuple(new_boxes),
        expected_2d_pass=scene.expected_2d_pass,
        expected_3d_pass=expected_3d,
        note=f"Overhead beam at {beam_z_min_m:.2f}m vs {scene.robot_height:.2f}m robot",
    )


def generate_3d_pair(seed: int) -> tuple[Scene3D, Scene3D]:
    """
    Generate paired (valid_3d, invalid_3d) warehouse corridor scenes.
    Both have 100% clear 2.40m+ floor corridors (2D PASS).
    Invalid has an overhead beam/gantry with z_min < robot_height (3D FAIL).
    """
    rng = random.Random(seed)
    room_w = 10.0
    room_d = 4.4
    room_h = 3.2
    robot_w = 1.20
    robot_h = 1.80

    # Side racks leave a clear 2.40m central aisle (y in [1.0, 3.4])
    racks = (
        Box3D("rack_left", 2.0, 0.2, 6.0, 0.8, 0.0, 2.6, "RACK-L", is_overhead=False),
        Box3D("rack_right", 2.0, 3.4, 6.0, 0.8, 0.0, 2.6, "RACK-R", is_overhead=False),
    )

    beam_x = round(rng.uniform(4.2, 5.8), 2)
    beam_w = 0.60
    if seed == 0:
        bad_z = 1.45
        good_z = 2.15
    else:
        bad_z = round(rng.uniform(1.30, 1.60), 2)
        good_z = round(rng.uniform(2.05, 2.35), 2)

    valid_beam = Box3D(
        "beam_1",
        beam_x,
        0.2,
        beam_w,
        4.0,
        good_z,
        good_z + 0.35,
        f"BEAM ({good_z:.2f}m)",
        is_overhead=True,
    )
    invalid_beam = Box3D(
        "beam_1",
        beam_x,
        0.2,
        beam_w,
        4.0,
        bad_z,
        bad_z + 0.35,
        f"BEAM ({bad_z:.2f}m)",
        is_overhead=True,
    )

    valid_scene = Scene3D(
        case_id=f"3d_seed_{seed:02d}_valid",
        seed=seed,
        room_w=room_w,
        room_d=room_d,
        room_h=room_h,
        robot_width=robot_w,
        robot_height=robot_h,
        start=(1.2, 2.2),
        exit_pt=(8.8, 2.2),
        boxes=racks + (valid_beam,),
        expected_2d_pass=True,
        expected_3d_pass=True,
        note=f"Overhead beam at {good_z:.2f}m clears {robot_h:.2f}m robot",
    )
    invalid_scene = Scene3D(
        case_id=f"3d_seed_{seed:02d}_invalid",
        seed=seed,
        room_w=room_w,
        room_d=room_d,
        room_h=room_h,
        robot_width=robot_w,
        robot_height=robot_h,
        start=(1.2, 2.2),
        exit_pt=(8.8, 2.2),
        boxes=racks + (invalid_beam,),
        expected_2d_pass=True,
        expected_3d_pass=False,
        note=(
            f"Overhead beam at {bad_z:.2f}m blocks {robot_h:.2f}m robot "
            f"({robot_h - bad_z:.2f}m collision)"
        ),
    )

    rv = verify_scene_3d(valid_scene)
    ri = verify_scene_3d(invalid_scene)
    assert rv.floor_2d_passed and rv.volumetric_3d_passed
    assert ri.floor_2d_passed and not ri.volumetric_3d_passed
    return valid_scene, invalid_scene
