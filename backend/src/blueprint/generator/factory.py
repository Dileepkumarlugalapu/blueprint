from __future__ import annotations

import random
from typing import Literal

from blueprint.core.contracts import (
    Archetype,
    BlueprintSpec,
    DimensionCallout,
    DoorSwing,
    Obstacle,
    PairedBlueprint,
    Wall,
)
from blueprint.oracle.geometry import verify_blueprint


def pick_archetype(seed: int) -> Archetype:
    archetypes = (
        Archetype.CORRIDOR_PINCH,
        Archetype.DOOR_SWING_BLOCK,
        Archetype.RACK_DETOUR_TRAP,
        Archetype.CHOKE_PILLAR,
    )
    return archetypes[seed % len(archetypes)]


def generate_pair(seed: int) -> PairedBlueprint:
    """Generate a deterministic paired (valid, invalid) BlueprintSpec and verify both via oracle."""
    rng = random.Random(seed)
    arch = pick_archetype(seed)
    width_m = 14.0
    height_m = 9.0
    cart_w = rng.choice([1.2, 1.4])

    if arch is Archetype.CORRIDOR_PINCH:
        valid_gap = round(cart_w + rng.uniform(0.35, 0.55), 2)
        invalid_gap = round(cart_w - rng.uniform(0.25, 0.35), 2)
        rack_w, rack_h, rack_y = 1.4, 2.4, 3.3
        rack_x_valid = round(13.8 - valid_gap - rack_w, 2)
        rack_x_invalid = round(13.8 - invalid_gap - rack_w, 2)
        corridor_x = round(rack_x_valid - rng.uniform(0.30, 0.50), 2)

        start = (1.8, 2.0)
        exit_pt = (1.8, 7.2)
        walls = (
            Wall(wall_id="w1", x1=0.2, y1=4.5, x2=corridor_x, y2=4.5),
            Wall(wall_id="w2", x1=6.0, y1=0.2, x2=6.0, y2=2.6),
        )
        obs_static = (
            Obstacle(obs_id="obs1", x=2.8, y=1.2, w=1.8, h=1.4, label="PACK-A"),
            Obstacle(obs_id="obs2", x=3.4, y=6.2, w=2.2, h=1.3, label="STAGE-B"),
        )
        valid_bp = BlueprintSpec(
            case_id=f"seed_{seed:02d}_valid",
            seed=seed,
            archetype=arch,
            width_m=width_m,
            height_m=height_m,
            cart_width_m=cart_w,
            start=start,
            exit_pt=exit_pt,
            walls=walls,
            obstacles=obs_static
            + (
                Obstacle(
                    obs_id="rack_gate", x=rack_x_valid, y=rack_y, w=rack_w, h=rack_h, label="RACK-G"
                ),
            ),
            callouts=(
                DimensionCallout(
                    x1=rack_x_valid + rack_w,
                    y1=4.5,
                    x2=13.8,
                    y2=4.5,
                    text=f"{valid_gap:.2f}m",
                    offset=0.45,
                ),
            ),
            expected_pass=True,
        )
        invalid_bp = BlueprintSpec(
            case_id=f"seed_{seed:02d}_invalid",
            seed=seed,
            archetype=arch,
            width_m=width_m,
            height_m=height_m,
            cart_width_m=cart_w,
            start=start,
            exit_pt=exit_pt,
            walls=walls,
            obstacles=obs_static
            + (
                Obstacle(
                    obs_id="rack_gate",
                    x=rack_x_invalid,
                    y=rack_y,
                    w=rack_w,
                    h=rack_h,
                    label="RACK-G",
                ),
            ),
            callouts=(
                DimensionCallout(
                    x1=rack_x_invalid + rack_w,
                    y1=4.5,
                    x2=13.8,
                    y2=4.5,
                    text=f"{invalid_gap:.2f}m",
                    offset=0.45,
                ),
            ),
            expected_pass=False,
            violation_note=f"Corridor pinched to {invalid_gap:.2f}m (< {cart_w:.2f}m cart width)",
            violation_zone=((rack_x_invalid + rack_w + 13.8) / 2.0, 4.5, 1.1),
        )

    elif arch is Archetype.DOOR_SWING_BLOCK:
        start = (2.0, 4.3)
        exit_pt = (12.0, 4.3)
        leaf = 1.35
        walls = (
            Wall(wall_id="w_top", x1=7.0, y1=0.2, x2=7.0, y2=3.0),
            Wall(wall_id="w_bot", x1=7.0, y1=5.3, x2=7.0, y2=8.8),
        )
        rack_x = round(7.0 + leaf + (cart_w - 0.35), 2)
        obs = (
            Obstacle(obs_id="obs1", x=2.5, y=1.2, w=2.0, h=1.4, label="ZONE-1"),
            Obstacle(obs_id="obs2", x=rack_x, y=2.6, w=1.5, h=3.2, label="SHELF-2"),
        )
        valid_door = DoorSwing(
            door_id="D1", hinge_x=7.0, hinge_y=3.0, leaf_len=leaf, start_deg=180.0, end_deg=270.0
        )
        invalid_door = DoorSwing(
            door_id="D1", hinge_x=7.0, hinge_y=3.0, leaf_len=leaf, start_deg=0.0, end_deg=90.0
        )
        gap_clear = round(rack_x - 7.0, 2)
        pinched = round(rack_x - (7.0 + leaf), 2)
        valid_bp = BlueprintSpec(
            case_id=f"seed_{seed:02d}_valid",
            seed=seed,
            archetype=arch,
            width_m=width_m,
            height_m=height_m,
            cart_width_m=cart_w,
            start=start,
            exit_pt=exit_pt,
            walls=walls,
            obstacles=obs,
            doors=(valid_door,),
            callouts=(
                DimensionCallout(
                    x1=7.0, y1=5.8, x2=rack_x, y2=5.8, text=f"{gap_clear:.2f}m", offset=0.45
                ),
            ),
            expected_pass=True,
        )
        invalid_bp = BlueprintSpec(
            case_id=f"seed_{seed:02d}_invalid",
            seed=seed,
            archetype=arch,
            width_m=width_m,
            height_m=height_m,
            cart_width_m=cart_w,
            start=start,
            exit_pt=exit_pt,
            walls=walls,
            obstacles=obs,
            doors=(invalid_door,),
            callouts=(
                DimensionCallout(
                    x1=7.0 + leaf, y1=3.8, x2=rack_x, y2=3.8, text=f"{pinched:.2f}m", offset=-0.45
                ),
            ),
            expected_pass=False,
            violation_note=(
                f"Door D1 swing arc reduces clearance to {pinched:.2f}m (< {cart_w:.2f}m cart)"
            ),
            violation_zone=(7.0 + leaf, 3.8, 1.1),
        )

    elif arch is Archetype.RACK_DETOUR_TRAP:
        start = (2.0, 6.2)
        exit_pt = (12.0, 6.2)
        top_gap = round(cart_w - 0.30, 2)
        wall_top_y = round(8.8 - top_gap, 2)
        walls = (Wall(wall_id="w_mid", x1=7.0, y1=2.6, x2=7.0, y2=wall_top_y),)
        obs_base = (
            Obstacle(obs_id="obs_l", x=3.5, y=3.2, w=1.6, h=1.8, label="BIN-A"),
            Obstacle(obs_id="obs_r", x=9.0, y=3.2, w=1.6, h=1.8, label="BIN-B"),
        )
        blocker = Obstacle(obs_id="obs_blk", x=6.3, y=0.5, w=1.4, h=1.8, label="PALLET-X")
        valid_bp = BlueprintSpec(
            case_id=f"seed_{seed:02d}_valid",
            seed=seed,
            archetype=arch,
            width_m=width_m,
            height_m=height_m,
            cart_width_m=cart_w,
            start=start,
            exit_pt=exit_pt,
            walls=walls,
            obstacles=obs_base,
            callouts=(
                DimensionCallout(
                    x1=7.0, y1=wall_top_y, x2=7.0, y2=8.8, text=f"{top_gap:.2f}m", offset=0.45
                ),
                DimensionCallout(x1=7.0, y1=0.2, x2=7.0, y2=2.6, text="2.40m", offset=0.45),
            ),
            expected_pass=True,
        )
        invalid_bp = BlueprintSpec(
            case_id=f"seed_{seed:02d}_invalid",
            seed=seed,
            archetype=arch,
            width_m=width_m,
            height_m=height_m,
            cart_width_m=cart_w,
            start=start,
            exit_pt=exit_pt,
            walls=walls,
            obstacles=obs_base + (blocker,),
            callouts=(
                DimensionCallout(
                    x1=7.0, y1=wall_top_y, x2=7.0, y2=8.8, text=f"{top_gap:.2f}m", offset=0.45
                ),
            ),
            expected_pass=False,
            violation_note=(
                f"Bottom detour blocked by PALLET-X; top gap is only "
                f"{top_gap:.2f}m (< {cart_w:.2f}m)"
            ),
            violation_zone=(7.0, 1.4, 1.2),
        )

    else:  # CHOKE_PILLAR
        start = (1.8, 4.5)
        exit_pt = (12.2, 4.5)
        top_y = round(4.5 - (cart_w + 0.55) - 0.5, 2)
        bot_y = round(4.5 + (cart_w + 0.55) + 0.5, 2)
        walls = (
            Wall(wall_id="w_top", x1=6.8, y1=0.2, x2=6.8, y2=top_y),
            Wall(wall_id="w_bot", x1=6.8, y1=bot_y, x2=6.8, y2=8.8),
        )
        p_valid = Obstacle(obs_id="pil_mid", x=6.3, y=4.0, w=1.0, h=1.0, label="PILLAR-M")
        p_shifted = Obstacle(
            obs_id="pil_mid",
            x=6.3,
            y=round(top_y + (cart_w - 0.30), 2),
            w=1.0,
            h=1.0,
            label="PILLAR-M",
        )
        extra_y = round(p_shifted.y + 1.0 + (cart_w - 0.35), 2)
        extra_h = round(max(1.0, bot_y - extra_y + 0.1), 2)
        p_extra = Obstacle(obs_id="eq_block", x=6.3, y=extra_y, w=1.0, h=extra_h, label="GEN-2")

        valid_gap = round(4.0 - top_y, 2)
        pinch_gap = round(p_shifted.y - top_y, 2)
        valid_bp = BlueprintSpec(
            case_id=f"seed_{seed:02d}_valid",
            seed=seed,
            archetype=arch,
            width_m=width_m,
            height_m=height_m,
            cart_width_m=cart_w,
            start=start,
            exit_pt=exit_pt,
            walls=walls,
            obstacles=(p_valid,),
            callouts=(
                DimensionCallout(
                    x1=6.8, y1=top_y, x2=6.8, y2=4.0, text=f"{valid_gap:.2f}m", offset=0.55
                ),
            ),
            expected_pass=True,
        )
        invalid_bp = BlueprintSpec(
            case_id=f"seed_{seed:02d}_invalid",
            seed=seed,
            archetype=arch,
            width_m=width_m,
            height_m=height_m,
            cart_width_m=cart_w,
            start=start,
            exit_pt=exit_pt,
            walls=walls,
            obstacles=(p_shifted, p_extra),
            callouts=(
                DimensionCallout(
                    x1=6.8, y1=top_y, x2=6.8, y2=p_shifted.y, text=f"{pinch_gap:.2f}m", offset=0.55
                ),
            ),
            expected_pass=False,
            violation_note=f"Lower gap pinched to {pinch_gap:.2f}m and upper gap blocked by GEN-2",
            violation_zone=(6.8, (top_y + p_shifted.y) / 2.0, 1.1),
        )

    rv = verify_blueprint(valid_bp)
    ri = verify_blueprint(invalid_bp)
    if not rv.passed:
        raise RuntimeError(f"Seed {seed} ({arch}) valid blueprint failed oracle: {rv.reason}")
    if ri.passed:
        raise RuntimeError(f"Seed {seed} ({arch}) invalid blueprint unexpectedly passed oracle")

    return PairedBlueprint(seed=seed, archetype=arch, valid=valid_bp, invalid=invalid_bp)


def permute_layout(
    spec: BlueprintSpec,
    mode: Literal["mirror_x", "rotate_180"] = "mirror_x",
) -> BlueprintSpec:
    """Apply an exact isometric layout transformation preserving all clearance semantics."""
    W, H = spec.width_m, spec.height_m

    def tx_pt(x: float, y: float) -> tuple[float, float]:
        if mode == "mirror_x":
            return (round(W - x, 4), y)
        return (round(W - x, 4), round(H - y, 4))

    walls = tuple(
        Wall(
            wall_id=w.wall_id,
            x1=tx_pt(w.x1, w.y1)[0],
            y1=tx_pt(w.x1, w.y1)[1],
            x2=tx_pt(w.x2, w.y2)[0],
            y2=tx_pt(w.x2, w.y2)[1],
            thickness=w.thickness,
        )
        for w in spec.walls
    )
    obstacles = tuple(
        Obstacle(
            obs_id=o.obs_id,
            x=round(W - (o.x + o.w), 4),
            y=o.y if mode == "mirror_x" else round(H - (o.y + o.h), 4),
            w=o.w,
            h=o.h,
            label=o.label,
        )
        for o in spec.obstacles
    )
    doors = tuple(
        DoorSwing(
            door_id=d.door_id,
            hinge_x=tx_pt(d.hinge_x, d.hinge_y)[0],
            hinge_y=tx_pt(d.hinge_x, d.hinge_y)[1],
            leaf_len=d.leaf_len,
            start_deg=(180.0 - d.end_deg) if mode == "mirror_x" else (d.start_deg + 180.0),
            end_deg=(180.0 - d.start_deg) if mode == "mirror_x" else (d.end_deg + 180.0),
        )
        for d in spec.doors
    )
    callouts = tuple(
        DimensionCallout(
            x1=tx_pt(c.x1, c.y1)[0],
            y1=tx_pt(c.x1, c.y1)[1],
            x2=tx_pt(c.x2, c.y2)[0],
            y2=tx_pt(c.x2, c.y2)[1],
            text=c.text,
            offset=-c.offset if mode == "mirror_x" else c.offset,
        )
        for c in spec.callouts
    )
    vz = (
        (
            tx_pt(spec.violation_zone[0], spec.violation_zone[1])[0],
            tx_pt(spec.violation_zone[0], spec.violation_zone[1])[1],
            spec.violation_zone[2],
        )
        if spec.violation_zone is not None
        else None
    )
    return BlueprintSpec(
        case_id=f"{spec.case_id}_{mode}",
        seed=spec.seed,
        archetype=spec.archetype,
        width_m=W,
        height_m=H,
        cart_width_m=spec.cart_width_m,
        start=tx_pt(*spec.start),
        exit_pt=tx_pt(*spec.exit_pt),
        walls=walls,
        obstacles=obstacles,
        doors=doors,
        callouts=callouts,
        expected_pass=spec.expected_pass,
        violation_note=spec.violation_note,
        violation_zone=vz,
    )
