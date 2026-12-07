"""Vector SVG renderer for entrance group plans and cable schematics (Рис. 1)."""

from __future__ import annotations

import math
from typing import Any
from xml.sax.saxutils import escape

from app.services.cabling import CablingPlan
from app.services.geometry import PedestalInstance, PlanScene


def _arc_path(cx: float, cy: float, r: float, a1_deg: float, a2_deg: float) -> str:
    """Build SVG arc path in screen coords where Y is flipped (-cy)."""
    a1 = math.radians(a1_deg)
    a2 = math.radians(a2_deg)
    x1 = cx + r * math.cos(a1)
    y1 = -(cy + r * math.sin(a1))
    x2 = cx + r * math.cos(a2)
    y2 = -(cy + r * math.sin(a2))
    # Choose sweep flag in flipped Y coordinates
    diff = (a2_deg - a1_deg) % 360.0
    sweep = 0 if 0 < diff <= 180.0 else 1
    return f"M {x1:.1f},{y1:.1f} A {r:.1f},{r:.1f} 0 0,{sweep} {x2:.1f},{y2:.1f}"


def _render_pedestal(ped: PedestalInstance) -> list[str]:
    out: list[str] = []
    cx = ped.cx_mm
    cy = -ped.cy_mm
    w = ped.width_mm
    l = ped.length_mm

    if ped.shape == "custom_cad" and ped.custom_contour:
        cc = ped.custom_contour
        for x1, y1, x2, y2 in cc.get("lines", []):
            out.append(f'<line x1="{cx + x1:.1f}" y1="{cy - y1:.1f}" x2="{cx + x2:.1f}" y2="{cy - y2:.1f}" stroke="#0F172A" stroke-width="4"/>')
        for poly in cc.get("polylines", []):
            pts = " ".join(f"{cx + px:.1f},{cy - py:.1f}" for px, py in poly)
            out.append(f'<polyline points="{pts}" fill="none" stroke="#0F172A" stroke-width="4"/>')
        for ccx, ccy, cr in cc.get("circles", []):
            out.append(f'<circle cx="{cx + ccx:.1f}" cy="{cy - ccy:.1f}" r="{cr:.1f}" fill="none" stroke="#0F172A" stroke-width="3"/>')
    elif ped.shape == "round_column":
        r = w / 2.0
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="#FFFFFF" stroke="#0F172A" stroke-width="5"/>')
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r * 0.72:.1f}" fill="none" stroke="#64748B" stroke-width="2.5" stroke-dasharray="10,6"/>')
    elif ped.shape == "oval":
        rx = w / 2.0
        out.append(f'<rect x="{cx - rx:.1f}" y="{cy - l / 2.0:.1f}" width="{w:.1f}" height="{l:.1f}" rx="{rx:.1f}" ry="{rx:.1f}" fill="#FFFFFF" stroke="#0F172A" stroke-width="5"/>')
    else:
        ch = min(22.0, w * 0.14)
        x0, x1 = cx - w / 2.0, cx + w / 2.0
        y0, y1 = cy - l / 2.0, cy + l / 2.0
        d = f"M {x0 + ch},{y0} L {x1 - ch},{y0} L {x1},{y0 + ch} L {x1},{y1 - ch} L {x1 - ch},{y1} L {x0 + ch},{y1} L {x0},{y1 - ch} L {x0},{y0 + ch} Z"
        out.append(f'<path d="{d}" fill="#FFFFFF" stroke="#0F172A" stroke-width="5"/>')

    # Mount holes
    for mh in ped.mount_holes:
        mx = mh["x_mm"]
        my = -mh["y_mm"]
        mr = max(8.0, mh["diameter_mm"] / 2.0)
        out.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="{mr:.1f}" fill="#FFFFFF" stroke="#64748B" stroke-width="2.5"/>')

    # Cable entry ports
    for ce in ped.cable_entries:
        ex = ce["x_mm"]
        ey = -ce["y_mm"]
        er = max(10.0, ce["diameter_mm"] / 2.0)
        out.append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="{er:.1f}" fill="#FEE2E2" stroke="#DC2626" stroke-width="3"/>')

    # Entry / Exit device icons
    if ped.entry_devices:
        iy = cy - l / 2.0 + 35.0
        out.append(f'<rect x="{cx - 42:.1f}" y="{iy - 22:.1f}" width="84" height="44" rx="6" fill="#DBEAFE" stroke="#1D4ED8" stroke-width="3"/>')
        out.append(f'<text x="{cx:.1f}" y="{iy + 8:.1f}" text-anchor="middle" font-family="Arial, Liberation Sans, sans-serif" font-size="22" font-weight="700" fill="#1E3A8A">ID</text>')
    if ped.exit_devices:
        iy = cy + l / 2.0 - 35.0
        out.append(f'<rect x="{cx - 42:.1f}" y="{iy - 22:.1f}" width="84" height="44" rx="6" fill="#DCFCE7" stroke="#15803D" stroke-width="3"/>')
        out.append(f'<text x="{cx:.1f}" y="{iy + 8:.1f}" text-anchor="middle" font-family="Arial, Liberation Sans, sans-serif" font-size="22" font-weight="700" fill="#14532D">ID</text>')

    # Label badge
    out.append(
        f'<text x="{cx:.1f}" y="{cy - l / 2.0 - 24:.1f}" text-anchor="middle" '
        f'font-family="Arial, Liberation Sans, sans-serif" font-size="52" font-weight="700" fill="#0F172A">{escape(ped.label)}</text>'
    )
    return out


def render_plan_svg(scene: PlanScene, theme: str = "print") -> str:
    """Render the entrance group floorplan with ГОСТ dimension chains and optional cable routing."""
    w = max(scene.opening_width_mm, 1000.0)
    max_half_len = max((u.length_mm / 2.0 for u in scene.units), default=600.0)
    y_min_cad = -(max_half_len + 900.0)
    y_max_cad = max_half_len + 980.0
    pad_x = 560.0

    vb_x = -pad_x
    vb_y = -y_max_cad
    vb_w = w + pad_x * 2
    vb_h = y_max_cad - y_min_cad

    parts: list[str] = [
        '<defs>'
        '<pattern id="wallHatch" width="40" height="40" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">'
        '<line x1="0" y1="0" x2="0" y2="40" stroke="#94A3B8" stroke-width="6"/>'
        '</pattern>'
        '</defs>'
    ]
    bg_fill = "#FFFFFF" if theme == "print" else "#F8FAFC"
    parts.append(f'<rect x="{vb_x:.1f}" y="{vb_y:.1f}" width="{vb_w:.1f}" height="{vb_h:.1f}" fill="{bg_fill}"/>')

    # Left & Right structural walls
    wall_t = 220.0
    wall_y0 = -(max_half_len + 500.0)
    wall_h = (max_half_len + 500.0) * 2
    parts.append(f'<rect x="{-wall_t:.1f}" y="{wall_y0:.1f}" width="{wall_t:.1f}" height="{wall_h:.1f}" fill="url(#wallHatch)" stroke="#0F172A" stroke-width="6"/>')
    parts.append(f'<rect x="{w:.1f}" y="{wall_y0:.1f}" width="{wall_t:.1f}" height="{wall_h:.1f}" fill="url(#wallHatch)" stroke="#0F172A" stroke-width="6"/>')

    # Units (receptions, wall steps, equipment)
    for u in scene.units:
        if u.item.item_kind == "reception":
            rx = u.x_start_mm
            ry = -(u.cy_mm + u.length_mm / 2.0)
            parts.append(
                f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{u.width_mm:.1f}" height="{u.length_mm:.1f}" '
                f'fill="#FEF3C7" stroke="#92400E" stroke-width="5"/>'
            )
            parts.append(
                f'<text x="{rx + u.width_mm / 2.0:.1f}" y="{-u.cy_mm:.1f}" text-anchor="middle" '
                f'font-family="Arial, Liberation Sans, sans-serif" font-size="68" font-weight="700" fill="#78350F">Стойка ресепшн</text>'
            )
            if scene.psu_niche_box:
                nb = scene.psu_niche_box
                parts.append(
                    f'<rect x="{nb["x"]:.1f}" y="{-(nb["y"] + nb["h"]):.1f}" width="{nb["w"]:.1f}" height="{nb["h"]:.1f}" '
                    f'fill="#FFEDD5" stroke="#EA580C" stroke-width="4" stroke-dasharray="20,12"/>'
                )
                parts.append(
                    f'<text x="{nb["cx"]:.1f}" y="{-nb["cy"] + 15:.1f}" text-anchor="middle" '
                    f'font-family="Arial, Liberation Sans, sans-serif" font-size="40" font-weight="700" fill="#9A3412">Ниша БП</text>'
                )
            continue

        if u.item.item_kind == "wall_step":
            wx = u.x_start_mm
            wy = -(u.cy_mm + u.length_mm / 2.0)
            parts.append(
                f'<rect x="{wx:.1f}" y="{wy:.1f}" width="{u.width_mm:.1f}" height="{u.length_mm:.1f}" '
                f'fill="url(#wallHatch)" stroke="#0F172A" stroke-width="5"/>'
            )
            continue

        # Swing arcs (dashed)
        for arc in u.swing_arcs:
            d = _arc_path(arc["cx"], arc["cy"], arc["radius"], arc["start_deg"], arc["end_deg"])
            parts.append(f'<path d="{d}" fill="none" stroke="#16A34A" stroke-width="4" stroke-dasharray="24,16"/>')

        # Barrier arms / gate leaves / railings
        for lf in u.barrier_leaves:
            th = lf.get("thickness", 24.0)
            col = "#475569" if lf.get("is_railing") else "#334155"
            parts.append(
                f'<line x1="{lf["x1"]:.1f}" y1="{-lf["y1"]:.1f}" x2="{lf["x2"]:.1f}" y2="{-lf["y2"]:.1f}" '
                f'stroke="{col}" stroke-width="{th:.1f}" stroke-linecap="round"/>'
            )

        # Pedestals
        for ped in u.pedestals:
            parts.extend(_render_pedestal(ped))

        # Entry / Exit flow arrows through passage lanes
        for px in u.passage_centers_x:
            # ВХОД (top -> down in SVG)
            ay_top = -(max_half_len + 420.0)
            ay_mid_top = -(max_half_len + 120.0)
            parts.append(f'<line x1="{px:.1f}" y1="{ay_top:.1f}" x2="{px:.1f}" y2="{ay_mid_top:.1f}" stroke="#16A34A" stroke-width="8"/>')
            parts.append(f'<polygon points="{px:.1f},{ay_mid_top + 45:.1f} {px - 28:.1f},{ay_mid_top - 25:.1f} {px + 28:.1f},{ay_mid_top - 25:.1f}" fill="#16A34A"/>')
            # ВЫХОД (bottom -> up in SVG)
            ay_bot = max_half_len + 420.0
            ay_mid_bot = max_half_len + 120.0
            parts.append(f'<line x1="{px:.1f}" y1="{ay_bot:.1f}" x2="{px:.1f}" y2="{ay_mid_bot:.1f}" stroke="#DC2626" stroke-width="8"/>')
            parts.append(f'<polygon points="{px:.1f},{ay_mid_bot - 45:.1f} {px - 28:.1f},{ay_mid_bot + 25:.1f} {px + 28:.1f},{ay_mid_bot + 25:.1f}" fill="#DC2626"/>')

    # ВХОД / ВЫХОД captions
    parts.append(
        f'<text x="{w / 2.0:.1f}" y="{-(max_half_len + 540.0):.1f}" text-anchor="middle" '
        f'font-family="Arial, Liberation Sans, sans-serif" font-size="95" font-weight="700" fill="#16A34A">ВХОД</text>'
    )
    parts.append(
        f'<text x="{w / 2.0:.1f}" y="{(max_half_len + 620.0):.1f}" text-anchor="middle" '
        f'font-family="Arial, Liberation Sans, sans-serif" font-size="95" font-weight="700" fill="#DC2626">ВЫХОД</text>'
    )

    # Optional cable routing overlay on the floorplan
    if scene.show_cabling and scene.cable_routes:
        for idx_r, rt in enumerate(scene.cable_routes):
            pts_str = " ".join(f"{px:.1f},{-py:.1f}" for px, py in rt["points"])
            parts.append(
                f'<polyline points="{pts_str}" fill="none" stroke="{rt["color"]}" stroke-width="6" stroke-opacity="0.85"/>'
            )
        # Group cable tags near each pedestal entry
        by_pos: dict[tuple[int, int], list[tuple[str, str]]] = {}
        for rt in scene.cable_routes:
            key = (round(rt["end_x"] / 10) * 10, round(rt["end_y"] / 10) * 10)
            by_pos.setdefault(key, []).append((rt["tag"], rt["color"]))
        for (ex, ey), tag_list in by_pos.items():
            label = ", ".join(t for t, _ in tag_list)
            bw = max(90, len(label) * 24 + 24)
            bx = ex - bw / 2.0
            by = -ey + (38.0 if ey >= 0 else -78.0)
            parts.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="44" rx="6" fill="#FFFFFF" stroke="#DC2626" stroke-width="3"/>')
            parts.append(f'<text x="{ex:.1f}" y="{by + 30:.1f}" text-anchor="middle" font-family="Arial, Liberation Sans, sans-serif" font-size="28" font-weight="700" fill="#991B1B">{escape(label)}</text>')

    # Dimension chains (ГОСТ style)
    for dim in scene.dimensions:
        x1, x2 = dim["x1"], dim["x2"]
        dy = -dim["y"]
        tier = dim["tier"]
        col = "#DC2626" if tier == 3 else ("#2563EB" if tier == 2 else "#475569")
        ext_start = -(max_half_len + 80.0) if dy > 0 else (max_half_len + 80.0)
        parts.append(f'<line x1="{x1:.1f}" y1="{ext_start:.1f}" x2="{x1:.1f}" y2="{dy + (30 if dy > 0 else -30):.1f}" stroke="{col}" stroke-width="2.5"/>')
        parts.append(f'<line x1="{x2:.1f}" y1="{ext_start:.1f}" x2="{x2:.1f}" y2="{dy + (30 if dy > 0 else -30):.1f}" stroke="{col}" stroke-width="2.5"/>')
        parts.append(f'<line x1="{x1:.1f}" y1="{dy:.1f}" x2="{x2:.1f}" y2="{dy:.1f}" stroke="{col}" stroke-width="4"/>')
        # Tick slashes
        parts.append(f'<line x1="{x1 - 18:.1f}" y1="{dy + 18:.1f}" x2="{x1 + 18:.1f}" y2="{dy - 18:.1f}" stroke="{col}" stroke-width="4"/>')
        parts.append(f'<line x1="{x2 - 18:.1f}" y1="{dy + 18:.1f}" x2="{x2 + 18:.1f}" y2="{dy - 18:.1f}" stroke="{col}" stroke-width="4"/>')
        fsize = 64 if tier == 3 else (54 if tier == 2 else 44)
        parts.append(
            f'<text x="{(x1 + x2) / 2.0:.1f}" y="{dy - 16:.1f}" text-anchor="middle" '
            f'font-family="Arial, Liberation Sans, sans-serif" font-size="{fsize}" font-weight="700" fill="{col}">{escape(dim["label"])}</text>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{int(900 * vb_h / vb_w)}" '
        f'viewBox="{vb_x:.1f} {vb_y:.1f} {vb_w:.1f} {vb_h:.1f}">'
        + "".join(parts)
        + "</svg>"
    )


def render_cables_schematic_svg(scene: PlanScene, cabling: CablingPlan) -> str:
    """Render schematic diagram 'Кабельные линии (Рис. 1)' with framed tag flags and bundle collectors."""
    equip_units = [
        u for u in scene.units
        if u.item.item_kind == "equipment" and u.equipment and u.equipment["category"] != "railing"
    ]
    n_units = max(len(equip_units), 1)
    width = max(1100, n_units * 220 + 380)
    height = 680

    parts: list[str] = [
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#FFFFFF"/>',
    ]

    # Place simplified top-down equipment icons at bottom row (y = 510)
    unit_x_map: dict[str, float] = {}
    start_x = 120.0
    step_x = (width - 420.0) / max(n_units, 1)

    for idx, u in enumerate(equip_units):
        ux = start_x + idx * step_x + step_x * 0.35
        uy = 510.0
        unit_x_map[u.unit_tag] = ux
        eq = u.equipment
        assert eq is not None
        if eq["category"] in ("swing_gate", "antipanic_barrier"):
            parts.append(f'<circle cx="{ux:.1f}" cy="{uy:.1f}" r="22" fill="#F8FAFC" stroke="#0F172A" stroke-width="2"/>')
            parts.append(f'<line x1="{ux + 22:.1f}" y1="{uy:.1f}" x2="{ux + 95:.1f}" y2="{uy:.1f}" stroke="#0F172A" stroke-width="5"/>')
            parts.append(f'<circle cx="{ux:.1f}" cy="{uy:.1f}" r="5" fill="#DC2626"/>')
        else:
            parts.append(f'<rect x="{ux - 22:.1f}" y="{uy - 75:.1f}" width="44" height="150" rx="8" fill="#F8FAFC" stroke="#0F172A" stroke-width="2"/>')
            parts.append(f'<line x1="{ux + 22:.1f}" y1="{uy:.1f}" x2="{ux + 85:.1f}" y2="{uy:.1f}" stroke="#0F172A" stroke-width="5"/>')
            parts.append(f'<circle cx="{ux:.1f}" cy="{uy - 55:.1f}" r="5" fill="#DC2626"/>')
            parts.append(f'<circle cx="{ux:.1f}" cy="{uy + 55:.1f}" r="5" fill="#DC2626"/>')

        parts.append(
            f'<text x="{ux:.1f}" y="{uy + 108:.1f}" text-anchor="middle" '
            f'font-family="Arial, Liberation Sans, sans-serif" font-size="16" font-weight="700" fill="#0F172A">{escape(u.unit_tag)}</text>'
        )
        parts.append(
            f'<text x="{ux:.1f}" y="{uy + 126:.1f}" text-anchor="middle" '
            f'font-family="Arial, Liberation Sans, sans-serif" font-size="11" fill="#475569">{escape(eq["brand"])}</text>'
        )

    # Right-side bundle collector nodes (grouped by source_node)
    bundles = cabling.bundle_summaries
    collector_x = width - 250.0
    collector_positions: dict[tuple[str, str], tuple[float, float]] = {}
    top_y = 75.0
    gap_y = min(105.0, 360.0 / max(len(bundles), 1))

    for b_i, b in enumerate(bundles):
        cy = top_y + b_i * gap_y
        collector_positions[(b["source_node"], b["cable_type"])] = (collector_x, cy)
        # Bundle ring ellipse
        parts.append(f'<ellipse cx="{collector_x - 38:.1f}" cy="{cy:.1f}" rx="18" ry="26" fill="none" stroke="#334155" stroke-width="1.6"/>')
        parts.append(
            f'<text x="{collector_x - 10:.1f}" y="{cy - 4:.1f}" font-family="Arial, Liberation Sans, sans-serif" '
            f'font-size="12" font-weight="700" fill="#0F172A">{escape(str(b["count"]) + "x " + b["cable_type"])}</text>'
        )
        parts.append(
            f'<text x="{collector_x - 10:.1f}" y="{cy + 13:.1f}" font-family="Arial, Liberation Sans, sans-serif" '
            f'font-size="11" fill="#475569">{escape(b["source_node"])}</text>'
        )

    # Draw orthogonal cable lines & framed tag flags
    for c_i, c in enumerate(cables_no_inter := [cb for cb in cabling.cables if cb.system != "INTER"]):
        ux = unit_x_map.get(c.target_unit, 150.0)
        cx, cy = collector_positions.get((c.source_node, c.cable_type), (collector_x, 120.0))
        # Stagger horizontal bus Y and takeoff X slightly so parallel lines never overlap
        bus_y = cy + ((c_i % 5) - 2) * 8.0
        takeoff_x = ux + ((c_i % 4) - 1.5) * 9.0
        start_y = 455.0 if (c_i % 2 == 0) else 565.0
        if start_y > 500:
            # route down slightly then around to bus
            mid_y = 600.0 + (c_i % 4) * 10.0
            pts = f"{takeoff_x:.1f},{start_y:.1f} {takeoff_x:.1f},{mid_y:.1f} {ux + 115:.1f},{mid_y:.1f} {ux + 115:.1f},{bus_y:.1f} {cx - 38:.1f},{bus_y:.1f}"
        else:
            pts = f"{takeoff_x:.1f},{start_y:.1f} {takeoff_x:.1f},{bus_y:.1f} {cx - 38:.1f},{bus_y:.1f}"
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{c.color}" stroke-width="2"/>')

        # Framed tag flag along horizontal segment
        flag_x = ux + 45.0 + (c_i % 3) * 52.0
        flag_y = bus_y - 11.0
        fw = max(36.0, len(c.tag) * 8.5 + 10.0)
        parts.append(f'<rect x="{flag_x:.1f}" y="{flag_y:.1f}" width="{fw:.1f}" height="20" rx="2" fill="#FFFFFF" stroke="{c.color}" stroke-width="1.4"/>')
        parts.append(
            f'<text x="{flag_x + fw / 2.0:.1f}" y="{flag_y + 14:.1f}" text-anchor="middle" '
            f'font-family="Arial, Liberation Sans, sans-serif" font-size="11" font-weight="700" fill="#0F172A">{escape(c.tag)}</text>'
        )

    # Inter-pedestal jumpers drawn directly between units
    for cb in cabling.cables:
        if cb.system == "INTER":
            ux = unit_x_map.get(cb.target_unit, 200.0)
            parts.append(f'<polyline points="{ux:.1f},510 {ux + 70:.1f},510" fill="none" stroke="#2563EB" stroke-width="2.5" stroke-dasharray="6,3"/>')
            parts.append(f'<rect x="{ux + 10:.1f}" y="476" width="58" height="20" fill="#FFFFFF" stroke="#2563EB" stroke-width="1.3"/>')
            parts.append(f'<text x="{ux + 39:.1f}" y="490" text-anchor="middle" font-family="Arial, Liberation Sans, sans-serif" font-size="11" font-weight="700" fill="#1D4ED8">{escape(cb.tag)}</text>')

    if not cables_no_inter:
        parts.append(
            f'<text x="{width / 2:.1f}" y="260" text-anchor="middle" font-family="Arial, Liberation Sans, sans-serif" '
            f'font-size="16" fill="#64748B">Кабельные линии отсутствуют (добавьте активное оборудование)</text>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
        + "".join(parts)
        + "</svg>"
    )
