from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import resvg_py

from blueprint.core.contracts import BlueprintSpec, LayoutAudit, OracleResult, RenderMode

SCALE = 80.0
MARGIN_X = 60.0
MARGIN_Y = 70.0
FONT_SANS = "Inter, Helvetica, Arial, sans-serif"
FONT_MONO = "Menlo, Monaco, monospace"


@dataclass(frozen=True)
class _BBox:
    x1: float
    y1: float
    x2: float
    y2: float

    def overlaps(self, other: _BBox, pad: float = 0.0) -> bool:
        return not (
            self.x2 + pad <= other.x1
            or other.x2 + pad <= self.x1
            or self.y2 + pad <= other.y1
            or other.y2 + pad <= self.y1
        )


def _px(x_m: float, y_m: float, height_m: float) -> tuple[float, float]:
    return MARGIN_X + x_m * SCALE, MARGIN_Y + (height_m - y_m) * SCALE


def _escape_xml(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def render_blueprint_svg(
    spec: BlueprintSpec,
    *,
    mode: RenderMode = RenderMode.CALLOUT,
    oracle_res: OracleResult | None = None,
    show_overlay: bool = False,
) -> tuple[str, LayoutAudit]:
    w_px = int(spec.width_m * SCALE + 2 * MARGIN_X)
    h_px = int(spec.height_m * SCALE + MARGIN_Y + 60)

    parts: list[str] = []
    for gx in range(int(spec.width_m) + 1):
        x1, y1 = _px(gx, 0, spec.height_m)
        x2, y2 = _px(gx, spec.height_m, spec.height_m)
        parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="#E2E8F0" stroke-width="1"/>'
        )
    for gy in range(int(spec.height_m) + 1):
        x1, y1 = _px(0, gy, spec.height_m)
        x2, y2 = _px(spec.width_m, gy, spec.height_m)
        parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="#E2E8F0" stroke-width="1"/>'
        )

    ox, oy = _px(0, spec.height_m, spec.height_m)
    parts.append(
        f'<rect x="{ox:.1f}" y="{oy:.1f}" width="{spec.width_m * SCALE:.1f}" '
        f'height="{spec.height_m * SCALE:.1f}" fill="none" stroke="#0F172A" stroke-width="16"/>'
    )

    for w in spec.walls:
        x1, y1 = _px(w.x1, w.y1, spec.height_m)
        x2, y2 = _px(w.x2, w.y2, spec.height_m)
        parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="#0F172A" stroke-width="{w.thickness * SCALE:.1f}" stroke-linecap="square"/>'
        )

    for o in spec.obstacles:
        x, y = _px(o.x, o.y + o.h, spec.height_m)
        pw, ph = o.w * SCALE, o.h * SCALE
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{pw:.1f}" height="{ph:.1f}" '
            f'fill="#CBD5E1" stroke="#334155" stroke-width="2.5"/>'
        )
        parts.append(
            f'<text x="{x + pw / 2.0:.1f}" y="{y + ph / 2.0 + 5:.1f}" text-anchor="middle" '
            f'font-family="{FONT_SANS}" font-size="13" font-weight="700" fill="#0F172A">'
            f"{_escape_xml(o.label)}</text>"
        )

    for d in spec.doors:
        hx, hy = _px(d.hinge_x, d.hinge_y, spec.height_m)
        a0 = math.radians(d.start_deg)
        a1 = math.radians(d.end_deg)
        p0x, p0y = _px(
            d.hinge_x + d.leaf_len * math.cos(a0),
            d.hinge_y + d.leaf_len * math.sin(a0),
            spec.height_m,
        )
        p1x, p1y = _px(
            d.hinge_x + d.leaf_len * math.cos(a1),
            d.hinge_y + d.leaf_len * math.sin(a1),
            spec.height_m,
        )
        poly_pts = [f"{hx:.1f},{hy:.1f}"]
        for i in range(17):
            ang = a0 + (a1 - a0) * (i / 16.0)
            px, py = _px(
                d.hinge_x + d.leaf_len * math.cos(ang),
                d.hinge_y + d.leaf_len * math.sin(ang),
                spec.height_m,
            )
            poly_pts.append(f"{px:.1f},{py:.1f}")
        parts.append(
            f'<polygon points="{" ".join(poly_pts)}" fill="#FEF3C7" fill-opacity="0.65" '
            f'stroke="#D97706" stroke-width="2" stroke-dasharray="6,4"/>'
        )
        parts.append(
            f'<line x1="{hx:.1f}" y1="{hy:.1f}" x2="{p0x:.1f}" y2="{p0y:.1f}" '
            f'stroke="#B45309" stroke-width="4"/>'
        )
        parts.append(
            f'<line x1="{hx:.1f}" y1="{hy:.1f}" x2="{p1x:.1f}" y2="{p1y:.1f}" '
            f'stroke="#B45309" stroke-width="4"/>'
        )
        lx, ly = _px(
            d.hinge_x + 0.55 * d.leaf_len * math.cos((a0 + a1) / 2.0),
            d.hinge_y + 0.55 * d.leaf_len * math.sin((a0 + a1) / 2.0),
            spec.height_m,
        )
        parts.append(
            f'<text x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="middle" '
            f'font-family="{FONT_SANS}" font-size="12" font-weight="700" fill="#92400E">'
            f"{_escape_xml(d.door_id)} SWING</text>"
        )

    sx, sy = _px(spec.start[0], spec.start[1], spec.height_m)
    ex, ey = _px(spec.exit_pt[0], spec.exit_pt[1], spec.height_m)
    cart_r_px = (spec.cart_width_m / 2.0) * SCALE
    parts.append(
        f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{cart_r_px:.1f}" '
        f'fill="#DBEAFE" stroke="#1D4ED8" stroke-width="3"/>'
        f'<text x="{sx:.1f}" y="{sy + 5:.1f}" text-anchor="middle" '
        f'font-family="{FONT_SANS}" font-size="13" font-weight="800" fill="#1E3A8A">START</text>'
    )
    parts.append(
        f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="{cart_r_px:.1f}" '
        f'fill="#DCFCE7" stroke="#15803D" stroke-width="3"/>'
        f'<text x="{ex:.1f}" y="{ey + 5:.1f}" text-anchor="middle" '
        f'font-family="{FONT_SANS}" font-size="13" font-weight="800" fill="#14532D">EXIT</text>'
    )

    callout_boxes: list[_BBox] = []
    obstacle_boxes = [
        _BBox(
            _px(o.x, o.y + o.h, spec.height_m)[0],
            _px(o.x, o.y + o.h, spec.height_m)[1],
            _px(o.x, o.y + o.h, spec.height_m)[0] + o.w * SCALE,
            _px(o.x, o.y + o.h, spec.height_m)[1] + o.h * SCALE,
        )
        for o in spec.obstacles
    ]
    endpoint_boxes = [
        _BBox(sx - cart_r_px, sy - cart_r_px, sx + cart_r_px, sy + cart_r_px),
        _BBox(ex - cart_r_px, ey - cart_r_px, ex + cart_r_px, ey + cart_r_px),
    ]
    callout_overlaps = 0
    out_of_bounds = 0

    if mode is RenderMode.CALLOUT:
        for c in spec.callouts:
            cx1, cy1 = _px(c.x1, c.y1, spec.height_m)
            cx2, cy2 = _px(c.x2, c.y2, spec.height_m)
            dx, dy = cx2 - cx1, cy2 - cy1
            dist = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / dist, dx / dist
            off_px = c.offset * SCALE
            ax1, ay1 = cx1 + nx * off_px, cy1 + ny * off_px
            ax2, ay2 = cx2 + nx * off_px, cy2 + ny * off_px
            parts.append(
                f'<line x1="{ax1:.1f}" y1="{ay1:.1f}" x2="{ax2:.1f}" y2="{ay2:.1f}" '
                f'stroke="#0284C7" stroke-width="2" '
                f'marker-start="url(#dim)" marker-end="url(#dim)"/>'
            )
            mx, my = (ax1 + ax2) / 2.0, (ay1 + ay2) / 2.0
            box = _BBox(mx - 28.0, my - 11.0, mx + 28.0, my + 11.0)
            if (
                any(box.overlaps(prev, pad=2.0) for prev in callout_boxes)
                or any(box.overlaps(ob, pad=0.0) for ob in obstacle_boxes)
                or any(box.overlaps(ep, pad=0.0) for ep in endpoint_boxes)
            ):
                callout_overlaps += 1
            if box.x1 < 10 or box.y1 < 50 or box.x2 > w_px - 10 or box.y2 > h_px - 10:
                out_of_bounds += 1
            callout_boxes.append(box)
            parts.append(
                f'<rect x="{box.x1:.1f}" y="{box.y1:.1f}" width="56" height="22" rx="4" '
                f'fill="#FFFFFF" stroke="#0284C7" stroke-width="1.2"/>'
                f'<text x="{mx:.1f}" y="{my + 4:.1f}" text-anchor="middle" '
                f'font-family="{FONT_MONO}" font-size="12" font-weight="700" '
                f'fill="#0369A1">{_escape_xml(c.text)}</text>'
            )

    if show_overlay and oracle_res is not None:
        if oracle_res.passed and oracle_res.path:
            pts_str = " ".join(
                f"{_px(px, py, spec.height_m)[0]:.1f},{_px(px, py, spec.height_m)[1]:.1f}"
                for px, py in oracle_res.path
            )
            parts.append(
                f'<polyline points="{pts_str}" fill="none" stroke="#16A34A" '
                f'stroke-opacity="0.28" stroke-width="{spec.cart_width_m * SCALE:.1f}" '
                f'stroke-linecap="round" stroke-linejoin="round"/>'
                f'<polyline points="{pts_str}" fill="none" stroke="#15803D" '
                f'stroke-width="3" stroke-dasharray="8,5"/>'
            )
        elif not oracle_res.passed and spec.violation_zone is not None:
            vx, vy, vr = spec.violation_zone
            pvx, pvy = _px(vx, vy, spec.height_m)
            parts.append(
                f'<circle cx="{pvx:.1f}" cy="{pvy:.1f}" r="{vr * SCALE:.1f}" '
                f'fill="#EF4444" fill-opacity="0.22" stroke="#DC2626" '
                f'stroke-width="3" stroke-dasharray="8,4"/>'
            )

    verdict_badge = ""
    if show_overlay and oracle_res is not None:
        v_col = "#15803D" if oracle_res.passed else "#DC2626"
        v_txt = (
            "ORACLE: PASS (CLEAR)"
            if oracle_res.passed
            else _escape_xml(f"ORACLE: FAIL ({spec.violation_note})")
        )
        verdict_badge = (
            f'<text x="{w_px - MARGIN_X:.1f}" y="38" text-anchor="end" '
            f'font-family="{FONT_SANS}" font-size="15" font-weight="800" '
            f'fill="{v_col}">{v_txt}</text>'
        )

    mode_label = "Grid: 1.0m" if mode is RenderMode.GRID_ONLY else "Grid: 1.0m | Callouts: ON"
    header = (
        f'<text x="{MARGIN_X:.1f}" y="38" font-family="{FONT_SANS}" '
        f'font-size="16" font-weight="700" fill="#0F172A">'
        f"Facility Blueprint ({spec.width_m:.0f}m x {spec.height_m:.0f}m) | "
        f"Cart Diameter: {spec.cart_width_m:.2f}m | {mode_label}</text>"
        f"{verdict_badge}"
    )

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_px}" height="{h_px}" '
        f'viewBox="0 0 {w_px} {h_px}">\n'
        f"  <defs>\n"
        f'    <marker id="dim" viewBox="0 0 10 10" refX="5" refY="5" '
        f'markerWidth="6" markerHeight="6" orient="auto">\n'
        f'      <circle cx="5" cy="5" r="3" fill="#0284C7"/>\n'
        f"    </marker>\n"
        f"  </defs>\n"
        f'  <rect width="{w_px}" height="{h_px}" fill="#FFFFFF"/>\n'
        f"  {header}\n"
        f"  {''.join(parts)}\n"
        f"</svg>"
    )

    audit = LayoutAudit(
        passed=(callout_overlaps == 0 and out_of_bounds == 0),
        callout_overlaps=callout_overlaps,
        out_of_bounds=out_of_bounds,
    )
    return svg, audit


def render_blueprint_png_bytes(
    spec: BlueprintSpec,
    *,
    mode: RenderMode = RenderMode.CALLOUT,
    oracle_res: OracleResult | None = None,
    show_overlay: bool = False,
) -> tuple[bytes, LayoutAudit]:
    svg, audit = render_blueprint_svg(
        spec, mode=mode, oracle_res=oracle_res, show_overlay=show_overlay
    )
    return resvg_py.svg_to_bytes(svg_string=svg), audit


def write_blueprint_png(
    spec: BlueprintSpec,
    out_path: Path,
    *,
    mode: RenderMode = RenderMode.CALLOUT,
    oracle_res: OracleResult | None = None,
    show_overlay: bool = False,
) -> LayoutAudit:
    png_bytes, audit = render_blueprint_png_bytes(
        spec, mode=mode, oracle_res=oracle_res, show_overlay=show_overlay
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(png_bytes)
    return audit
