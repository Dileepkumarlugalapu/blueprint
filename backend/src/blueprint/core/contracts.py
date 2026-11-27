from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Archetype(StrEnum):
    CORRIDOR_PINCH = "corridor_pinch"
    DOOR_SWING_BLOCK = "door_swing_block"
    RACK_DETOUR_TRAP = "rack_detour_trap"
    CHOKE_PILLAR = "choke_pillar"


class RenderMode(StrEnum):
    CALLOUT = "callout"
    GRID_ONLY = "grid_only"


class Wall(StrictModel):
    wall_id: str
    x1: float
    y1: float
    x2: float
    y2: float
    thickness: float = Field(default=0.20, gt=0.0)


class Obstacle(StrictModel):
    obs_id: str
    x: float
    y: float
    w: float = Field(gt=0.0)
    h: float = Field(gt=0.0)
    label: str


class DoorSwing(StrictModel):
    door_id: str
    hinge_x: float
    hinge_y: float
    leaf_len: float = Field(gt=0.0)
    start_deg: float
    end_deg: float


class DimensionCallout(StrictModel):
    x1: float
    y1: float
    x2: float
    y2: float
    text: str
    offset: float = 0.45


class BlueprintSpec(StrictModel):
    case_id: str
    seed: int = Field(ge=0)
    archetype: Archetype
    width_m: float = Field(gt=2.0)
    height_m: float = Field(gt=2.0)
    cart_width_m: float = Field(gt=0.1)
    start: tuple[float, float]
    exit_pt: tuple[float, float]
    walls: tuple[Wall, ...] = ()
    obstacles: tuple[Obstacle, ...] = ()
    doors: tuple[DoorSwing, ...] = ()
    callouts: tuple[DimensionCallout, ...] = ()
    expected_pass: bool
    violation_note: str = ""
    violation_zone: tuple[float, float, float] | None = None


class OracleResult(StrictModel):
    passed: bool
    path: tuple[tuple[float, float], ...] = ()
    swept_collision_area: float = 0.0
    min_obstacle_clearance_m: float = 0.0
    reason: str


class LayoutAudit(StrictModel):
    passed: bool
    callout_overlaps: int = 0
    out_of_bounds: int = 0


class PairedBlueprint(StrictModel):
    seed: int
    archetype: Archetype
    valid: BlueprintSpec
    invalid: BlueprintSpec
