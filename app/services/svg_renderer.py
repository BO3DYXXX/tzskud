"""Vector SVG renderer for entrance group plans and cable schematics (Рис. 1)."""

from __future__ import annotations

import math
from typing import Any
from xml.sax.saxutils import escape

from app.services.cabling import CablingPlan
from app.services.geometry import PedestalInstance, PlacedUnitGeometry, PlanScene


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


def _render_pedestal(
    ped: PedestalInstance,
    dx: float = 0.0,
    dy: float = 0.0,
    show_label: bool = True,
) -> list[str]:
    out: list[str] = []
    cx = ped.cx_mm + dx
    cy = -(ped.cy_mm + dy)
    w = ped.width_mm
    l = ped.length_mm

    cc = ped.custom_contour
    sx = -1.0 if getattr(ped, "mirror_x", False) else 1.0

    if ped.shape == "custom_cad" and cc:
        for poly in cc.get("fill_polygons", []):
            if poly:
                pts = " ".join(f"{cx + sx * px:.1f},{cy - py:.1f}" for px, py in poly)
                out.append(f'<polygon points="{pts}" fill="#FFFFFF" stroke="none"/>')
        for x1, y1, x2, y2 in cc.get("detail_lines", []):
            out.append(
                f'<line x1="{cx + sx * x1:.1f}" y1="{cy - y1:.1f}" '
                f'x2="{cx + sx * x2:.1f}" y2="{cy - y2:.1f}" stroke="#64748B" stroke-width="2.0"/>'
            )
        for poly in cc.get("detail_polylines", []):
            if poly:
                pts = " ".join(f"{cx + sx * px:.1f},{cy - py:.1f}" for px, py in poly)
                out.append(f'<polyline points="{pts}" fill="none" stroke="#64748B" stroke-width="2.0"/>')
        for poly in cc.get("polylines", []):
            if poly:
                pts = " ".join(f"{cx + sx * px:.1f},{cy - py:.1f}" for px, py in poly)
                out.append(f'<polyline points="{pts}" fill="none" stroke="#0F172A" stroke-width="3.2"/>')
        for x1, y1, x2, y2 in cc.get("lines", []):
            out.append(
                f'<line x1="{cx + sx * x1:.1f}" y1="{cy - y1:.1f}" '
                f'x2="{cx + sx * x2:.1f}" y2="{cy - y2:.1f}" stroke="#0F172A" stroke-width="3.2"/>'
            )
        for ccx, ccy, cr in cc.get("circles", []):
            out.append(f'<circle cx="{cx + sx * ccx:.1f}" cy="{cy - ccy:.1f}" r="{cr:.1f}" fill="none" stroke="#0F172A" stroke-width="2.8"/>')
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
        mx = mh["x_mm"] + dx
        my = -(mh["y_mm"] + dy)
        d = float(mh.get("diameter_mm", 14.0))
        mr = max(4.5, d / 2.0)
        slot = float(mh.get("slot_length_mm", 0.0))
        if slot > 0:
            slot_dir = mh.get("slot_dir")
            is_horiz = (slot_dir == "x") if slot_dir in ("x", "y") else (slot >= 40.0)
            sw = max(mr * 2.0, slot) if is_horiz else mr * 2.0
            sh = mr * 2.0 if is_horiz else max(mr * 2.0, slot)
            out.append(
                f'<rect x="{mx - sw / 2.0:.1f}" y="{my - sh / 2.0:.1f}" width="{sw:.1f}" height="{sh:.1f}" '
                f'rx="{mr:.1f}" fill="#FFFFFF" stroke="#64748B" stroke-width="2.5"/>'
            )
        else:
            out.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="{mr:.1f}" fill="#FFFFFF" stroke="#64748B" stroke-width="2.5"/>')

    # Cable entry ports
    for ce in ped.cable_entries:
        ex = ce["x_mm"] + dx
        ey = -(ce["y_mm"] + dy)
        er = max(7.0, float(ce.get("diameter_mm", 20.0)) / 2.0)
        out.append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="{er:.1f}" fill="#FEE2E2" stroke="#DC2626" stroke-width="3"/>')
        out.append(f'<line x1="{ex - er - 4:.1f}" y1="{ey:.1f}" x2="{ex + er + 4:.1f}" y2="{ey:.1f}" stroke="#DC2626" stroke-width="1.4"/>')
        out.append(f'<line x1="{ex:.1f}" y1="{ey - er - 4:.1f}" x2="{ex:.1f}" y2="{ey + er + 4:.1f}" stroke="#DC2626" stroke-width="1.4"/>')

    # Center ID reader badge over primary cabinet/post body when custom_contour has fill_polygons
    id_cx = cx
    if cc and cc.get("fill_polygons"):
        first_poly = cc["fill_polygons"][0]
        if first_poly:
            poly_xs = [cx + sx * px for px, _ in first_poly]
            id_cx = (min(poly_xs) + max(poly_xs)) / 2.0

    # Entry / Exit device icons
    if ped.entry_devices:
        iy = cy - l / 2.0 + 35.0
        out.append(f'<rect x="{id_cx - 42:.1f}" y="{iy - 22:.1f}" width="84" height="44" rx="6" fill="#DBEAFE" stroke="#1D4ED8" stroke-width="3"/>')
        out.append(f'<text x="{id_cx:.1f}" y="{iy + 8:.1f}" text-anchor="middle" font-family="Arial, Liberation Sans, sans-serif" font-size="22" font-weight="700" fill="#1E3A8A">ID</text>')
    if ped.exit_devices:
        iy = cy + l / 2.0 - 35.0
        out.append(f'<rect x="{id_cx - 42:.1f}" y="{iy - 22:.1f}" width="84" height="44" rx="6" fill="#DCFCE7" stroke="#15803D" stroke-width="3"/>')
        out.append(f'<text x="{id_cx:.1f}" y="{iy + 8:.1f}" text-anchor="middle" font-family="Arial, Liberation Sans, sans-serif" font-size="22" font-weight="700" fill="#14532D">ID</text>')

    # Label badge
    if show_label:
        out.append(
            f'<text x="{cx:.1f}" y="{cy - l / 2.0 - 24:.1f}" text-anchor="middle" '
            f'font-family="Arial, Liberation Sans, sans-serif" font-size="52" font-weight="700" fill="#0F172A">{escape(ped.label)}</text>'
        )
    return out


def _render_unit_equipment(
    u: PlacedUnitGeometry,
    dx: float = 0.0,
    dy: float = 0.0,
    include_swing_arcs: bool = True,
    show_ped_labels: bool = True,
) -> list[str]:
    """Render a placed equipment unit's swing arcs, barrier leaves, and pedestals shifted by (dx, dy) mm."""
    out: list[str] = []
    if include_swing_arcs:
        for arc in u.swing_arcs:
            d = _arc_path(arc["cx"] + dx, arc["cy"] + dy, arc["radius"], arc["start_deg"], arc["end_deg"])
            out.append(f'<path d="{d}" fill="none" stroke="#16A34A" stroke-width="4" stroke-dasharray="24,16"/>')

    for lf in u.barrier_leaves:
        th = lf.get("thickness", 24.0)
        col = "#475569" if lf.get("is_railing") else "#334155"
        out.append(
            f'<line x1="{lf["x1"] + dx:.1f}" y1="{-(lf["y1"] + dy):.1f}" '
            f'x2="{lf["x2"] + dx:.1f}" y2="{-(lf["y2"] + dy):.1f}" '
            f'stroke="{col}" stroke-width="{th:.1f}" stroke-linecap="round"/>'
        )

    for ped in u.pedestals:
        out.extend(_render_pedestal(ped, dx=dx, dy=dy, show_label=show_ped_labels))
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

        # Equipment (swing arcs, barrier leaves, pedestals)
        parts.extend(_render_unit_equipment(u, include_swing_arcs=True, show_ped_labels=True))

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
    """Render schematic diagram 'Кабельные линии (Рис. 1)' in 1:1 mm CAD coordinates using identical equipment contours."""
    equip_units = [
        u for u in scene.units
        if u.item.item_kind == "equipment" and u.equipment and u.equipment["category"] != "railing"
    ]
    unit_gap = 420.0
    x_cursor = 0.0
    unit_shift: dict[str, tuple[float, float, float, float, float]] = {}
    unit_order: dict[str, int] = {}
    equip_parts: list[str] = []
    caption_parts: list[str] = []

    min_x = 0.0
    max_x = 0.0
    min_y = 0.0
    max_y = 0.0

    for u_idx, u in enumerate(equip_units):
        dx_u = x_cursor - u.x_start_mm
        dy_u = -u.cy_mm
        schem_x0 = u.x_start_mm + dx_u
        schem_x1 = u.x_end_mm + dx_u
        u_half_len = u.length_mm / 2.0
        unit_shift[u.unit_tag] = (dx_u, dy_u, schem_x0, schem_x1, u_half_len)
        unit_order[u.unit_tag] = u_idx

        equip_parts.extend(
            _render_unit_equipment(u, dx=dx_u, dy=dy_u, include_swing_arcs=False, show_ped_labels=True)
        )
        eq = u.equipment
        assert eq is not None
        caption_parts.append(
            f'<text x="{(schem_x0 + schem_x1) / 2.0:.1f}" y="{u_half_len + 75.0:.1f}" text-anchor="middle" '
            f'font-family="Arial, Liberation Sans, sans-serif" font-size="36" fill="#475569">{escape(eq["brand"])}</text>'
        )
        min_x = min(min_x, schem_x0)
        max_x = max(max_x, schem_x1)
        min_y = min(min_y, -(u_half_len + 90.0))
        max_y = max(max_y, u_half_len + 110.0)
        x_cursor = schem_x1 + unit_gap

    max_half_len = max((u.length_mm / 2.0 for u in equip_units), default=450.0)
    cables_no_inter = [cb for cb in cabling.cables if cb.system != "INTER"]
    inter_cables = [cb for cb in cabling.cables if cb.system == "INTER"]

    # Classify each non-INTER cable as routing UP or DOWN from its exact cable entry port
    unit_cable_counts: dict[str, int] = {}
    classified: list[dict[str, Any]] = []
    for c in cables_no_inter:
        dx_u, dy_u, schem_x0, schem_x1, u_half_len = unit_shift.get(
            c.target_unit, (0.0, 0.0, 0.0, 400.0, max_half_len)
        )
        ex = c.entry_x_mm + dx_u
        ey_cad = c.entry_y_mm + dy_u
        ey_svg = -ey_cad
        c_idx_in_unit = unit_cable_counts.get(c.target_unit, 0)
        unit_cable_counts[c.target_unit] = c_idx_in_unit + 1

        if abs(ey_cad) > 25.0:
            dir_up = ey_cad > 0.0
        elif c.system in ("POWER_DC", "POWER_230", "SCS"):
            dir_up = True
        elif c.system == "APS":
            dir_up = False
        else:
            dir_up = (c_idx_in_unit % 2 == 0)

        classified.append({
            "cable": c,
            "schem_x0": schem_x0,
            "u_half_len": u_half_len,
            "ex": ex,
            "ey_svg": ey_svg,
            "dir_up": dir_up,
        })

    dir_totals: dict[tuple[str, bool], int] = {}
    port_totals: dict[tuple[str, float, float, bool], int] = {}
    bundle_totals: dict[tuple[str, str], int] = {}
    for item in classified:
        c = item["cable"]
        dkey = (c.target_unit, item["dir_up"])
        dir_totals[dkey] = dir_totals.get(dkey, 0) + 1
        pkey = (c.target_unit, round(item["ex"], 1), round(item["ey_svg"], 1), item["dir_up"])
        port_totals[pkey] = port_totals.get(pkey, 0) + 1
        bkey = (c.source_node, c.cable_type)
        bundle_totals[bkey] = bundle_totals.get(bkey, 0) + 1

    # Right-side bundle collector column
    bundles = cabling.bundle_summaries
    collector_x = max(x_cursor + 480.0, 2200.0)
    bundle_step_y = 140.0
    max_up_count = max((cnt for (_, is_up), cnt in dir_totals.items() if is_up), default=0)
    bus_bottom_offset = max(380.0, 220.0 + max_up_count * 88.0)
    bus_top_y_svg = -(max_half_len + bus_bottom_offset + len(bundles) * bundle_step_y)
    collector_positions: dict[tuple[str, str], float] = {}
    bundle_parts: list[str] = []

    for b_i, b in enumerate(bundles):
        by = bus_top_y_svg + b_i * bundle_step_y
        collector_positions[(b["source_node"], b["cable_type"])] = by
        bundle_parts.append(
            f'<ellipse cx="{collector_x:.1f}" cy="{by:.1f}" rx="42" ry="62" fill="none" stroke="#334155" stroke-width="4.5"/>'
        )
        bundle_parts.append(
            f'<text x="{collector_x + 70.0:.1f}" y="{by - 6.0:.1f}" font-family="Arial, Liberation Sans, sans-serif" '
            f'font-size="44" font-weight="700" fill="#0F172A">{escape(str(b["count"]) + "x " + b["cable_type"])}</text>'
        )
        bundle_parts.append(
            f'<text x="{collector_x + 70.0:.1f}" y="{by + 40.0:.1f}" font-family="Arial, Liberation Sans, sans-serif" '
            f'font-size="36" fill="#475569">{escape(b["source_node"])}</text>'
        )
        min_y = min(min_y, by - 90.0)

    # Route orthogonal cable polylines & framed rectangular tag flags
    dir_seen: dict[tuple[str, bool], int] = {}
    port_seen: dict[tuple[str, float, float, bool], int] = {}
    bundle_seen: dict[tuple[str, str], int] = {}
    cable_line_parts: list[str] = []
    flag_parts: list[str] = []

    for item in classified:
        c = item["cable"]
        ex = item["ex"]
        ey_svg = item["ey_svg"]
        dir_up = item["dir_up"]
        schem_x0 = item["schem_x0"]
        u_half_len = item["u_half_len"]

        dkey = (c.target_unit, dir_up)
        k_dir = dir_seen.get(dkey, 0)
        dir_seen[dkey] = k_dir + 1
        total_dir = dir_totals[dkey]

        pkey = (c.target_unit, round(ex, 1), round(ey_svg, 1), dir_up)
        p_i = port_seen.get(pkey, 0)
        port_seen[pkey] = p_i + 1
        n_same_port = port_totals[pkey]

        bkey = (c.source_node, c.cable_type)
        lane_i = bundle_seen.get(bkey, 0)
        bundle_seen[bkey] = lane_i + 1
        b_cnt = bundle_totals[bkey]

        base_by = collector_positions.get(bkey, bus_top_y_svg)
        if b_cnt <= 1:
            bus_y = base_by
        else:
            step_b = min(18.0, 90.0 / max(b_cnt - 1, 1))
            bus_y = base_by + (lane_i - (b_cnt - 1) / 2.0) * step_b

        stem_x = ex + (p_i - (n_same_port - 1) / 2.0) * 34.0
        fw = max(92.0, len(c.tag) * 27.0 + 32.0)
        fh = 68.0

        if dir_up:
            flag_y = -(u_half_len + 155.0 + k_dir * 88.0)
            stem_y = ey_svg - 28.0
            if abs(stem_x - ex) > 0.5:
                pts = [
                    (ex, ey_svg),
                    (ex, stem_y),
                    (stem_x, stem_y),
                    (stem_x, bus_y),
                    (collector_x, bus_y),
                ]
            else:
                pts = [
                    (ex, ey_svg),
                    (stem_x, bus_y),
                    (collector_x, bus_y),
                ]
            min_y = min(min_y, flag_y - fh / 2.0 - 20.0, bus_y - 20.0)
        else:
            flag_y = u_half_len + 135.0 + k_dir * 88.0
            stem_y = ey_svg + 28.0
            dn_base_y = max(
                u_half_len + 260.0 + total_dir * 35.0,
                u_half_len + 135.0 + max(total_dir - 1, 0) * 88.0 + 75.0,
            )
            turn_y = dn_base_y + k_dir * 35.0
            u_ord = unit_order.get(c.target_unit, 0)
            chan_step = min(32.0, 210.0 / max(total_dir, 1)) if u_ord > 0 else 32.0
            chan_x = schem_x0 - 80.0 - k_dir * chan_step
            if abs(stem_x - ex) > 0.5:
                pts = [
                    (ex, ey_svg),
                    (ex, stem_y),
                    (stem_x, stem_y),
                    (stem_x, turn_y),
                    (chan_x, turn_y),
                    (chan_x, bus_y),
                    (collector_x, bus_y),
                ]
            else:
                pts = [
                    (ex, ey_svg),
                    (stem_x, turn_y),
                    (chan_x, turn_y),
                    (chan_x, bus_y),
                    (collector_x, bus_y),
                ]
            min_x = min(min_x, chan_x - 30.0)
            max_y = max(max_y, turn_y + 40.0, flag_y + fh / 2.0 + 20.0)

        pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        cable_line_parts.append(f'<polyline points="{pts_str}" fill="none" stroke="{c.color}" stroke-width="6"/>')

        fx = stem_x - fw / 2.0
        fy = flag_y - fh / 2.0
        min_x = min(min_x, fx - 20.0)
        flag_parts.append(
            f'<rect x="{fx:.1f}" y="{fy:.1f}" width="{fw:.1f}" height="{fh:.1f}" rx="6" '
            f'fill="#FFFFFF" stroke="{c.color}" stroke-width="4"/>'
        )
        flag_parts.append(
            f'<text x="{stem_x:.1f}" y="{flag_y + 13.0:.1f}" text-anchor="middle" '
            f'font-family="Arial, Liberation Sans, sans-serif" font-size="38" font-weight="700" fill="#0F172A">{escape(c.tag)}</text>'
        )

    # Inter-pedestal jumpers drawn horizontally across the passage between pedestals' ports
    unit_map = {u.unit_tag: u for u in equip_units}
    inter_idx_by_unit: dict[str, int] = {}
    for cb in inter_cables:
        u = unit_map.get(cb.target_unit)
        if not u:
            continue
        dx_u = unit_shift[u.unit_tag][0]
        dy_u = unit_shift[u.unit_tag][1]
        j = inter_idx_by_unit.get(u.unit_tag, 0)
        inter_idx_by_unit[u.unit_tag] = j + 1
        if j + 1 < len(u.pedestals):
            p_prev = u.pedestals[j]
            p_curr = u.pedestals[j + 1]
        else:
            ped_by_label = {p.label: p for p in u.pedestals}
            p_prev = ped_by_label.get(cb.source_node)
            p_curr = ped_by_label.get(cb.target_pedestal_label)
        if p_prev:
            ce_prev = p_prev.cable_entries[-1] if p_prev.cable_entries else {"x_mm": p_prev.cx_mm, "y_mm": p_prev.cy_mm}
            ex_prev = ce_prev["x_mm"] + dx_u
            ey_prev_svg = -(ce_prev["y_mm"] + dy_u)
        else:
            ex_prev = u.x_start_mm + dx_u
            ey_prev_svg = 0.0
        if p_curr:
            ce_curr = p_curr.cable_entries[-1] if p_curr.cable_entries else {"x_mm": p_curr.cx_mm, "y_mm": p_curr.cy_mm}
            ex_curr = ce_curr["x_mm"] + dx_u
            ey_curr_svg = -(ce_curr["y_mm"] + dy_u)
        else:
            ex_curr = cb.entry_x_mm + dx_u
            ey_curr_svg = 0.0

        cable_line_parts.append(
            f'<polyline points="{ex_prev:.1f},{ey_prev_svg:.1f} {ex_curr:.1f},{ey_curr_svg:.1f}" fill="none" '
            f'stroke="#2563EB" stroke-width="6" stroke-dasharray="18,10"/>'
        )
        mid_x = (ex_prev + ex_curr) / 2.0
        mid_y = (ey_prev_svg + ey_curr_svg) / 2.0
        fw = max(110.0, len(cb.tag) * 27.0 + 32.0)
        fh = 68.0
        flag_y = mid_y - 62.0
        flag_parts.append(
            f'<rect x="{mid_x - fw / 2.0:.1f}" y="{flag_y - fh / 2.0:.1f}" width="{fw:.1f}" height="{fh:.1f}" rx="6" '
            f'fill="#FFFFFF" stroke="#2563EB" stroke-width="4"/>'
        )
        flag_parts.append(
            f'<text x="{mid_x:.1f}" y="{flag_y + 13.0:.1f}" text-anchor="middle" '
            f'font-family="Arial, Liberation Sans, sans-serif" font-size="38" font-weight="700" fill="#1D4ED8">{escape(cb.tag)}</text>'
        )

    if not cables_no_inter:
        min_y = min(min_y, -(max_half_len + 260.0))
        max_y = max(max_y, max_half_len + 160.0)
        max_x = max(max_x, collector_x + 900.0)
    else:
        max_x = max(max_x, collector_x + 1350.0)

    vb_x = min_x - 120.0
    vb_y = min_y - 100.0
    vb_w = max((max_x + 120.0) - vb_x, 1200.0)
    vb_h = max((max_y + 120.0) - vb_y, 700.0)

    parts: list[str] = [
        f'<rect x="{vb_x:.1f}" y="{vb_y:.1f}" width="{vb_w:.1f}" height="{vb_h:.1f}" fill="#FFFFFF"/>'
    ]
    parts.extend(equip_parts)
    parts.extend(caption_parts)
    parts.extend(bundle_parts)
    parts.extend(cable_line_parts)
    parts.extend(flag_parts)

    if not cables_no_inter:
        parts.append(
            f'<text x="{vb_x + vb_w / 2.0:.1f}" y="{vb_y + 140.0:.1f}" text-anchor="middle" '
            f'font-family="Arial, Liberation Sans, sans-serif" font-size="48" fill="#64748B">'
            f'Кабельные линии отсутствуют (добавьте активное оборудование)</text>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="{int(1100 * vb_h / vb_w)}" '
        f'viewBox="{vb_x:.1f} {vb_y:.1f} {vb_w:.1f} {vb_h:.1f}">'
        + "".join(parts)
        + "</svg>"
    )
