import pytest
from pydantic import ValidationError

from blueprint.core.contracts import Archetype, BlueprintSpec, Obstacle, Wall


def test_contracts_are_frozen_and_forbid_extra_fields() -> None:
    obs = Obstacle(obs_id="o1", x=1.0, y=1.0, w=2.0, h=1.0, label="RACK")
    with pytest.raises(ValidationError):
        obs.x = 2.0  # type: ignore[misc]
    with pytest.raises(ValidationError):
        Wall(wall_id="w1", x1=0.0, y1=1.0, x2=2.0, y2=1.0, unknown=123)  # type: ignore[call-arg]


def test_blueprint_spec_rejects_invalid_dimensions() -> None:
    with pytest.raises(ValidationError):
        BlueprintSpec(
            case_id="bad",
            seed=0,
            archetype=Archetype.CORRIDOR_PINCH,
            width_m=1.0,
            height_m=5.0,
            cart_width_m=1.2,
            start=(1.0, 1.0),
            exit_pt=(2.0, 2.0),
            expected_pass=True,
        )
