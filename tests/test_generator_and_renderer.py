import hashlib

import pytest

from blueprint.core.contracts import Archetype, RenderMode
from blueprint.generator.factory import generate_pair, permute_layout
from blueprint.oracle.geometry import verify_blueprint
from blueprint.renderer.svg import render_blueprint_png_bytes, render_blueprint_svg


def test_generation_and_rendering_are_deterministic() -> None:
    p1 = generate_pair(7)
    p2 = generate_pair(7)
    assert p1 == p2

    b1, a1 = render_blueprint_png_bytes(p1.valid, mode=RenderMode.CALLOUT)
    b2, a2 = render_blueprint_png_bytes(p2.valid, mode=RenderMode.CALLOUT)
    assert a1.passed and a2.passed
    assert hashlib.sha256(b1).hexdigest() == hashlib.sha256(b2).hexdigest()


def test_fifty_seed_cold_batch_oracle_and_layout_audit() -> None:
    seen_archetypes: set[Archetype] = set()
    for seed in range(50):
        pair = generate_pair(seed)
        seen_archetypes.add(pair.archetype)

        rv = verify_blueprint(pair.valid)
        ri = verify_blueprint(pair.invalid)
        assert rv.passed is True
        assert rv.swept_collision_area <= 1e-4
        assert ri.passed is False

        _, audit_v = render_blueprint_svg(
            pair.valid, mode=RenderMode.CALLOUT, oracle_res=rv, show_overlay=True
        )
        _, audit_i = render_blueprint_svg(
            pair.invalid, mode=RenderMode.CALLOUT, oracle_res=ri, show_overlay=True
        )
        assert audit_v.passed is True
        assert audit_i.passed is True

    assert seen_archetypes == set(Archetype)


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
@pytest.mark.parametrize("mode", ["mirror_x", "rotate_180"])
def test_layout_permutation_preserves_oracle_verdict(seed: int, mode: str) -> None:
    pair = generate_pair(seed)
    perm_v = permute_layout(pair.valid, mode=mode)  # type: ignore[arg-type]
    perm_i = permute_layout(pair.invalid, mode=mode)  # type: ignore[arg-type]

    assert verify_blueprint(perm_v).passed is True
    assert verify_blueprint(perm_i).passed is False


def test_grid_only_mode_omits_callouts_and_differs_from_callout_mode() -> None:
    pair = generate_pair(0)
    svg_callout, _ = render_blueprint_svg(pair.invalid, mode=RenderMode.CALLOUT)
    svg_grid, _ = render_blueprint_svg(pair.invalid, mode=RenderMode.GRID_ONLY)

    assert "Callouts: ON" in svg_callout
    assert "Callouts: ON" not in svg_grid
    assert pair.invalid.callouts[0].text in svg_callout
    assert pair.invalid.callouts[0].text not in svg_grid

    b_callout, _ = render_blueprint_png_bytes(pair.invalid, mode=RenderMode.CALLOUT)
    b_grid, _ = render_blueprint_png_bytes(pair.invalid, mode=RenderMode.GRID_ONLY)
    assert b_callout != b_grid


def test_layout_audit_detects_callout_overlapping_obstacle() -> None:
    from blueprint.core.contracts import BlueprintSpec, DimensionCallout, Obstacle

    bp = BlueprintSpec(
        case_id="callout_on_obs",
        seed=0,
        archetype=Archetype.CORRIDOR_PINCH,
        width_m=10.0,
        height_m=6.0,
        cart_width_m=1.20,
        start=(1.5, 3.0),
        exit_pt=(8.5, 3.0),
        obstacles=(Obstacle(obs_id="o1", x=4.0, y=2.0, w=2.0, h=2.0, label="O1"),),
        callouts=(DimensionCallout(x1=4.0, y1=3.0, x2=6.0, y2=3.0, text="2.00m", offset=0.0),),
        expected_pass=True,
    )
    _, audit = render_blueprint_svg(bp, mode=RenderMode.CALLOUT)
    assert audit.passed is False
    assert audit.callout_overlaps >= 1
