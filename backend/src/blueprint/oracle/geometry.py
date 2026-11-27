from __future__ import annotations

import heapq
import math

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from blueprint.core.contracts import BlueprintSpec, DoorSwing, Obstacle, OracleResult, Wall


def wall_to_polygon(w: Wall) -> Polygon:
    half = w.thickness / 2.0
    if abs(w.x1 - w.x2) < 1e-6:
        return box(
            w.x1 - half,
            min(w.y1, w.y2) - half,
            w.x1 + half,
            max(w.y1, w.y2) + half,
        )
    if abs(w.y1 - w.y2) < 1e-6:
        return box(
            min(w.x1, w.x2) - half,
            w.y1 - half,
            max(w.x1, w.x2) + half,
            w.y1 + half,
        )
    return LineString([(w.x1, w.y1), (w.x2, w.y2)]).buffer(half, cap_style="square")


def obstacle_to_polygon(o: Obstacle) -> Polygon:
    return box(o.x, o.y, o.x + o.w, o.y + o.h)


def door_to_polygon(d: DoorSwing) -> Polygon:
    pts = [(d.hinge_x, d.hinge_y)]
    steps = 18
    for i in range(steps + 1):
        ang = math.radians(d.start_deg + (d.end_deg - d.start_deg) * (i / steps))
        pts.append(
            (
                d.hinge_x + d.leaf_len * math.cos(ang),
                d.hinge_y + d.leaf_len * math.sin(ang),
            )
        )
    return Polygon(pts)


def build_obstacles_union(spec: BlueprintSpec):
    polys = [wall_to_polygon(w) for w in spec.walls]
    polys.extend(obstacle_to_polygon(o) for o in spec.obstacles)
    polys.extend(door_to_polygon(d) for d in spec.doors)
    t = 0.20
    polys.extend(
        [
            box(0, 0, spec.width_m, t),
            box(0, spec.height_m - t, spec.width_m, spec.height_m),
            box(0, 0, t, spec.height_m),
            box(spec.width_m - t, 0, spec.width_m, spec.height_m),
        ]
    )
    return unary_union(polys)


def validate_continuous_route(
    spec: BlueprintSpec,
    path: tuple[tuple[float, float], ...],
    orig_union=None,
) -> tuple[bool, float, float, str]:
    """Independently verify a path's swept cart capsule against uninflated original geometry."""
    if len(path) < 2:
        return False, 0.0, 0.0, "Path has fewer than two points"
    if orig_union is None:
        orig_union = build_obstacles_union(spec)
    cart_r = spec.cart_width_m / 2.0
    line = LineString(path)
    swept = line.buffer(cart_r, cap_style="round", join_style="round")
    collision_area = float(swept.intersection(orig_union).area)
    min_dist = float(line.distance(orig_union))
    if collision_area > 1e-4 or min_dist < cart_r - 1e-3:
        return (
            False,
            collision_area,
            min_dist,
            (
                f"Swept footprint intersects obstacle "
                f"(area={collision_area:.4f}, min_dist={min_dist:.3f}m < {cart_r:.3f}m)"
            ),
        )
    return True, collision_area, min_dist, "Clearance verified across entire path"


def verify_blueprint(spec: BlueprintSpec, grid_step: float = 0.10) -> OracleResult:
    """
    Exact 2D physical clearance oracle:
    1. Unions walls, obstacles, and 90-degree door-swing sectors.
    2. Inflates obstacles by (cart_width_m / 2) + 0.02m safety margin.
    3. Runs 8-connected A* without diagonal corner cutting.
    4. Validates the continuous swept cart capsule against uninflated original geometry.
    """
    orig_union = build_obstacles_union(spec)
    cart_r = spec.cart_width_m / 2.0

    # Explicit bounds & continuous start/exit clearance check (prevents grid-rounding false PASS)
    for label, pt in (("Start", spec.start), ("Exit", spec.exit_pt)):
        px, py = pt
        if not (
            0.2 + cart_r - 1e-6 <= px <= spec.width_m - 0.2 - cart_r + 1e-6
            and 0.2 + cart_r - 1e-6 <= py <= spec.height_m - 0.2 - cart_r + 1e-6
        ):
            return OracleResult(passed=False, reason=f"{label} is out of valid interior bounds")
        p_geom = Point(px, py)
        if (
            p_geom.buffer(cart_r).intersection(orig_union).area > 1e-4
            or p_geom.distance(orig_union) < cart_r - 1e-3
        ):
            return OracleResult(
                passed=False,
                reason=f"{label} lacks continuous cart clearance",
            )

    if math.hypot(spec.start[0] - spec.exit_pt[0], spec.start[1] - spec.exit_pt[1]) < 1e-6:
        min_d = float(Point(spec.start).distance(orig_union))
        return OracleResult(
            passed=True,
            path=(spec.start, spec.exit_pt),
            swept_collision_area=0.0,
            min_obstacle_clearance_m=min_d,
            reason="Start equals exit with verified continuous clearance",
        )

    inflated = orig_union.buffer(cart_r + 0.02, quad_segs=8)

    nx = int(round(spec.width_m / grid_step)) + 1
    ny = int(round(spec.height_m / grid_step)) + 1

    def to_idx(pt: tuple[float, float]) -> tuple[int, int]:
        return (
            max(1, min(nx - 2, int(round(pt[0] / grid_step)))),
            max(1, min(ny - 2, int(round(pt[1] / grid_step)))),
        )

    def to_xy(ix: int, iy: int) -> tuple[float, float]:
        return (round(ix * grid_step, 3), round(iy * grid_step, 3))

    s_idx = to_idx(spec.start)
    g_idx = to_idx(spec.exit_pt)

    blocked = [[False] * ny for _ in range(nx)]
    for ix in range(nx):
        x = ix * grid_step
        for iy in range(ny):
            y = iy * grid_step
            if x <= 0.2 or x >= spec.width_m - 0.2 or y <= 0.2 or y >= spec.height_m - 0.2:
                blocked[ix][iy] = True
            elif inflated.contains(Point(x, y)):
                blocked[ix][iy] = True

    if blocked[s_idx[0]][s_idx[1]] or blocked[g_idx[0]][g_idx[1]]:
        return OracleResult(
            passed=False,
            reason="Start or exit zone lacks cart clearance",
        )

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
        cur_g = g_score[cur]
        for dx, dy, cost in neighbors:
            nb = (cur[0] + dx, cur[1] + dy)
            if not (0 <= nb[0] < nx and 0 <= nb[1] < ny) or blocked[nb[0]][nb[1]]:
                continue
            if dx != 0 and dy != 0:
                if blocked[cur[0] + dx][cur[1]] or blocked[cur[0]][cur[1] + dy]:
                    continue
            tentative = cur_g + cost
            if tentative < g_score.get(nb, 1e18):
                came_from[nb] = cur
                g_score[nb] = tentative
                heapq.heappush(
                    open_heap, (tentative + math.hypot(nb[0] - g_idx[0], nb[1] - g_idx[1]), nb)
                )

    if not found:
        return OracleResult(
            passed=False,
            reason="No collision-free path with required cart clearance",
        )

    raw_pts: list[tuple[float, float]] = [spec.exit_pt]
    cur = g_idx
    while cur in came_from:
        raw_pts.append(to_xy(cur[0], cur[1]))
        cur = came_from[cur]
    raw_pts.append(to_xy(s_idx[0], s_idx[1]))
    raw_pts.append(spec.start)
    raw_pts.reverse()
    path = tuple(raw_pts)

    ok, area, min_dist, reason = validate_continuous_route(spec, path, orig_union=orig_union)
    return OracleResult(
        passed=ok,
        path=path,
        swept_collision_area=area,
        min_obstacle_clearance_m=min_dist,
        reason=reason,
    )
