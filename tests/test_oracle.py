from blueprint.core.contracts import Archetype, BlueprintSpec, DoorSwing, Obstacle, Wall
from blueprint.oracle.geometry import validate_continuous_route, verify_blueprint


def test_exact_width_corridor_and_two_cm_pinch() -> None:
    bp_pass = BlueprintSpec(
        case_id="exact_pass",
        seed=0,
        archetype=Archetype.CORRIDOR_PINCH,
        width_m=10.0,
        height_m=7.0,
        cart_width_m=1.20,
        start=(2.0, 3.6),
        exit_pt=(8.0, 3.6),
        walls=(
            Wall(wall_id="wt", x1=5.0, y1=0.2, x2=5.0, y2=2.9),
            Wall(wall_id="wb", x1=5.0, y1=4.45, x2=5.0, y2=6.8),
        ),
        expected_pass=True,
    )
    res_pass = verify_blueprint(bp_pass)
    assert res_pass.passed is True
    assert res_pass.swept_collision_area <= 1e-4

    bp_fail = bp_pass.model_copy(
        update={
            "case_id": "exact_fail",
            "walls": (
                Wall(wall_id="wt", x1=5.0, y1=0.2, x2=5.0, y2=2.9),
                Wall(wall_id="wb", x1=5.0, y1=4.28, x2=5.0, y2=6.8),
            ),
            "expected_pass": False,
        }
    )
    assert verify_blueprint(bp_fail).passed is False


def test_door_swing_arc_blocks_corridor() -> None:
    walls = (
        Wall(wall_id="w1", x1=0.2, y1=1.9, x2=9.8, y2=1.9),
        Wall(wall_id="w2", x1=0.2, y1=4.3, x2=9.8, y2=4.3),
    )
    bp_open = BlueprintSpec(
        case_id="door_open",
        seed=0,
        archetype=Archetype.DOOR_SWING_BLOCK,
        width_m=10.0,
        height_m=6.0,
        cart_width_m=1.20,
        start=(1.5, 3.1),
        exit_pt=(8.5, 3.1),
        walls=walls,
        expected_pass=True,
    )
    assert verify_blueprint(bp_open).passed is True

    bp_blocked = bp_open.model_copy(
        update={
            "case_id": "door_blocked",
            "doors": (
                DoorSwing(
                    door_id="D1",
                    hinge_x=5.0,
                    hinge_y=2.0,
                    leaf_len=1.25,
                    start_deg=0.0,
                    end_deg=90.0,
                ),
            ),
            "expected_pass": False,
        }
    )
    assert verify_blueprint(bp_blocked).passed is False


def test_touching_obstacles_and_diagonal_corner_pinch_fail() -> None:
    bp_touch = BlueprintSpec(
        case_id="touching",
        seed=0,
        archetype=Archetype.CHOKE_PILLAR,
        width_m=10.0,
        height_m=6.0,
        cart_width_m=1.20,
        start=(1.5, 3.0),
        exit_pt=(8.5, 3.0),
        obstacles=(
            Obstacle(obs_id="o1", x=4.5, y=0.2, w=1.0, h=2.8, label="O1"),
            Obstacle(obs_id="o2", x=4.5, y=3.0, w=1.0, h=2.8, label="O2"),
        ),
        expected_pass=False,
    )
    assert verify_blueprint(bp_touch).passed is False

    # Diagonal corner touch at (5.0, 3.0) with no orthogonal gap
    bp_diag = bp_touch.model_copy(
        update={
            "case_id": "diag",
            "obstacles": (
                Obstacle(obs_id="o1", x=4.0, y=0.2, w=1.0, h=2.8, label="O1"),
                Obstacle(obs_id="o2", x=5.0, y=3.0, w=1.0, h=2.8, label="O2"),
            ),
        }
    )
    assert verify_blueprint(bp_diag).passed is False


def test_continuous_route_validator_rejects_grazing_or_cutting_path() -> None:
    bp = BlueprintSpec(
        case_id="route_check",
        seed=0,
        archetype=Archetype.CORRIDOR_PINCH,
        width_m=10.0,
        height_m=6.0,
        cart_width_m=1.20,
        start=(1.5, 3.0),
        exit_pt=(8.5, 3.0),
        obstacles=(Obstacle(obs_id="mid", x=4.5, y=2.2, w=1.0, h=1.6, label="MID"),),
        expected_pass=True,
    )
    # Straight line cuts straight through MID obstacle
    ok, area, _, _ = validate_continuous_route(bp, ((1.5, 3.0), (8.5, 3.0)))
    assert ok is False
    assert area > 0.1


def test_start_inside_obstacle_and_rounding_overlap_fail_closed() -> None:
    bp = BlueprintSpec(
        case_id="start_blocked",
        seed=0,
        archetype=Archetype.CORRIDOR_PINCH,
        width_m=10.0,
        height_m=6.0,
        cart_width_m=1.20,
        start=(0.3, 0.3),
        exit_pt=(8.5, 3.0),
        expected_pass=False,
    )
    assert verify_blueprint(bp).passed is False

    # WP01-R01 regression: start=(3.56, 3.0) overlaps o1 (ends at 2.98) by 2cm,
    # even though rounding to 0.10m grid cell (3.60) would look clear.
    bp_round = BlueprintSpec(
        case_id="start_round_overlap",
        seed=0,
        archetype=Archetype.CORRIDOR_PINCH,
        width_m=10.0,
        height_m=6.0,
        cart_width_m=1.20,
        start=(3.56, 3.0),
        exit_pt=(8.5, 3.0),
        obstacles=(Obstacle(obs_id="o1", x=2.0, y=1.0, w=0.98, h=4.0, label="O1"),),
        expected_pass=False,
    )
    assert verify_blueprint(bp_round).passed is False


def test_start_equals_exit_with_clearance_passes() -> None:
    bp_same = BlueprintSpec(
        case_id="same_pt",
        seed=0,
        archetype=Archetype.CORRIDOR_PINCH,
        width_m=10.0,
        height_m=6.0,
        cart_width_m=1.20,
        start=(5.0, 3.0),
        exit_pt=(5.0, 3.0),
        expected_pass=True,
    )
    res = verify_blueprint(bp_same)
    assert res.passed is True
    assert res.swept_collision_area == 0.0
