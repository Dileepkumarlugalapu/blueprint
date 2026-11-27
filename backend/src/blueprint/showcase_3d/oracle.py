from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union


@dataclass(frozen=True)
class Box3D:
    obs_id: str
    x: float
    y: float
    w: float
    d: float
    z_min: float
    z_max: float
    label: str
    is_overhead: bool = False


@dataclass(frozen=True)
class Scene3D:
    case_id: str
    seed: int
    room_w: float
    room_d: float
    room_h: float
    robot_width: float
    robot_height: float
    start: tuple[float, float]
    exit_pt: tuple[float, float]
    boxes: tuple[Box3D, ...]
    expected_2d_pass: bool
    expected_3d_pass: bool
    note: str = ""


@dataclass(frozen=True)
class Oracle3DResult:
    floor_2d_passed: bool
    volumetric_3d_passed: bool
    path: tuple[tuple[float, float], ...]
    vertical_penetration_m: float
    min_vertical_clearance_m: float
    colliding_ids: tuple[str, ...]
    reason: str


def _plan_2d_and_validate(
    scene: Scene3D,
    active_boxes: tuple[Box3D, ...],
    grid_step: float = 0.10,
) -> tuple[bool, tuple[tuple[float, float], ...], float]:
    """Plan 2D path on inflated obstacles and validate continuous swept capsule."""
    r = scene.robot_width / 2.0
    t = 0.15
    polys = [
        box(0, 0, scene.room_w, t),
        box(0, scene.room_d - t, scene.room_w, scene.room_d),
        box(0, 0, t, scene.room_d),
        box(scene.room_w - t, 0, scene.room_w, scene.room_d),
    ]
    for b in active_boxes:
        polys.append(box(b.x, b.y, b.x + b.w, b.y + b.d))
    orig_union = unary_union(polys)

    # Check continuous start/exit bounds & clearance
    for pt in (scene.start, scene.exit_pt):
        if not (
            t + r - 1e-6 <= pt[0] <= scene.room_w - t - r + 1e-6
            and t + r - 1e-6 <= pt[1] <= scene.room_d - t - r + 1e-6
        ):
            return False, (), 0.0
        if Point(pt).buffer(r).intersection(orig_union).area > 1e-4:
            return False, (), 0.0

    inflated = orig_union.buffer(r + 0.02, quad_segs=8)
    nx = int(round(scene.room_w / grid_step)) + 1
    ny = int(round(scene.room_d / grid_step)) + 1

    def to_idx(pt: tuple[float, float]) -> tuple[int, int]:
        return (
            max(1, min(nx - 2, int(round(pt[0] / grid_step)))),
            max(1, min(ny - 2, int(round(pt[1] / grid_step)))),
        )

    def to_xy(ix: int, iy: int) -> tuple[float, float]:
        return (round(ix * grid_step, 3), round(iy * grid_step, 3))

    s_idx = to_idx(scene.start)
    g_idx = to_idx(scene.exit_pt)
    blocked = [[False] * ny for _ in range(nx)]
    for ix in range(nx):
        x = ix * grid_step
        for iy in range(ny):
            y = iy * grid_step
            if x <= t or x >= scene.room_w - t or y <= t or y >= scene.room_d - t:
                blocked[ix][iy] = True
            elif inflated.contains(Point(x, y)):
                blocked[ix][iy] = True

    if blocked[s_idx[0]][s_idx[1]] or blocked[g_idx[0]][g_idx[1]]:
        return False, (), 0.0

    neighbors = (
        (1, 0, 1.0),
        (-1, 0, 1.0),
        (0, 1, 1.0),
        (0, -1, 1.0),
        (1, 1, math.sqrt(2)),
        (1, -1, math.sqrt(2)),
        (-1, 1, math.sqrt(2)),
        (-1, -1, math.sqrt(2)),
    )
    open_heap: list[tuple[float, tuple[int, int]]] = [(0.0, s_idx)]
    came_from: dict[tuple[int, int], tuple[int, int]] = {}
    g_score: dict[tuple[int, int], float] = {s_idx: 0.0}
    found = False
    while open_heap:
        _, cur = heapq.heappop(open_heap)
        if cur == g_idx:
            found = True
            break
        cg = g_score[cur]
        for dx, dy, cost in neighbors:
            nb = (cur[0] + dx, cur[1] + dy)
            if not (0 <= nb[0] < nx and 0 <= nb[1] < ny) or blocked[nb[0]][nb[1]]:
                continue
            if (
                dx != 0
                and dy != 0
                and (blocked[cur[0] + dx][cur[1]] or blocked[cur[0]][cur[1] + dy])
            ):
                continue
            tent = cg + cost
            if tent < g_score.get(nb, 1e18):
                came_from[nb] = cur
                g_score[nb] = tent
                heapq.heappush(
                    open_heap, (tent + math.hypot(nb[0] - g_idx[0], nb[1] - g_idx[1]), nb)
                )

    if not found:
        return False, (), 0.0

    pts = [scene.exit_pt]
    cur = g_idx
    while cur in came_from:
        pts.append(to_xy(cur[0], cur[1]))
        cur = came_from[cur]
    pts.append(to_xy(s_idx[0], s_idx[1]))
    pts.append(scene.start)
    pts.reverse()
    path = tuple(pts)

    swept = LineString(path).buffer(r, cap_style="round", join_style="round")
    area = float(swept.intersection(orig_union).area)
    if area > 1e-4:
        return False, path, area
    return True, path, area


def verify_scene_3d(scene: Scene3D) -> Oracle3DResult:
    """
    Dual-dimensional verification:
    1. Floor 2D check: only obstacles touching the floor slab (z_min < 0.20).
    2. Volumetric 3D check: all boxes whose Z-interval overlaps (0, robot_height).
       Strict inequality z_min < robot_height treats exact touching as clear.
    """
    floor_boxes = tuple(b for b in scene.boxes if b.z_min < 0.20)
    ok_2d, path_2d, _ = _plan_2d_and_validate(scene, floor_boxes)

    # Active 3D obstacles overlapping [0, robot_height)
    vol_boxes = tuple(
        b for b in scene.boxes if b.z_min < scene.robot_height - 1e-6 and b.z_max > 1e-6
    )
    ok_3d, path_3d, _ = _plan_2d_and_validate(scene, vol_boxes)

    # Compute exact vertical penetration / clearance for overhead boxes along 2D floor path
    max_pen = 0.0
    min_vert_clear = float("inf")
    colliding: list[str] = []
    if ok_2d and path_2d:
        swept_2d = LineString(path_2d).buffer(scene.robot_width / 2.0, cap_style="round")
        for b in scene.boxes:
            if b.is_overhead and swept_2d.intersects(box(b.x, b.y, b.x + b.w, b.y + b.d)):
                clear = b.z_min - scene.robot_height
                min_vert_clear = min(min_vert_clear, clear)
                if clear < -1e-6:
                    max_pen = max(max_pen, -clear)
                    colliding.append(b.obs_id)
    if min_vert_clear == float("inf"):
        min_vert_clear = scene.room_h - scene.robot_height

    if ok_3d:
        reason = "2D floor and 3D vertical clearance verified"
    elif ok_2d:
        reason = f"2D floor clear, but 3D vertical collision ({max_pen:.2f}m penetration)"
    else:
        reason = "Blocked horizontally on floor"

    return Oracle3DResult(
        floor_2d_passed=ok_2d,
        volumetric_3d_passed=ok_3d,
        path=path_3d if ok_3d else path_2d,
        vertical_penetration_m=round(max_pen, 3),
        min_vertical_clearance_m=round(min_vert_clear, 3),
        colliding_ids=tuple(colliding),
        reason=reason,
    )
