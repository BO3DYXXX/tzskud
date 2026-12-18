"""Unified 2D vector geometry builder for SKUD entrance groups (coordinates in mm)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from app.models import OpeningConfig, PlacedItem


def compute_item_width_mm(item: PlacedItem, eq: dict[str, Any] | None) -> float:
    """Return total horizontal span (mm) occupied by a placed item."""
    if item.item_kind == "reception":
        return float(item.width_override_mm or 1600.0)
    if item.item_kind == "wall_step":
        return float(item.width_override_mm or 300.0)
    if not eq:
        return float(item.width_override_mm or 750.0)
    if item.width_override_mm and eq["category"] == "railing":
        return float(item.width_override_mm)
    if eq["topology"] == "corridor_pedestals":
        lanes = max(1, int(item.lanes or 1))
        return float((lanes + 1) * eq["body_width_mm"] + lanes * eq["passage_width_mm"])
    return float(eq["total_width_mm"])


@dataclass
class PedestalInstance:
    label: str
    item_index: int
    catalog_code: str
    shape: str
    cx_mm: float
    cy_mm: float
    width_mm: float
    length_mm: float
    cable_entries: list[dict[str, Any]] = field(default_factory=list)
    mount_holes: list[dict[str, Any]] = field(default_factory=list)
    custom_contour: dict[str, Any] | None = None
    entry_devices: list[str] = field(default_factory=list)
    exit_devices: list[str] = field(default_factory=list)
    is_gate_post: bool = False
    mirror_x: bool = False
    variant: str = "L"


@dataclass
class PlacedUnitGeometry:
    index: int
    unit_tag: str
    item: PlacedItem
    equipment: dict[str, Any] | None
    x_start_mm: float
    x_end_mm: float
    width_mm: float
    length_mm: float
    cy_mm: float
    pedestals: list[PedestalInstance] = field(default_factory=list)
    barrier_leaves: list[dict[str, Any]] = field(default_factory=list)
    swing_arcs: list[dict[str, Any]] = field(default_factory=list)
    passage_centers_x: list[float] = field(default_factory=list)


@dataclass
class PlanScene:
    opening_width_mm: float
    wall_depth_mm: float
    show_cabling: bool
    cable_tag_style: str
    psu_location_note: str
    units: list[PlacedUnitGeometry]
    dimensions: list[dict[str, Any]]
    warnings: list[str]
    metrics: dict[str, Any]
    cable_routes: list[dict[str, Any]] = field(default_factory=list)
    psu_niche_box: dict[str, float] | None = None


def build_plan_scene(
    opening: OpeningConfig,
    equipment_map: dict[str, dict[str, Any]],
) -> PlanScene:
    """Compute exact 2D scene geometry, collision checks, dimension chains, and optional cable routing."""
    warnings: list[str] = []
    units: list[PlacedUnitGeometry] = []

    cursor_x = 0.0
    t_counter = 0
    g_counter = 0
    psu_niche_box: dict[str, float] | None = None
    total_clear_exit_mm = 0.0
    total_passages = 0

    for idx, item in enumerate(opening.items):
        gap = max(0.0, float(item.gap_before_mm))
        x_start = cursor_x + gap
        eq = equipment_map.get(item.catalog_code) if item.item_kind == "equipment" else None

        if item.item_kind == "equipment" and not eq:
            warnings.append(f"Элемент #{idx + 1}: модель '{item.catalog_code}' не найдена в базе.")
            continue

        width = compute_item_width_mm(item, eq)
        x_end = x_start + width
        cy = float(item.offset_y_mm or 0.0)

        if item.item_kind == "reception":
            length = float(item.depth_override_mm or 1800.0)
            unit = PlacedUnitGeometry(
                index=idx,
                unit_tag="РЕСЕПШН",
                item=item,
                equipment=None,
                x_start_mm=x_start,
                x_end_mm=x_end,
                width_mm=width,
                length_mm=length,
                cy_mm=cy,
            )
            if item.has_psu_niche:
                niche_w = min(400.0, width * 0.4)
                psu_niche_box = {
                    "x": x_end - niche_w,
                    "y": cy - length * 0.25,
                    "w": niche_w,
                    "h": length * 0.5,
                    "cx": x_end - niche_w / 2.0,
                    "cy": cy,
                }
            units.append(unit)
            cursor_x = x_end
            continue

        if item.item_kind == "wall_step":
            length = float(item.depth_override_mm or 600.0)
            units.append(
                PlacedUnitGeometry(
                    index=idx,
                    unit_tag="ВЫСТУП",
                    item=item,
                    equipment=None,
                    x_start_mm=x_start,
                    x_end_mm=x_end,
                    width_mm=width,
                    length_mm=length,
                    cy_mm=cy,
                )
            )
            cursor_x = x_end
            continue

        assert eq is not None
        cat = eq["category"]
        if cat in ("swing_gate", "antipanic_barrier"):
            g_counter += 1
            tag = f"К{g_counter}"
        elif cat == "railing":
            tag = "ОГР"
        else:
            t_counter += 1
            tag = f"Т{t_counter}"

        length = float(eq["body_length_mm"])
        unit = PlacedUnitGeometry(
            index=idx,
            unit_tag=tag,
            item=item,
            equipment=eq,
            x_start_mm=x_start,
            x_end_mm=x_end,
            width_mm=width,
            length_mm=length,
            cy_mm=cy,
        )

        # Build pedestals, barrier leaves, and swing arcs
        cc = eq.get("custom_contour")
        has_cad_leaves = bool(cc and cc.get("has_leaves"))

        if eq["topology"] == "corridor_pedestals":
            lanes = max(1, int(item.lanes or 1))
            total_passages += lanes
            bw = float(eq["body_width_mm"])
            pw = float(eq["passage_width_mm"])
            if eq.get("is_emergency_exit"):
                total_clear_exit_mm = max(total_clear_exit_mm, float(eq.get("emergency_clear_width_mm") or pw))

            for p_i in range(lanes + 1):
                ped_cx = x_start + bw / 2.0 + p_i * (bw + pw)
                ped_label = f"{tag}.{p_i + 1}" if lanes > 1 else tag
                # Entry/exit devices sit on pedestals; on multi-lane corridors distribute cleanly
                ped_entries = list(item.entry_devices) if p_i < lanes else []
                ped_exits = list(item.exit_devices) if p_i > 0 else []
                if lanes == 1 and p_i == 0:
                    ped_entries = list(item.entry_devices)
                    ped_exits = list(item.exit_devices)

                is_center = 0 < p_i < lanes
                is_right_outer = p_i == lanes
                contour_ovr = ((cc.get("center_variant") if cc else None) or cc) if is_center else cc
                mirror_flag = is_right_outer
                var_code = "C" if is_center else ("R" if is_right_outer else "L")

                unit.pedestals.append(
                    _make_pedestal(
                        ped_label,
                        idx,
                        eq,
                        ped_cx,
                        cy,
                        bw,
                        length,
                        ped_entries,
                        ped_exits,
                        mirror_x=mirror_flag,
                        variant=var_code,
                        contour_override=contour_ovr,
                    )
                )
                if p_i < lanes:
                    lane_x0 = x_start + bw + p_i * (bw + pw)
                    lane_cx = lane_x0 + pw / 2.0
                    unit.passage_centers_x.append(lane_cx)
                    if not has_cad_leaves:
                        wing = min(pw * 0.47, 350.0)
                        unit.barrier_leaves.append({
                            "x1": lane_x0, "y1": cy, "x2": lane_x0 + wing, "y2": cy, "thickness": 20.0
                        })
                        unit.barrier_leaves.append({
                            "x1": lane_x0 + pw - wing, "y1": cy, "x2": lane_x0 + pw, "y2": cy, "thickness": 20.0
                        })

        elif cat == "tripod":
            bw = float(eq["body_width_mm"])
            pw = float(eq["passage_width_mm"])
            if cc and cc.get("pedestal_centered"):
                total_passages += 2
                ped_cx = (x_start + x_end) / 2.0
                unit.pedestals.append(
                    _make_pedestal(
                        tag,
                        idx,
                        eq,
                        ped_cx,
                        cy,
                        bw,
                        length,
                        item.entry_devices,
                        item.exit_devices,
                        mirror_x=False,
                        variant="C",
                    )
                )
                unit.passage_centers_x.extend([x_start + pw / 2.0, x_end - pw / 2.0])
                if not has_cad_leaves:
                    unit.barrier_leaves.append({
                        "x1": x_start, "y1": cy, "x2": ped_cx - bw / 2.0, "y2": cy, "thickness": 32.0
                    })
                    unit.barrier_leaves.append({
                        "x1": ped_cx + bw / 2.0, "y1": cy, "x2": x_end, "y2": cy, "thickness": 32.0
                    })
            else:
                total_passages += 1
                mirror_flag = item.swing_hinge == "right"
                var_code = "R" if mirror_flag else "L"
                if mirror_flag:
                    ped_cx = x_end - bw / 2.0
                    arm_x1, arm_x2 = x_start, x_end - bw
                    pass_cx = x_start + pw / 2.0
                else:
                    ped_cx = x_start + bw / 2.0
                    arm_x1, arm_x2 = x_start + bw, x_end
                    pass_cx = x_start + bw + pw / 2.0

                unit.pedestals.append(
                    _make_pedestal(
                        tag,
                        idx,
                        eq,
                        ped_cx,
                        cy,
                        bw,
                        length,
                        item.entry_devices,
                        item.exit_devices,
                        mirror_x=mirror_flag,
                        variant=var_code,
                    )
                )
                unit.passage_centers_x.append(pass_cx)
                if not has_cad_leaves:
                    unit.barrier_leaves.append({
                        "x1": arm_x1, "y1": cy, "x2": arm_x2, "y2": cy, "thickness": 32.0
                    })

        elif cat in ("swing_gate", "antipanic_barrier"):
            total_passages += 1
            bw = float(eq["body_width_mm"])
            r_open = float(eq.get("opening_radius_mm") or eq["passage_width_mm"])
            clear_w = float(eq.get("emergency_clear_width_mm") or eq["passage_width_mm"])
            total_clear_exit_mm = max(total_clear_exit_mm, clear_w)

            mirror_flag = item.swing_hinge == "right"
            var_code = "R" if mirror_flag else "L"
            if mirror_flag:
                hinge_cx = x_end - bw / 2.0
                opp_cx = x_start + bw / 2.0
                leaf_x1 = hinge_cx - bw / 2.0
                leaf_x2 = x_start + (bw if cat == "antipanic_barrier" else 0.0)
            else:
                hinge_cx = x_start + bw / 2.0
                opp_cx = x_end - bw / 2.0
                leaf_x1 = hinge_cx + bw / 2.0
                leaf_x2 = x_end - (bw if cat == "antipanic_barrier" else 0.0)

            unit.pedestals.append(
                _make_pedestal(
                    tag,
                    idx,
                    eq,
                    hinge_cx,
                    cy,
                    bw,
                    length,
                    item.entry_devices,
                    item.exit_devices,
                    is_gate_post=True,
                    mirror_x=mirror_flag,
                    variant=var_code,
                )
            )
            if cat == "antipanic_barrier" and not has_cad_leaves:
                # Second magnetic lock post (without cable entry)
                lock_eq = dict(eq)
                lock_eq["cable_entries"] = []
                lock_eq["mount_holes"] = [{"x_mm": 0.0, "y_mm": 0.0, "diameter_mm": 12.0, "slot_length_mm": 0.0}]
                unit.pedestals.append(
                    _make_pedestal(f"{tag}.2", idx, lock_eq, opp_cx, cy, bw * 0.8, length * 0.8, [], [], is_gate_post=True)
                )

            if not has_cad_leaves:
                unit.barrier_leaves.append({
                    "x1": leaf_x1, "y1": cy, "x2": leaf_x2, "y2": cy, "thickness": 28.0
                })
            unit.passage_centers_x.append((x_start + x_end) / 2.0)

            # Swing arc(s)
            dirs = ["in", "out"] if item.swing_dir == "both" else [item.swing_dir]
            for d in dirs:
                # In CAD coordinates: +Y is entry (top), -Y is exit (bottom)
                dy_sign = 1.0 if d == "out" else -1.0
                start_angle = 0.0 if item.swing_hinge == "left" else 180.0
                end_angle = (90.0 * dy_sign) if item.swing_hinge == "left" else (180.0 - 90.0 * dy_sign)
                unit.swing_arcs.append({
                    "cx": hinge_cx,
                    "cy": cy,
                    "radius": r_open,
                    "start_deg": start_angle,
                    "end_deg": end_angle,
                })

        elif cat == "railing":
            unit.barrier_leaves.append({
                "x1": x_start, "y1": cy, "x2": x_end, "y2": cy, "thickness": 42.0, "is_railing": True
            })
            unit.pedestals.append(
                _make_pedestal(f"{tag}L", idx, eq, x_start + 25.0, cy, 50.0, 50.0, [], [])
            )
            unit.pedestals.append(
                _make_pedestal(f"{tag}R", idx, eq, x_end - 25.0, cy, 50.0, 50.0, [], [])
            )

        # Check gap warnings
        min_gap = float(eq.get("min_wall_gap_mm", 50.0))
        if idx == 0 and gap < min_gap - 5.0:
            warnings.append(f"{tag}: зазор до левой стены ({gap:.0f} мм) меньше рекомендуемого ({min_gap:.0f} мм).")
        elif idx > 0 and units and units[-1].item.item_kind == "equipment" and gap > 120.0:
            warnings.append(f"Между {units[-1].unit_tag} и {tag} свободный зазор {gap:.0f} мм (>120 мм — возможен пролаз).")

        units.append(unit)
        cursor_x = x_end

    right_gap = opening.opening_width_mm - cursor_x
    if right_gap < -1.0:
        warnings.append(
            f"Оборудование не помещается в проем {opening.opening_width_mm:.0f} мм: перебор {-right_gap:.0f} мм!"
        )
    elif right_gap < 40.0:
        warnings.append(
            f"Зазор до правой стены слишком мал ({right_gap:.0f} мм, рекомендуется от 50 мм)."
        )
    elif right_gap > 120.0 and units:
        warnings.append(
            f"Справа остался незакрытый просвет {right_gap:.0f} мм (>120 мм). Добавьте калитку/ограждение или увеличьте отступ."
        )

    # Build 3-tier ГОСТ dimension chains
    dimensions = _build_dimensions(opening.opening_width_mm, units, right_gap)

    metrics = {
        "opening_width_mm": round(opening.opening_width_mm, 1),
        "occupied_width_mm": round(cursor_x, 1),
        "right_gap_mm": round(right_gap, 1),
        "total_passages": total_passages,
        "emergency_clear_width_mm": round(total_clear_exit_mm, 1),
        "fits": right_gap >= -0.5,
    }

    return PlanScene(
        opening_width_mm=opening.opening_width_mm,
        wall_depth_mm=opening.wall_depth_mm,
        show_cabling=opening.show_cabling,
        cable_tag_style=opening.cable_tag_style,
        psu_location_note=opening.psu_location_note,
        units=units,
        dimensions=dimensions,
        warnings=warnings,
        metrics=metrics,
        psu_niche_box=psu_niche_box,
    )


def _make_pedestal(
    label: str,
    item_idx: int,
    eq: dict[str, Any],
    cx: float,
    cy: float,
    w: float,
    length: float,
    entry_devices: list[str],
    exit_devices: list[str],
    is_gate_post: bool = False,
    mirror_x: bool = False,
    variant: str = "L",
    contour_override: dict[str, Any] | None = None,
) -> PedestalInstance:
    sx = -1.0 if mirror_x else 1.0
    entries = []
    for ce in eq.get("cable_entries", []):
        entries.append({
            "id": ce["id"],
            "x_mm": cx + sx * float(ce["x_mm"]),
            "y_mm": cy + float(ce["y_mm"]),
            "diameter_mm": float(ce.get("diameter_mm", 20.0)),
            "label": ce.get("label", ""),
        })
    holes = []
    for mh in eq.get("mount_holes", []):
        hole = {
            "x_mm": cx + sx * float(mh["x_mm"]),
            "y_mm": cy + float(mh["y_mm"]),
            "diameter_mm": float(mh.get("diameter_mm", 14.0)),
            "slot_length_mm": float(mh.get("slot_length_mm", 0.0)),
        }
        if "slot_dir" in mh:
            hole["slot_dir"] = mh["slot_dir"]
        holes.append(hole)
    custom_contour = contour_override if contour_override is not None else eq.get("custom_contour")
    return PedestalInstance(
        label=label,
        item_index=item_idx,
        catalog_code=eq["code"],
        shape=eq.get("shape", "rect_chamfer"),
        cx_mm=cx,
        cy_mm=cy,
        width_mm=w,
        length_mm=length,
        cable_entries=entries,
        mount_holes=holes,
        custom_contour=custom_contour,
        entry_devices=list(entry_devices),
        exit_devices=list(exit_devices),
        is_gate_post=is_gate_post,
        mirror_x=mirror_x,
        variant=variant,
    )


def _build_dimensions(opening_w: float, units: list[PlacedUnitGeometry], right_gap: float) -> list[dict[str, Any]]:
    dims: list[dict[str, Any]] = []
    if not units:
        dims.append({"tier": 3, "x1": 0.0, "x2": opening_w, "y": 1150.0, "label": f"{opening_w:.0f}"})
        return dims

    max_half_len = max((u.length_mm / 2.0 for u in units), default=600.0)
    y_tier1 = -(max_half_len + 180.0)
    y_tier2 = -(max_half_len + 360.0)
    y_tier3 = max_half_len + 360.0

    # Tier 1: gaps and item widths
    prev_x = 0.0
    for u in units:
        if u.x_start_mm - prev_x > 1.0:
            dims.append({
                "tier": 1, "x1": prev_x, "x2": u.x_start_mm, "y": y_tier1,
                "label": f"{u.x_start_mm - prev_x:.0f}"
            })
        dims.append({
            "tier": 1, "x1": u.x_start_mm, "x2": u.x_end_mm, "y": y_tier1,
            "label": f"{u.width_mm:.0f}"
        })
        prev_x = u.x_end_mm

    if abs(right_gap) > 1.0:
        dims.append({
            "tier": 1, "x1": prev_x, "x2": opening_w, "y": y_tier1,
            "label": f"{right_gap:.0f}"
        })

    # Tier 2: overall equipment span
    first_x = units[0].x_start_mm
    last_x = units[-1].x_end_mm
    if last_x > first_x:
        dims.append({
            "tier": 2, "x1": first_x, "x2": last_x, "y": y_tier2,
            "label": f"{last_x - first_x:.0f}"
        })

    # Tier 3: overall opening width W at top
    dims.append({
        "tier": 3, "x1": 0.0, "x2": opening_w, "y": y_tier3,
        "label": f"{opening_w:.0f}"
    })
    return dims


def _render_contour_svg(
    parts: list[str],
    cc: dict[str, Any],
    cx: float,
    cy: float,
    sx: float = 1.0,
    fill: str = "#F8FAFC",
    scale: float = 1.0,
) -> None:
    """Render CAD contour primitives centered at (cx, cy) with optional X mirroring and uniform scaling."""
    for poly in cc.get("fill_polygons", []):
        if poly:
            pts = " ".join(f"{cx + sx * px * scale:.1f},{cy - py * scale:.1f}" for px, py in poly)
            parts.append(f'<polygon points="{pts}" fill="{fill}" stroke="none"/>')
    for x1, y1, x2, y2 in cc.get("detail_lines", []):
        parts.append(
            f'<line x1="{cx + sx * x1 * scale:.1f}" y1="{cy - y1 * scale:.1f}" '
            f'x2="{cx + sx * x2 * scale:.1f}" y2="{cy - y2 * scale:.1f}" stroke="#475569" stroke-width="1.2"/>'
        )
    for poly in cc.get("detail_polylines", []):
        if poly:
            pts = " ".join(f"{cx + sx * px * scale:.1f},{cy - py * scale:.1f}" for px, py in poly)
            parts.append(f'<polyline points="{pts}" fill="none" stroke="#475569" stroke-width="1.2"/>')
    for poly in cc.get("polylines", []):
        if poly:
            pts = " ".join(f"{cx + sx * px * scale:.1f},{cy - py * scale:.1f}" for px, py in poly)
            parts.append(f'<polyline points="{pts}" fill="none" stroke="#0F172A" stroke-width="1.8"/>')
    for x1, y1, x2, y2 in cc.get("lines", []):
        parts.append(
            f'<line x1="{cx + sx * x1 * scale:.1f}" y1="{cy - y1 * scale:.1f}" '
            f'x2="{cx + sx * x2 * scale:.1f}" y2="{cy - y2 * scale:.1f}" stroke="#0F172A" stroke-width="1.8"/>'
        )
    for ccx, ccy, cr in cc.get("circles", []):
        parts.append(
            f'<circle cx="{cx + sx * ccx * scale:.1f}" cy="{cy - ccy * scale:.1f}" '
            f'r="{cr * scale:.1f}" fill="none" stroke="#0F172A" stroke-width="1.6"/>'
        )


def _render_hole_svg(
    parts: list[str],
    mh: dict[str, Any],
    cx: float,
    cy: float,
    sx: float = 1.0,
    scale: float = 1.0,
    stroke_w: float = 1.8,
) -> None:
    """Render a round or slotted mounting hole at (cx + sx*x*scale, cy - y*scale)."""
    hx = cx + sx * float(mh["x_mm"]) * scale
    hy = cy - float(mh["y_mm"]) * scale
    d = float(mh.get("diameter_mm", 14.0))
    hr = max(3.5, d / 2.0) * scale
    slot = float(mh.get("slot_length_mm", 0.0))
    if slot > 0:
        slot_dir = mh.get("slot_dir")
        is_horiz = (slot_dir == "x") if slot_dir in ("x", "y") else (slot >= 40.0)
        slot_scaled = max(d, slot) * scale
        sw = max(hr * 2.0, slot_scaled) if is_horiz else hr * 2.0
        sh = hr * 2.0 if is_horiz else max(hr * 2.0, slot_scaled)
        parts.append(
            f'<rect x="{hx - sw / 2.0:.1f}" y="{hy - sh / 2.0:.1f}" width="{sw:.1f}" height="{sh:.1f}" '
            f'rx="{hr:.1f}" fill="#FFFFFF" stroke="#475569" stroke-width="{stroke_w:.1f}"/>'
        )
    else:
        parts.append(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="{hr:.1f}" fill="#FFFFFF" stroke="#475569" stroke-width="{stroke_w:.1f}"/>')


def _render_cable_entry_svg(
    parts: list[str],
    ce: dict[str, Any],
    cx: float,
    cy: float,
    sx: float = 1.0,
    scale: float = 1.0,
    with_leader: bool = False,
) -> None:
    """Render a cable entry port with crosshair and optional leader callout."""
    ex = cx + sx * float(ce["x_mm"]) * scale
    ey = cy - float(ce["y_mm"]) * scale
    d = float(ce.get("diameter_mm", 20.0))
    er = max(5.5, d / 2.0) * scale
    parts.append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="{er:.1f}" fill="#FEE2E2" stroke="#DC2626" stroke-width="2.2"/>')
    parts.append(f'<line x1="{ex - er - 5:.1f}" y1="{ey:.1f}" x2="{ex + er + 5:.1f}" y2="{ey:.1f}" stroke="#DC2626" stroke-width="1.2"/>')
    parts.append(f'<line x1="{ex:.1f}" y1="{ey - er - 5:.1f}" x2="{ex:.1f}" y2="{ey + er + 5:.1f}" stroke="#DC2626" stroke-width="1.2"/>')
    if with_leader:
        parts.append(f'<polyline points="{ex:.1f},{ey:.1f} {ex + 45:.1f},{ey - 45:.1f} {ex + 170:.1f},{ey - 45:.1f}" fill="none" stroke="#DC2626" stroke-width="1.4"/>')
        parts.append(f'<text x="{ex + 50:.1f}" y="{ey - 52:.1f}" font-family="Arial, Liberation Sans, sans-serif" font-size="24" font-weight="700" fill="#DC2626">Ввод кабеля Ø{d:g}</text>')


def build_equipment_detail_svg(eq: dict[str, Any]) -> str:
    """Generate a crisp technical SVG drawing showing dimensions, anchor holes, and cable entries."""
    bw = float(eq["body_width_mm"])
    bl = float(eq["body_length_mm"])
    tw = float(eq["total_width_mm"])
    pw = float(eq["passage_width_mm"])
    cc = eq.get("custom_contour")
    has_cad_leaves = bool(cc and cc.get("has_leaves"))
    is_centered = bool(cc and cc.get("pedestal_centered"))
    is_corridor = eq["topology"] == "corridor_pedestals"
    is_gate = eq["category"] in ("swing_gate", "antipanic_barrier")

    pad = 140.0
    top_extra = 280.0 if is_gate else 0.0
    scene_w = (2 * bw + pw + pad * 2) if is_corridor else (max(tw, bw) + pad * 2)
    scene_h = bl + pad * 2 + top_extra
    cx = (pad + max(tw, bw) / 2.0) if is_centered else (pad + bw / 2.0)
    cy = pad + top_extra + bl / 2.0

    parts: list[str] = [
        f'<rect x="0" y="0" width="{scene_w:.1f}" height="{scene_h:.1f}" fill="#FFFFFF"/>'
    ]

    # Pedestal contour
    if cc:
        _render_contour_svg(parts, cc, cx, cy, sx=1.0, fill="#F8FAFC")
    elif eq["shape"] == "round_column":
        r = bw / 2.0
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="#F8FAFC" stroke="#1E293B" stroke-width="2"/>')
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r * 0.72:.1f}" fill="none" stroke="#64748B" stroke-width="1" stroke-dasharray="6,4"/>')
    elif eq["shape"] == "oval":
        rx = bw / 2.0
        parts.append(f'<rect x="{cx - rx:.1f}" y="{cy - bl / 2.0:.1f}" width="{bw:.1f}" height="{bl:.1f}" rx="{rx:.1f}" ry="{rx:.1f}" fill="#F8FAFC" stroke="#1E293B" stroke-width="2"/>')
    else:
        ch = min(22.0, bw * 0.12)
        x0, x1 = cx - bw / 2.0, cx + bw / 2.0
        y0, y1 = cy - bl / 2.0, cy + bl / 2.0
        d = f"M {x0 + ch},{y0} L {x1 - ch},{y0} L {x1},{y0 + ch} L {x1},{y1 - ch} L {x1 - ch},{y1} L {x0 + ch},{y1} L {x0},{y1 - ch} L {x0},{y0 + ch} Z"
        parts.append(f'<path d="{d}" fill="#F8FAFC" stroke="#1E293B" stroke-width="2"/>')

    # Second post for corridor or fallback wing/arm
    if is_corridor:
        cx2 = cx + bw + pw
        if cc:
            _render_contour_svg(parts, cc, cx2, cy, sx=-1.0, fill="#F8FAFC")
        else:
            rx = bw / 2.0
            parts.append(f'<rect x="{cx2 - rx:.1f}" y="{cy - bl / 2.0:.1f}" width="{bw:.1f}" height="{bl:.1f}" rx="{rx:.1f}" ry="{rx:.1f}" fill="#F8FAFC" stroke="#1E293B" stroke-width="2"/>')
        if not has_cad_leaves:
            rx = bw / 2.0
            parts.append(f'<line x1="{cx + rx:.1f}" y1="{cy:.1f}" x2="{cx + rx + pw * 0.45:.1f}" y2="{cy:.1f}" stroke="#0F172A" stroke-width="8"/>')
            parts.append(f'<line x1="{cx2 - rx - pw * 0.45:.1f}" y1="{cy:.1f}" x2="{cx2 - rx:.1f}" y2="{cy:.1f}" stroke="#0F172A" stroke-width="8"/>')
    elif not has_cad_leaves and tw > bw + 20:
        parts.append(f'<rect x="{cx + bw / 2.0:.1f}" y="{cy - 12:.1f}" width="{tw - bw:.1f}" height="24" rx="4" fill="#E2E8F0" stroke="#1E293B" stroke-width="1.6"/>')

    # Mount holes & cable entries on primary pedestal
    holes = eq.get("mount_holes", [])
    entries = eq.get("cable_entries", [])
    for mh in holes:
        _render_hole_svg(parts, mh, cx, cy, sx=1.0)
    for idx, ce in enumerate(entries):
        _render_cable_entry_svg(parts, ce, cx, cy, sx=1.0, with_leader=(idx == 0))

    # Mirrored mount holes & cable entries on right corridor pedestal
    if is_corridor:
        cx2 = cx + bw + pw
        for mh in holes:
            _render_hole_svg(parts, mh, cx2, cy, sx=-1.0)
        for ce in entries:
            _render_cable_entry_svg(parts, ce, cx2, cy, sx=-1.0, with_leader=False)

    # Zoomed post flange callout for gates
    if is_gate:
        zoom_r = 150.0
        zx = pad + tw * 0.58
        zy = top_extra * 0.55 + 30.0
        zoom_scale = max(1.3, min(2.4, (zoom_r * 0.84) / max(bw / 2.0, 40.0)))

        # Dashed leader from top of primary post to callout circle edge
        dx = zx - cx
        dy = zy - (cy - bw / 2.0)
        dist = math.hypot(dx, dy) or 1.0
        lx2 = zx - dx / dist * zoom_r
        ly2 = zy - dy / dist * zoom_r
        parts.append(
            f'<line x1="{cx:.1f}" y1="{cy - bw / 2.0:.1f}" x2="{lx2:.1f}" y2="{ly2:.1f}" '
            f'stroke="#2563EB" stroke-width="1.6" stroke-dasharray="6,4"/>'
        )

        parts.append(
            f'<defs><clipPath id="flangeZoomClip">'
            f'<circle cx="{zx:.1f}" cy="{zy:.1f}" r="{zoom_r:.1f}"/>'
            f'</clipPath></defs>'
        )
        parts.append(f'<circle cx="{zx:.1f}" cy="{zy:.1f}" r="{zoom_r:.1f}" fill="#FFFFFF" stroke="none"/>')
        parts.append('<g clip-path="url(#flangeZoomClip)">')

        post_lim = bw * 0.65
        if cc:
            post_cc = {
                "fill_polygons": [
                    p for p in cc.get("fill_polygons", [])
                    if p and all(abs(px) <= post_lim and abs(py) <= post_lim for px, py in p)
                ],
                "detail_lines": [
                    ln for ln in cc.get("detail_lines", [])
                    if abs(ln[0]) <= post_lim and abs(ln[1]) <= post_lim and abs(ln[2]) <= post_lim and abs(ln[3]) <= post_lim
                ],
                "detail_polylines": [
                    p for p in cc.get("detail_polylines", [])
                    if p and all(abs(px) <= post_lim and abs(py) <= post_lim for px, py in p)
                ],
                "polylines": [
                    p for p in cc.get("polylines", [])
                    if p and all(abs(px) <= post_lim and abs(py) <= post_lim for px, py in p)
                ],
                "lines": [
                    ln for ln in cc.get("lines", [])
                    if abs(ln[0]) <= post_lim and abs(ln[1]) <= post_lim and abs(ln[2]) <= post_lim and abs(ln[3]) <= post_lim
                ],
                "circles": [
                    c for c in cc.get("circles", [])
                    if abs(c[0]) <= post_lim and abs(c[1]) <= post_lim
                ],
            }
            _render_contour_svg(parts, post_cc, zx, zy, sx=1.0, fill="#F8FAFC", scale=zoom_scale)
        elif eq["shape"] == "round_column":
            zr = (bw / 2.0) * zoom_scale
            parts.append(f'<circle cx="{zx:.1f}" cy="{zy:.1f}" r="{zr:.1f}" fill="#F8FAFC" stroke="#0F172A" stroke-width="1.8"/>')
        else:
            zw = bw * zoom_scale
            zl = bl * zoom_scale
            parts.append(f'<rect x="{zx - zw / 2.0:.1f}" y="{zy - zl / 2.0:.1f}" width="{zw:.1f}" height="{zl:.1f}" rx="8" fill="#F8FAFC" stroke="#0F172A" stroke-width="1.8"/>')

        post_holes = [
            mh for mh in holes
            if abs(float(mh["x_mm"])) <= post_lim and abs(float(mh["y_mm"])) <= post_lim
        ]
        bolt_rs = [
            math.hypot(float(mh["x_mm"]), float(mh["y_mm"]))
            for mh in post_holes
            if math.hypot(float(mh["x_mm"]), float(mh["y_mm"])) > 1.0
        ]
        if bolt_rs:
            bolt_r = (sum(bolt_rs) / len(bolt_rs)) * zoom_scale
            parts.append(
                f'<circle cx="{zx:.1f}" cy="{zy:.1f}" r="{bolt_r:.1f}" '
                f'fill="none" stroke="#64748B" stroke-width="1.4" stroke-dasharray="6,4"/>'
            )

        for mh in post_holes:
            _render_hole_svg(parts, mh, zx, zy, sx=1.0, scale=zoom_scale, stroke_w=2.0)

        for ce in entries:
            if abs(float(ce["x_mm"])) <= post_lim and abs(float(ce["y_mm"])) <= post_lim:
                _render_cable_entry_svg(parts, ce, zx, zy, sx=1.0, scale=zoom_scale, with_leader=False)

        parts.append("</g>")
        parts.append(f'<circle cx="{zx:.1f}" cy="{zy:.1f}" r="{zoom_r:.1f}" fill="none" stroke="#2563EB" stroke-width="2.2"/>')

        shown_holes = post_holes if post_holes else holes
        hole_d = float(shown_holes[0].get("diameter_mm", 14.0)) if shown_holes else 14.0
        parts.append(
            f'<text x="{zx:.1f}" y="{zy + zoom_r + 26:.1f}" text-anchor="middle" '
            f'font-family="Arial, Liberation Sans, sans-serif" font-size="22" font-weight="700" fill="#1E40AF">'
            f'Узел крепления стойки (Ø{bw:.0f} мм, {len(shown_holes)} отв. Ø{hole_d:g})</text>'
        )

    # Overall dimensions
    y_top = pad + top_extra
    y_bot = y_top + bl
    dim_y = y_bot + 65.0
    dim_w = (2 * bw + pw) if is_corridor else max(tw, bw + pw)
    x_left = pad
    x_right = pad + dim_w
    parts.append(f'<line x1="{x_left:.1f}" y1="{y_bot:.1f}" x2="{x_left:.1f}" y2="{dim_y + 15:.1f}" stroke="#DC2626" stroke-width="1.4"/>')
    parts.append(f'<line x1="{x_right:.1f}" y1="{cy:.1f}" x2="{x_right:.1f}" y2="{dim_y + 15:.1f}" stroke="#DC2626" stroke-width="1.4"/>')
    parts.append(f'<line x1="{x_left:.1f}" y1="{dim_y:.1f}" x2="{x_right:.1f}" y2="{dim_y:.1f}" stroke="#DC2626" stroke-width="1.8"/>')
    parts.append(f'<text x="{(x_left + x_right) / 2.0:.1f}" y="{dim_y - 10:.1f}" text-anchor="middle" font-family="Arial, Liberation Sans, sans-serif" font-size="30" font-weight="700" fill="#DC2626">{dim_w:.0f} мм</text>')

    # Length dimension on left
    dim_x = pad - 60.0
    parts.append(f'<line x1="{dim_x:.1f}" y1="{y_top:.1f}" x2="{pad:.1f}" y2="{y_top:.1f}" stroke="#2563EB" stroke-width="1.4"/>')
    parts.append(f'<line x1="{dim_x:.1f}" y1="{y_bot:.1f}" x2="{pad:.1f}" y2="{y_bot:.1f}" stroke="#2563EB" stroke-width="1.4"/>')
    parts.append(f'<line x1="{dim_x + 15:.1f}" y1="{y_top:.1f}" x2="{dim_x + 15:.1f}" y2="{y_bot:.1f}" stroke="#2563EB" stroke-width="1.8"/>')
    parts.append(f'<text x="{dim_x:.1f}" y="{cy:.1f}" text-anchor="middle" transform="rotate(-90 {dim_x:.1f} {cy:.1f})" font-family="Arial, Liberation Sans, sans-serif" font-size="28" font-weight="700" fill="#2563EB">{bl:.0f} мм</text>')

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="520" height="{int(520 * scene_h / scene_w)}" '
        f'viewBox="0 0 {scene_w:.1f} {scene_h:.1f}">'
        + "".join(parts)
        + "</svg>"
    )
