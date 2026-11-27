# ruff: noqa: E501
from __future__ import annotations

import math
from pathlib import Path

import resvg_py

from blueprint.showcase_3d.oracle import Oracle3DResult, Scene3D

SANS = "Inter, Helvetica, Arial, sans-serif"
MONO = "Menlo, Monaco, monospace"


def _normalize(v: tuple[float, float, float]) -> tuple[float, float, float]:
    n = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2) or 1.0
    return (v[0] / n, v[1] / n, v[2] / n)


def _cross(
    a: tuple[float, float, float], b: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


class _Camera:
    def __init__(
        self,
        pos: tuple[float, float, float],
        target: tuple[float, float, float],
        vp_x: float,
        vp_y: float,
        vp_w: float,
        vp_h: float,
        focal: float = 680.0,
    ) -> None:
        self.pos = pos
        self.fwd = _normalize((target[0] - pos[0], target[1] - pos[1], target[2] - pos[2]))
        world_up = (0.0, 0.0, 1.0)
        self.right = _normalize(_cross(self.fwd, world_up))
        self.up = _cross(self.right, self.fwd)
        self.cx = vp_x + vp_w / 2.0
        self.cy = vp_y + vp_h / 2.0
        self.focal = focal

    def project(self, pt: tuple[float, float, float]) -> tuple[float, float, float] | None:
        rel = (pt[0] - self.pos[0], pt[1] - self.pos[1], pt[2] - self.pos[2])
        z_cam = _dot(rel, self.fwd)
        if z_cam <= 0.15:
            return None
        x_cam = _dot(rel, self.right)
        y_cam = _dot(rel, self.up)
        u = self.cx + (x_cam / z_cam) * self.focal
        v = self.cy - (y_cam / z_cam) * self.focal
        return (u, v, z_cam)


def _box_faces(
    x: float, y: float, z0: float, w: float, d: float, z1: float, colors: tuple[str, str, str]
) -> list[tuple[list[tuple[float, float, float]], str, str]]:
    """Return (vertices_3d, fill, stroke) for visible faces of an axis-aligned box."""
    c_top, c_front, c_side = colors
    # 8 corners
    p000 = (x, y, z0)
    p100 = (x + w, y, z0)
    p110 = (x + w, y + d, z0)
    p010 = (x, y + d, z0)
    p001 = (x, y, z1)
    p101 = (x + w, y, z1)
    p111 = (x + w, y + d, z1)
    p011 = (x, y + d, z1)
    return [
        ([p001, p101, p111, p011], c_top, "#1E293B"),  # top
        ([p000, p100, p110, p010], c_top, "#1E293B"),  # bottom (important for overhead beam!)
        ([p000, p010, p011, p001], c_front, "#1E293B"),  # -x face (facing camera at x < 0)
        ([p000, p100, p101, p001], c_side, "#1E293B"),  # -y face
        ([p010, p110, p111, p011], c_side, "#1E293B"),  # +y face
        ([p100, p110, p111, p101], c_front, "#1E293B"),  # +x face
    ]


def _render_perspective_group(
    scene: Scene3D,
    oracle: Oracle3DResult,
    vp_x: float,
    vp_y: float,
    vp_w: float,
    vp_h: float,
    show_verdict_overlay: bool,
    show_labels: bool = True,
) -> str:
    cam = _Camera(
        pos=(-1.8, 1.35, 2.05),
        target=(5.2, 2.2, 1.25),
        vp_x=vp_x,
        vp_y=vp_y,
        vp_w=vp_w,
        vp_h=vp_h,
        focal=640.0,
    )
    parts: list[str] = [
        f'<clipPath id="vp_clip"><rect x="{vp_x}" y="{vp_y}" width="{vp_w}" height="{vp_h}" rx="10"/></clipPath>',
        f'<rect x="{vp_x}" y="{vp_y}" width="{vp_w}" height="{vp_h}" rx="10" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="2"/>',
        '<g clip-path="url(#vp_clip)">',
    ]

    # Floor polygon + 1m grid lines
    fl_pts = [
        cam.project((0, 0, 0)),
        cam.project((scene.room_w, 0, 0)),
        cam.project((scene.room_w, scene.room_d, 0)),
        cam.project((0, scene.room_d, 0)),
    ]
    if all(p is not None for p in fl_pts):
        pts_s = " ".join(f"{p[0]:.1f},{p[1]:.1f}" for p in fl_pts if p)
        parts.append(
            f'<polygon points="{pts_s}" fill="#FFFFFF" stroke="#94A3B8" stroke-width="1.5"/>'
        )

    for gx in range(int(scene.room_w) + 1):
        a, b = cam.project((gx, 0, 0)), cam.project((gx, scene.room_d, 0))
        if a and b:
            parts.append(
                f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="#E2E8F0" stroke-width="1"/>'
            )
    for gy in range(int(scene.room_d) + 1):
        a, b = cam.project((0, gy, 0)), cam.project((scene.room_w, gy, 0))
        if a and b:
            parts.append(
                f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="#E2E8F0" stroke-width="1"/>'
            )

    # Floor path & beam floor shadow
    if oracle.path:
        path_2d_pts = [cam.project((px, py, 0.02)) for px, py in oracle.path[::2]]
        valid_pts = [p for p in path_2d_pts if p is not None]
        if len(valid_pts) >= 2:
            p_str = " ".join(f"{p[0]:.1f},{p[1]:.1f}" for p in valid_pts)
            col = (
                "#16A34A"
                if (not show_verdict_overlay or oracle.volumetric_3d_passed)
                else "#DC2626"
            )
            parts.append(
                f'<polyline points="{p_str}" fill="none" stroke="{col}" stroke-width="4" stroke-dasharray="8,5"/>'
            )

    for b in scene.boxes:
        if b.is_overhead:
            sh = [
                cam.project((b.x, b.y, 0.01)),
                cam.project((b.x + b.w, b.y, 0.01)),
                cam.project((b.x + b.w, b.y + b.d, 0.01)),
                cam.project((b.x, b.y + b.d, 0.01)),
            ]
            if all(p is not None for p in sh):
                s_str = " ".join(f"{p[0]:.1f},{p[1]:.1f}" for p in sh if p)
                parts.append(
                    f'<polygon points="{s_str}" fill="#94A3B8" fill-opacity="0.35" stroke="#64748B" stroke-width="1.5" stroke-dasharray="5,4"/>'
                )

    # Collect 3D faces for painter's algorithm sorting (back-to-front)
    poly_queue: list[tuple[float, str]] = []

    def push_box(
        bx: float,
        by: float,
        bz0: float,
        bw: float,
        bd: float,
        bz1: float,
        colors: tuple[str, str, str],
        stroke_col: str = "#1E293B",
    ) -> None:
        for verts, fill, _ in _box_faces(bx, by, bz0, bw, bd, bz1, colors):
            proj = [cam.project(v) for v in verts]
            if any(p is None for p in proj):
                continue
            avg_z = sum(p[2] for p in proj if p) / len(proj)
            pts_str = " ".join(f"{p[0]:.1f},{p[1]:.1f}" for p in proj if p)
            poly_queue.append(
                (
                    avg_z,
                    f'<polygon points="{pts_str}" fill="{fill}" stroke="{stroke_col}" stroke-width="1.5"/>',
                )
            )

    for b in scene.boxes:
        if b.is_overhead:
            cols = (
                ("#FDBA74", "#EA580C", "#C2410C")
                if (not show_verdict_overlay or oracle.volumetric_3d_passed)
                else ("#FCA5A5", "#DC2626", "#991B1B")
            )
            push_box(b.x, b.y, b.z_min, b.w, b.d, b.z_max, cols, stroke_col="#7C2D12")
        else:
            push_box(b.x, b.y, b.z_min, b.w, b.d, b.z_max, ("#CBD5E1", "#94A3B8", "#64748B"))

    # Robot 3D box at START
    rx = scene.start[0] - scene.robot_width / 2.0
    ry = scene.start[1] - scene.robot_width / 2.0
    push_box(
        rx,
        ry,
        0.0,
        scene.robot_width,
        scene.robot_width,
        scene.robot_height,
        ("#93C5FD", "#3B82F6", "#1D4ED8"),
        stroke_col="#1E3A8A",
    )

    poly_queue.sort(key=lambda item: item[0], reverse=True)
    parts.extend(svg for _, svg in poly_queue)

    # Label Robot height on its front face (never collides with overhead beam label)
    if show_labels:
        r_front = cam.project(
            (scene.start[0] - scene.robot_width / 2.0, scene.start[1], scene.robot_height * 0.52)
        )
        if r_front:
            parts.append(
                f'<rect x="{r_front[0] - 68:.1f}" y="{r_front[1] - 14:.1f}" width="136" height="24" rx="5" fill="#1E3A8A"/>'
                f'<text x="{r_front[0]:.1f}" y="{r_front[1] + 3:.1f}" text-anchor="middle" font-family="{MONO}" font-size="12" font-weight="700" fill="#FFFFFF">ROBOT H={scene.robot_height:.2f}m</text>'
            )
        for b in scene.boxes:
            if b.is_overhead:
                bt = cam.project((b.x + b.w / 2.0, scene.room_d / 2.0, b.z_max + 0.22))
                if bt:
                    parts.append(
                        f'<rect x="{bt[0] - 78:.1f}" y="{bt[1] - 14:.1f}" width="156" height="24" rx="5" fill="#7C2D12"/>'
                        f'<text x="{bt[0]:.1f}" y="{bt[1] + 3:.1f}" text-anchor="middle" font-family="{MONO}" font-size="12" font-weight="700" fill="#FFFFFF">BEAM z_min={b.z_min:.2f}m</text>'
                    )

    parts.append("</g>")
    title = (
        f"3D Perspective View (Robot {scene.robot_width:.2f}m W × {scene.robot_height:.2f}m H | Aisle 2.40m W)"
        if show_labels
        else "3D Perspective View (Unlabeled)"
    )
    parts.append(
        f'<text x="{vp_x + 16}" y="{vp_y + 28}" font-family="{SANS}" font-size="15" font-weight="800" fill="#0F172A">'
        f"{title}</text>"
    )
    return "".join(parts)


def _render_elevation_group(
    scene: Scene3D,
    oracle: Oracle3DResult,
    vp_x: float,
    vp_y: float,
    vp_w: float,
    vp_h: float,
) -> str:
    pad_l, pad_r, pad_t, pad_b = 56.0, 24.0, 60.0, 50.0
    plot_w = vp_w - pad_l - pad_r
    plot_h = vp_h - pad_t - pad_b

    def sx(xm: float) -> float:
        return vp_x + pad_l + (xm / scene.room_w) * plot_w

    def sz(zm: float) -> float:
        return vp_y + vp_h - pad_b - (zm / scene.room_h) * plot_h

    parts: list[str] = [
        f'<rect x="{vp_x}" y="{vp_y}" width="{vp_w}" height="{vp_h}" rx="10" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="2"/>',
        f'<text x="{vp_x + 18}" y="{vp_y + 28}" font-family="{SANS}" font-size="15" font-weight="800" fill="#0F172A">Side Elevation Proof (X–Z Profile)</text>',
    ]

    # Z height grid lines
    for z_tick in (0.0, 1.0, 1.45, 1.80, 2.5, 3.0):
        py = sz(z_tick)
        col = "#94A3B8" if z_tick in (0.0, 1.0, 2.5, 3.0) else "#CBD5E1"
        parts.append(
            f'<line x1="{sx(0):.1f}" y1="{py:.1f}" x2="{sx(scene.room_w):.1f}" y2="{py:.1f}" stroke="{col}" stroke-width="1" stroke-dasharray="4,4"/>'
        )
        parts.append(
            f'<text x="{sx(0) - 8:.1f}" y="{py + 4:.1f}" text-anchor="end" font-family="{MONO}" font-size="11" fill="#475569">{z_tick:.2f}m</text>'
        )

    # Floor line
    parts.append(
        f'<line x1="{sx(0):.1f}" y1="{sz(0):.1f}" x2="{sx(scene.room_w):.1f}" y2="{sz(0):.1f}" stroke="#0F172A" stroke-width="3"/>'
    )

    # Swept robot height envelope from start to exit
    env_x1, env_x2 = sx(scene.start[0]), sx(scene.exit_pt[0])
    env_y_top, env_y_bot = sz(scene.robot_height), sz(0.0)
    env_col = "#16A34A" if oracle.volumetric_3d_passed else "#EF4444"
    parts.append(
        f'<rect x="{env_x1:.1f}" y="{env_y_top:.1f}" width="{env_x2 - env_x1:.1f}" height="{env_y_bot - env_y_top:.1f}" '
        f'fill="{env_col}" fill-opacity="0.14" stroke="{env_col}" stroke-width="2" stroke-dasharray="6,4"/>'
    )

    # Robot box at start
    rw_px = sx(scene.start[0] + scene.robot_width / 2) - sx(scene.start[0] - scene.robot_width / 2)
    parts.append(
        f'<rect x="{sx(scene.start[0]) - rw_px / 2:.1f}" y="{sz(scene.robot_height):.1f}" width="{rw_px:.1f}" height="{sz(0) - sz(scene.robot_height):.1f}" '
        f'fill="#3B82F6" fill-opacity="0.75" stroke="#1E3A8A" stroke-width="2"/>'
        f'<text x="{sx(scene.start[0]):.1f}" y="{sz(scene.robot_height / 2):.1f}" text-anchor="middle" font-family="{SANS}" font-size="12" font-weight="800" fill="#FFFFFF">ROBOT</text>'
    )

    # Overhead beam + collision highlight
    for b in scene.boxes:
        if b.is_overhead:
            bx1, bx2 = sx(b.x), sx(b.x + b.w)
            by_top, by_bot = sz(b.z_max), sz(b.z_min)
            b_col = "#EA580C" if oracle.volumetric_3d_passed else "#DC2626"
            parts.append(
                f'<rect x="{bx1:.1f}" y="{by_top:.1f}" width="{bx2 - bx1:.1f}" height="{by_bot - by_top:.1f}" '
                f'fill="{b_col}" stroke="#7C2D12" stroke-width="2"/>'
            )
            if not oracle.volumetric_3d_passed and b.z_min < scene.robot_height:
                # Overlap region between beam [b.z_min, robot_height]
                oy_top, oy_bot = sz(scene.robot_height), sz(b.z_min)
                parts.append(
                    f'<rect x="{bx1 - 4:.1f}" y="{oy_top:.1f}" width="{(bx2 - bx1) + 8:.1f}" height="{oy_bot - oy_top:.1f}" '
                    f'fill="#DC2626" fill-opacity="0.45" stroke="#991B1B" stroke-width="2.5"/>'
                    f'<text x="{(bx1 + bx2) / 2:.1f}" y="{oy_bot + 18:.1f}" text-anchor="middle" font-family="{MONO}" font-size="12" font-weight="800" fill="#991B1B">'
                    f"COLLISION {oracle.vertical_penetration_m:.2f}m</text>"
                )

    # Dual-dimensional summary box at bottom of elevation
    v2_col = "#166534" if oracle.floor_2d_passed else "#991B1B"
    v3_col = "#166534" if oracle.volumetric_3d_passed else "#991B1B"
    parts.append(
        f'<text x="{vp_x + 18}" y="{vp_y + vp_h - 16}" font-family="{MONO}" font-size="13" font-weight="800" fill="{v2_col}">'
        f"2D FLOOR CHECK: {'PASS' if oracle.floor_2d_passed else 'FAIL'}</text>"
        f'<text x="{vp_x + vp_w - 18}" y="{vp_y + vp_h - 16}" text-anchor="end" font-family="{MONO}" font-size="13" font-weight="800" fill="{v3_col}">'
        f"3D VOLUME CHECK: {'PASS' if oracle.volumetric_3d_passed else 'FAIL'}</text>"
    )
    return "".join(parts)


def _render_topdown_2d_group(
    scene: Scene3D, vp_x: float, vp_y: float, vp_w: float, vp_h: float
) -> str:
    """Render pure 2D floorplan (X-Y) with vertical information removed."""
    pad_l, pad_r, pad_t, pad_b = 56.0, 24.0, 60.0, 44.0
    plot_w = vp_w - pad_l - pad_r
    plot_h = vp_h - pad_t - pad_b

    def sx(xm: float) -> float:
        return vp_x + pad_l + (xm / scene.room_w) * plot_w

    def sy(ym: float) -> float:
        return vp_y + vp_h - pad_b - (ym / scene.room_d) * plot_h

    parts: list[str] = [
        f'<rect x="{vp_x}" y="{vp_y}" width="{vp_w}" height="{vp_h}" rx="10" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="2"/>',
        f'<text x="{vp_x + 18}" y="{vp_y + 28}" font-family="{SANS}" font-size="15" font-weight="800" fill="#0F172A">'
        f"2D Floorplan View (Robot {scene.robot_width:.2f}m W | Aisle 2.40m W)</text>",
        f'<rect x="{sx(0):.1f}" y="{sy(scene.room_d):.1f}" width="{sx(scene.room_w) - sx(0):.1f}" height="{sy(0) - sy(scene.room_d):.1f}" fill="#F8FAFC" stroke="#0F172A" stroke-width="3"/>',
    ]
    for b in scene.boxes:
        if b.z_min < 0.20:
            x1, y1 = sx(b.x), sy(b.y + b.d)
            bw, bh = sx(b.x + b.w) - sx(b.x), sy(b.y) - sy(b.y + b.d)
            parts.append(
                f'<rect x="{x1:.1f}" y="{y1:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="#94A3B8" stroke="#334155" stroke-width="2"/>'
            )
            parts.append(
                f'<text x="{x1 + bw / 2:.1f}" y="{y1 + bh / 2 + 4:.1f}" text-anchor="middle" font-family="{MONO}" font-size="12" font-weight="700" fill="#0F172A">{b.label}</text>'
            )

    rx1 = sx(scene.start[0] - scene.robot_width / 2.0)
    ry1 = sy(scene.start[1] + scene.robot_width / 2.0)
    rw = sx(scene.start[0] + scene.robot_width / 2.0) - rx1
    rh = sy(scene.start[1] - scene.robot_width / 2.0) - ry1
    parts.append(
        f'<rect x="{rx1:.1f}" y="{ry1:.1f}" width="{rw:.1f}" height="{rh:.1f}" fill="#3B82F6" stroke="#1E3A8A" stroke-width="2"/>'
        f'<text x="{sx(scene.start[0]):.1f}" y="{sy(scene.start[1]) + 4:.1f}" text-anchor="middle" font-family="{MONO}" font-size="11" font-weight="700" fill="#FFFFFF">START</text>'
        f'<circle cx="{sx(scene.exit_pt[0]):.1f}" cy="{sy(scene.exit_pt[1]):.1f}" r="14" fill="#16A34A" stroke="#14532D" stroke-width="2"/>'
        f'<text x="{sx(scene.exit_pt[0]):.1f}" y="{sy(scene.exit_pt[1]) + 28:.1f}" text-anchor="middle" font-family="{MONO}" font-size="12" font-weight="700" fill="#14532D">EXIT</text>'
    )
    return "".join(parts)


def render_scene_3d_png_bytes(
    scene: Scene3D,
    oracle: Oracle3DResult,
    *,
    perspective_only: bool = False,
    show_labels: bool = True,
    top_down_2d: bool = False,
) -> bytes:
    if top_down_2d:
        W, H = 960, 520
        body = _render_topdown_2d_group(scene, 20, 20, 920, 480)
    elif perspective_only:
        W, H = 960, 620
        body = _render_perspective_group(
            scene, oracle, 20, 20, 920, 580, show_verdict_overlay=False, show_labels=show_labels
        )
    else:
        W, H = 1520, 660
        persp = _render_perspective_group(
            scene, oracle, 24, 24, 880, 612, show_verdict_overlay=True, show_labels=show_labels
        )
        elev = _render_elevation_group(scene, oracle, 924, 24, 572, 612)
        body = persp + elev

    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><rect width="{W}" height="{H}" fill="#F8FAFC"/>{body}</svg>'
    return resvg_py.svg_to_bytes(svg_string=svg)


def render_scene_3d_png(
    scene: Scene3D,
    oracle: Oracle3DResult,
    out_path: Path,
    *,
    perspective_only: bool = False,
    show_labels: bool = True,
    top_down_2d: bool = False,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(
        render_scene_3d_png_bytes(
            scene,
            oracle,
            perspective_only=perspective_only,
            show_labels=show_labels,
            top_down_2d=top_down_2d,
        )
    )
