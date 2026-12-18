"""DXF/DWG export, client floorplan parsing, 2-point angled overlay, and sample plans."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import ezdxf

from app.config import SAMPLES_DIR
from app.services.cabling import CablingPlan
from app.services.cad_converter import convert_dwg_to_dxf, convert_dxf_to_dwg
from app.services.geometry import PedestalInstance, PlanScene

ACI_COLORS = {
    1: "#DC2626",
    2: "#D97706",
    3: "#16A34A",
    4: "#0891B2",
    5: "#2563EB",
    6: "#9333EA",
    7: "#1E293B",
    8: "#64748B",
    9: "#94A3B8",
}


def _ensure_layers(doc: ezdxf.document.Drawing) -> None:
    layers = [
        ("UNIVERSE_WALLS", 7),
        ("UNIVERSE_SKUD", 5),
        ("UNIVERSE_ANCHORS", 8),
        ("UNIVERSE_CABLES", 1),
        ("UNIVERSE_DIMS", 3),
        ("UNIVERSE_TEXT", 7),
    ]
    for name, color in layers:
        if name not in doc.layers:
            doc.layers.add(name, color=color)
        else:
            doc.layers.get(name).color = color


def _rotate_translate(x: float, y: float, scale: float, theta: float, tx: float, ty: float) -> tuple[float, float]:
    sx = x * scale
    sy = y * scale
    rx = sx * math.cos(theta) - sy * math.sin(theta) + tx
    ry = sx * math.sin(theta) + sy * math.cos(theta) + ty
    return rx, ry


def _draw_pedestal_in_block(blk: Any, ped: PedestalInstance) -> None:
    w = ped.width_mm
    l = ped.length_mm
    sx = -1.0 if getattr(ped, "mirror_x", False) else 1.0
    if ped.shape == "custom_cad" and ped.custom_contour:
        cc = ped.custom_contour
        for x1, y1, x2, y2 in cc.get("detail_lines", []):
            blk.add_line((sx * x1, y1), (sx * x2, y2), dxfattribs={"layer": "UNIVERSE_ANCHORS"})
        for poly in cc.get("detail_polylines", []):
            if len(poly) >= 2:
                blk.add_lwpolyline([(sx * p[0], p[1]) for p in poly], dxfattribs={"layer": "UNIVERSE_ANCHORS"})
        for x1, y1, x2, y2 in cc.get("lines", []):
            blk.add_line((sx * x1, y1), (sx * x2, y2), dxfattribs={"layer": "UNIVERSE_SKUD"})
        for poly in cc.get("polylines", []):
            if len(poly) >= 2:
                blk.add_lwpolyline([(sx * p[0], p[1]) for p in poly], dxfattribs={"layer": "UNIVERSE_SKUD"})
        for cx, cy, r in cc.get("circles", []):
            blk.add_circle((cx * sx, cy), r, dxfattribs={"layer": "UNIVERSE_SKUD"})
    elif ped.shape == "round_column":
        blk.add_circle((0, 0), w / 2.0, dxfattribs={"layer": "UNIVERSE_SKUD"})
        blk.add_circle((0, 0), w * 0.36, dxfattribs={"layer": "UNIVERSE_ANCHORS"})
    elif ped.shape == "oval":
        hw = w / 2.0
        hl = max(l / 2.0 - hw, 1.0)
        pts = [(-hw, -hl), (-hw, hl), (hw, hl), (hw, -hl)]
        blk.add_lwpolyline(pts, close=True, dxfattribs={"layer": "UNIVERSE_SKUD"})
        blk.add_arc((0, hl), hw, 0, 180, dxfattribs={"layer": "UNIVERSE_SKUD"})
        blk.add_arc((0, -hl), hw, 180, 360, dxfattribs={"layer": "UNIVERSE_SKUD"})
    else:
        hw, hl = w / 2.0, l / 2.0
        ch = min(20.0, w * 0.14)
        pts = [
            (-hw + ch, -hl), (hw - ch, -hl), (hw, -hl + ch), (hw, hl - ch),
            (hw - ch, hl), (-hw + ch, hl), (-hw, hl - ch), (-hw, -hl + ch),
        ]
        blk.add_lwpolyline(pts, close=True, dxfattribs={"layer": "UNIVERSE_SKUD"})

    for mh in ped.mount_holes:
        lx = mh["x_mm"] - ped.cx_mm
        ly = mh["y_mm"] - ped.cy_mm
        d = float(mh.get("diameter_mm", 14.0))
        r = max(4.5, d / 2.0)
        slot_len = float(mh.get("slot_length_mm") or 0.0)
        if slot_len > d + 0.5:
            slot_dir = mh.get("slot_dir")
            is_horiz = (slot_dir == "x") if slot_dir in ("x", "y") else (slot_len >= 40.0)
            if is_horiz:
                half_dx = max(slot_len / 2.0 - r, 0.5)
                blk.add_line((lx - half_dx, ly + r), (lx + half_dx, ly + r), dxfattribs={"layer": "UNIVERSE_ANCHORS"})
                blk.add_line((lx - half_dx, ly - r), (lx + half_dx, ly - r), dxfattribs={"layer": "UNIVERSE_ANCHORS"})
                blk.add_arc((lx - half_dx, ly), r, 90, 270, dxfattribs={"layer": "UNIVERSE_ANCHORS"})
                blk.add_arc((lx + half_dx, ly), r, 270, 90, dxfattribs={"layer": "UNIVERSE_ANCHORS"})
            else:
                half_dy = max(slot_len / 2.0 - r, 0.5)
                blk.add_line((lx - r, ly - half_dy), (lx - r, ly + half_dy), dxfattribs={"layer": "UNIVERSE_ANCHORS"})
                blk.add_line((lx + r, ly - half_dy), (lx + r, ly + half_dy), dxfattribs={"layer": "UNIVERSE_ANCHORS"})
                blk.add_arc((lx, ly + half_dy), r, 0, 180, dxfattribs={"layer": "UNIVERSE_ANCHORS"})
                blk.add_arc((lx, ly - half_dy), r, 180, 360, dxfattribs={"layer": "UNIVERSE_ANCHORS"})
        else:
            blk.add_circle((lx, ly), r, dxfattribs={"layer": "UNIVERSE_ANCHORS"})

    for ce in ped.cable_entries:
        lx = ce["x_mm"] - ped.cx_mm
        ly = ce["y_mm"] - ped.cy_mm
        er = max(6.5, float(ce.get("diameter_mm", 20.0)) / 2.0)
        blk.add_circle((lx, ly), er, dxfattribs={"layer": "UNIVERSE_CABLES"})
        blk.add_line((lx - er - 4.0, ly), (lx + er + 4.0, ly), dxfattribs={"layer": "UNIVERSE_CABLES"})
        blk.add_line((lx, ly - er - 4.0), (lx, ly + er + 4.0), dxfattribs={"layer": "UNIVERSE_CABLES"})


def _write_scene_into_msp(
    doc: ezdxf.document.Drawing,
    scene: PlanScene,
    cabling: CablingPlan,
    origin_x: float = 0.0,
    origin_y: float = 0.0,
    scale: float = 1.0,
    theta: float = 0.0,
    include_walls: bool = True,
) -> None:
    _ensure_layers(doc)
    msp = doc.modelspace()

    if "TZ_TEXT" not in doc.styles:
        doc.styles.add("TZ_TEXT", font="arial.ttf")

    def xf(x: float, y: float) -> tuple[float, float]:
        return _rotate_translate(x, y, scale, theta, origin_x, origin_y)

    if include_walls:
        w = scene.opening_width_mm
        wh = max((u.length_mm / 2.0 for u in scene.units), default=600.0) + 500.0
        for wx0, wx1 in ((-220.0, 0.0), (w, w + 220.0)):
            pts = [xf(wx0, -wh), xf(wx1, -wh), xf(wx1, wh), xf(wx0, wh)]
            msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "UNIVERSE_WALLS"})

    created_blocks: set[str] = set()
    for u in scene.units:
        if u.item.item_kind in ("reception", "wall_step"):
            layer = "UNIVERSE_WALLS" if u.item.item_kind == "wall_step" else "UNIVERSE_SKUD"
            hw = u.width_mm / 2.0
            hl = u.length_mm / 2.0
            cx = (u.x_start_mm + u.x_end_mm) / 2.0
            cy = u.cy_mm
            pts = [xf(cx - hw, cy - hl), xf(cx + hw, cy - hl), xf(cx + hw, cy + hl), xf(cx - hw, cy + hl)]
            msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": layer})
            tx, ty = xf(cx, cy)
            msp.add_text(
                u.unit_tag,
                height=80.0 * scale,
                dxfattribs={"layer": "UNIVERSE_TEXT", "style": "TZ_TEXT", "rotation": math.degrees(theta)},
            ).set_placement((tx, ty))
            continue

        for ped in u.pedestals:
            variant = getattr(ped, "variant", "L")
            safe_code = ped.catalog_code.replace(" ", "_")[:24]
            bname = f"TZ_{safe_code}_{variant}"
            if bname not in doc.blocks and bname not in created_blocks:
                blk = doc.blocks.new(name=bname)
                _draw_pedestal_in_block(blk, ped)
                created_blocks.add(bname)
            px, py = xf(ped.cx_mm, ped.cy_mm)
            msp.add_blockref(
                bname,
                (px, py),
                dxfattribs={
                    "layer": "UNIVERSE_SKUD",
                    "xscale": scale,
                    "yscale": scale,
                    "rotation": math.degrees(theta),
                },
            )
            lx, ly = xf(ped.cx_mm, ped.cy_mm + ped.length_mm / 2.0 + 40.0)
            msp.add_text(
                ped.label,
                height=55.0 * scale,
                dxfattribs={"layer": "UNIVERSE_TEXT", "style": "TZ_TEXT", "rotation": math.degrees(theta)},
            ).set_placement((lx, ly))

        for lf in u.barrier_leaves:
            p1 = xf(lf["x1"], lf["y1"])
            p2 = xf(lf["x2"], lf["y2"])
            msp.add_line(p1, p2, dxfattribs={"layer": "UNIVERSE_SKUD"})

        for arc in u.swing_arcs:
            acx, acy = xf(arc["cx"], arc["cy"])
            a1 = arc["start_deg"] + math.degrees(theta)
            a2 = arc["end_deg"] + math.degrees(theta)
            if a2 < a1:
                a1, a2 = a2, a1
            msp.add_arc((acx, acy), arc["radius"] * scale, a1, a2, dxfattribs={"layer": "UNIVERSE_DIMS"})

    # Dimensions
    for dim in scene.dimensions:
        p1 = xf(dim["x1"], dim["y"])
        p2 = xf(dim["x2"], dim["y"])
        msp.add_line(p1, p2, dxfattribs={"layer": "UNIVERSE_DIMS"})
        mx, my = xf((dim["x1"] + dim["x2"]) / 2.0, dim["y"] + 30.0)
        msp.add_text(
            dim["label"],
            height=50.0 * scale,
            dxfattribs={"layer": "UNIVERSE_DIMS", "style": "TZ_TEXT", "rotation": math.degrees(theta)},
        ).set_placement((mx, my))

    # Optional cable routes
    if scene.show_cabling and scene.cable_routes:
        labels_by_pt: dict[tuple[float, float], list[str]] = {}
        for rt in scene.cable_routes:
            pts = [xf(px, py) for px, py in rt["points"]]
            msp.add_lwpolyline(pts, dxfattribs={"layer": "UNIVERSE_CABLES"})
            key = (round(float(rt["end_x"]), 1), round(float(rt["end_y"]), 1))
            tags = labels_by_pt.setdefault(key, [])
            if rt["tag"] not in tags:
                tags.append(rt["tag"])
        for (ex, ey), tags in labels_by_pt.items():
            tx, ty = xf(ex, ey + 45.0)
            msp.add_text(
                ", ".join(tags),
                height=35.0 * scale,
                dxfattribs={"layer": "UNIVERSE_CABLES", "style": "TZ_TEXT", "rotation": math.degrees(theta)},
            ).set_placement((tx, ty))


def export_scene_to_dxf(scene: PlanScene, cabling: CablingPlan, out_path: Path) -> Path:
    """Create a standalone AutoCAD R2018 DXF file of the entrance layout."""
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 4  # millimeters
    _write_scene_into_msp(doc, scene, cabling, include_walls=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return out_path


def _iter_msp_primitives(doc: ezdxf.document.Drawing, allowed_layers: set[str] | None = None) -> list[dict[str, Any]]:
    """Flatten modelspace entities (including INSERT block refs 1 level deep) into 2D primitives."""
    items: list[dict[str, Any]] = []

    def process_entity(ent: Any, mat: ezdxf.math.Matrix44 | None = None, parent_layer: str | None = None) -> None:
        etype = ent.dxftype()
        layer = ent.dxf.layer if hasattr(ent.dxf, "layer") else (parent_layer or "0")
        if layer == "0" and parent_layer:
            layer = parent_layer
        if allowed_layers is not None and layer not in allowed_layers:
            return
        color_idx = getattr(ent.dxf, "color", 256)
        if color_idx in (0, 256) and layer in doc.layers:
            color_idx = abs(doc.layers.get(layer).color)
        stroke = ACI_COLORS.get(abs(color_idx) % 10 or 7, "#334155")

        def xform(x: float, y: float) -> tuple[float, float]:
            if mat is None:
                return float(x), float(y)
            v = mat.transform((float(x), float(y), 0.0))
            return float(v.x), float(v.y)

        if etype == "INSERT":
            bname = ent.dxf.name
            if bname in doc.blocks:
                m = ent.matrix44()
                if mat is not None:
                    m = mat * m
                for child in doc.blocks[bname]:
                    process_entity(child, m, layer)
            return

        if etype == "LINE":
            p1 = xform(ent.dxf.start.x, ent.dxf.start.y)
            p2 = xform(ent.dxf.end.x, ent.dxf.end.y)
            items.append({"kind": "line", "layer": layer, "stroke": stroke, "p1": p1, "p2": p2})
        elif etype in ("LWPOLYLINE", "POLYLINE"):
            raw_pts = (
                [(p[0], p[1]) for p in ent.get_points("xy")]
                if etype == "LWPOLYLINE"
                else [(v.dxf.location.x, v.dxf.location.y) for v in ent.vertices]
            )
            pts = [xform(x, y) for x, y in raw_pts]
            closed = ent.closed if etype == "LWPOLYLINE" else ent.is_closed
            if closed and len(pts) >= 2:
                pts.append(pts[0])
            if len(pts) >= 2:
                items.append({"kind": "polyline", "layer": layer, "stroke": stroke, "pts": pts})
        elif etype == "CIRCLE":
            cx, cy = xform(ent.dxf.center.x, ent.dxf.center.y)
            r = float(ent.dxf.radius)
            if mat is not None:
                px, py = xform(ent.dxf.center.x + r, ent.dxf.center.y)
                r = math.hypot(px - cx, py - cy)
            items.append({"kind": "circle", "layer": layer, "stroke": stroke, "cx": cx, "cy": cy, "r": r})
        elif etype == "ARC":
            cx, cy = ent.dxf.center.x, ent.dxf.center.y
            r = float(ent.dxf.radius)
            a1 = math.radians(float(ent.dxf.start_angle))
            a2 = math.radians(float(ent.dxf.end_angle))
            if a2 <= a1:
                a2 += 2 * math.pi
            pts = [xform(cx + r * math.cos(a1 + (a2 - a1) * i / 16), cy + r * math.sin(a1 + (a2 - a1) * i / 16)) for i in range(17)]
            items.append({"kind": "polyline", "layer": layer, "stroke": stroke, "pts": pts})
        elif etype in ("TEXT", "MTEXT"):
            txt = ent.dxf.text if etype == "TEXT" else ent.plain_text()
            ins = ent.dxf.insert
            px, py = xform(ins.x, ins.y)
            h = float(getattr(ent.dxf, "height", getattr(ent.dxf, "char_height", 120.0)))
            rot = float(getattr(ent.dxf, "rotation", 0.0))
            if txt.strip():
                items.append({"kind": "text", "layer": layer, "stroke": stroke, "x": px, "y": py, "h": h, "rot": rot, "text": txt.strip()})

    for ent in doc.modelspace():
        try:
            process_entity(ent)
        except Exception:
            continue
    return items


def _render_primitives_svg(
    primitives: list[dict[str, Any]],
    bounds: tuple[float, float, float, float] | None = None,
    width_px: int = 1000,
    stroke_scale: float = 1.0,
) -> tuple[str, tuple[float, float, float, float]]:
    xs: list[float] = []
    ys: list[float] = []
    for it in primitives:
        k = it["kind"]
        if k == "line":
            xs.extend([it["p1"][0], it["p2"][0]])
            ys.extend([it["p1"][1], it["p2"][1]])
        elif k == "polyline":
            for x, y in it["pts"]:
                xs.append(x)
                ys.append(y)
        elif k == "circle":
            xs.extend([it["cx"] - it["r"], it["cx"] + it["r"]])
            ys.extend([it["cy"] - it["r"], it["cy"] + it["r"]])

    if not xs or not ys:
        bounds = (0.0, 0.0, 4000.0, 3000.0)
    elif bounds is None:
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        pad = max(max_x - min_x, max_y - min_y, 100.0) * 0.06
        bounds = (min_x - pad, min_y - pad, max_x + pad, max_y + pad)

    min_x, min_y, max_x, max_y = bounds
    span_w = max(max_x - min_x, 10.0)
    span_h = max(max_y - min_y, 10.0)
    vb_x = min_x
    vb_y = -max_y
    sw = max(span_w / 450.0, 0.002) * stroke_scale

    # Group by layer for interactive toggling
    by_layer: dict[str, list[str]] = {}
    for it in primitives:
        k = it["kind"]
        col = it["stroke"]
        layer = it["layer"]
        g = by_layer.setdefault(layer, [])
        if k == "line":
            x1, y1 = it["p1"]
            x2, y2 = it["p2"]
            g.append(f'<line x1="{x1:.2f}" y1="{-y1:.2f}" x2="{x2:.2f}" y2="{-y2:.2f}" stroke="{col}" stroke-width="{sw:.3f}"/>')
        elif k == "polyline":
            pts = " ".join(f"{x:.2f},{-y:.2f}" for x, y in it["pts"])
            g.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{sw:.3f}"/>')
        elif k == "circle":
            g.append(f'<circle cx="{it["cx"]:.2f}" cy="{-it["cy"]:.2f}" r="{it["r"]:.2f}" fill="none" stroke="{col}" stroke-width="{sw:.3f}"/>')
        elif k == "text":
            fh = max(it["h"], span_w * 0.012)
            tx, ty = it["x"], -it["y"]
            rot = -it["rot"]
            g.append(
                f'<text x="{tx:.2f}" y="{ty:.2f}" transform="rotate({rot:.1f} {tx:.2f} {ty:.2f})" '
                f'font-family="Arial, Liberation Sans, sans-serif" font-size="{fh:.2f}" fill="{col}">{escape(it["text"])}</text>'
            )

    groups_svg = "".join(
        f'<g data-layer="{escape(layer)}">{"".join(elems)}</g>'
        for layer, elems in by_layer.items()
    )
    height_px = max(300, int(width_px * span_h / span_w))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_px}" height="{height_px}" '
        f'viewBox="{vb_x:.2f} {vb_y:.2f} {span_w:.2f} {span_h:.2f}">'
        f'<rect x="{vb_x:.2f}" y="{vb_y:.2f}" width="{span_w:.2f}" height="{span_h:.2f}" fill="#FFFFFF"/>'
        + groups_svg
        + "</svg>"
    )
    return svg, bounds


def parse_client_cad(file_path: Path, staging_dir: Path) -> dict[str, Any]:
    """Read client DXF/DWG, return layer metadata, snap points, unit hint, and layered SVG preview."""
    dxf_path = file_path
    if file_path.suffix.lower() == ".dwg":
        dxf_path = convert_dwg_to_dxf(file_path, staging_dir)

    doc = ezdxf.readfile(str(dxf_path))
    primitives = _iter_msp_primitives(doc)
    svg, bounds = _render_primitives_svg(primitives)

    layer_counts: dict[str, int] = {}
    snap_set: set[tuple[float, float]] = set()
    for it in primitives:
        layer_counts[it["layer"]] = layer_counts.get(it["layer"], 0) + 1
        if len(snap_set) < 2500:
            if it["kind"] == "line":
                snap_set.add((round(it["p1"][0], 2), round(it["p1"][1], 2)))
                snap_set.add((round(it["p2"][0], 2), round(it["p2"][1], 2)))
            elif it["kind"] == "polyline":
                for p in it["pts"][:20]:
                    snap_set.add((round(p[0], 2), round(p[1], 2)))

    layers = [
        {
            "name": name,
            "entity_count": cnt,
            "color": ACI_COLORS.get(abs(doc.layers.get(name).color) % 10 or 7, "#334155") if name in doc.layers else "#334155",
        }
        for name, cnt in sorted(layer_counts.items())
    ]

    span = max(bounds[2] - bounds[0], bounds[3] - bounds[1])
    suggested_unit_scale = 1000.0 if 0.5 < span < 120.0 else 1.0

    return {
        "dxf_path": str(dxf_path),
        "layers": layers,
        "bounds": list(bounds),
        "suggested_unit_scale": suggested_unit_scale,
        "snap_points": [list(pt) for pt in sorted(snap_set)[:1200]],
        "preview_svg": svg,
    }


def overlay_scene_on_client_cad(
    session_dxf_path: Path,
    scene: PlanScene,
    cabling: CablingPlan,
    point_a: tuple[float, float],
    point_b: tuple[float, float],
    unit_scale_to_mm: float,
    flip_side: bool,
    visible_layers: list[str] | None,
    crop_box: tuple[float, float, float, float] | None,
    out_dxf_path: Path,
) -> dict[str, Any]:
    """Place SKUD equipment between client points A and B at exact wall angle and export DXF/DWG + SVG."""
    doc = ezdxf.readfile(str(session_dxf_path))
    ax, ay = point_a
    bx, by = point_b
    dx = bx - ax
    dy = by - ay
    dist_cad = math.hypot(dx, dy)
    detected_width_mm = dist_cad * unit_scale_to_mm
    theta = math.atan2(dy, dx)
    origin_x, origin_y = ax, ay
    if flip_side:
        theta += math.pi
        origin_x, origin_y = bx, by

    scale_to_cad = 1.0 / max(unit_scale_to_mm, 1e-6)
    _write_scene_into_msp(
        doc,
        scene,
        cabling,
        origin_x=origin_x,
        origin_y=origin_y,
        scale=scale_to_cad,
        theta=theta,
        include_walls=False,
    )

    out_dxf_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_dxf_path))
    out_dwg_path = convert_dxf_to_dwg(out_dxf_path, out_dxf_path.parent)

    allowed = set(visible_layers) if visible_layers else None
    if allowed is not None:
        allowed.update({"UNIVERSE_SKUD", "UNIVERSE_ANCHORS", "UNIVERSE_CABLES", "UNIVERSE_DIMS", "UNIVERSE_TEXT"})

    primitives = _iter_msp_primitives(doc, allowed_layers=allowed)
    if crop_box is None:
        mid_x = (ax + bx) / 2.0
        mid_y = (ay + by) / 2.0
        half = max(dist_cad * 0.9, 1500.0 * scale_to_cad)
        crop_box = (mid_x - half, mid_y - half * 0.75, mid_x + half, mid_y + half * 0.75)

    svg, _ = _render_primitives_svg(primitives, bounds=crop_box, width_px=900, stroke_scale=1.1)
    return {
        "overlay_svg": svg,
        "detected_width_mm": round(detected_width_mm, 1),
        "angle_deg": round(math.degrees(theta), 2),
        "out_dxf_path": str(out_dxf_path),
        "out_dwg_path": str(out_dwg_path) if out_dwg_path else None,
    }


def ensure_sample_dxf_plans() -> list[dict[str, str]]:
    """Create built-in cross-platform sample architectural DXF floorplans in data/samples/."""
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    samples = []

    # Sample 1: Straight vestibule 3722 mm (Алга-style)
    s1 = SAMPLES_DIR / "demo_vestibule_3722mm.dxf"
    if not s1.exists():
        doc = ezdxf.new("R2018")
        doc.header["$INSUNITS"] = 4
        doc.layers.add("WALLS", color=7)
        doc.layers.add("FURNITURE", color=8)
        doc.layers.add("TEXT", color=3)
        msp = doc.modelspace()
        # Left & right corridor walls forming 3722 mm opening at y=0
        msp.add_lwpolyline([(-300, -2400), (0, -2400), (0, 2600), (-300, 2600)], close=True, dxfattribs={"layer": "WALLS"})
        msp.add_lwpolyline([(3722, -2400), (4022, -2400), (4022, 2600), (3722, 2600)], close=True, dxfattribs={"layer": "WALLS"})
        # Reception counter inside lobby on left
        msp.add_lwpolyline([(-1400, 800), (-350, 800), (-350, 2300), (-1400, 2300)], close=True, dxfattribs={"layer": "FURNITURE"})
        msp.add_text("РЕСЕПШН", height=160, dxfattribs={"layer": "TEXT"}).set_placement((-1250, 1450))
        msp.add_text("ПРОЕМ 3722 мм", height=180, dxfattribs={"layer": "TEXT"}).set_placement((1250, 1800))
        doc.saveas(str(s1))
    samples.append({"id": "demo_vestibule_3722mm", "title": "Демо-план: прямой проем 3722 мм (вестибюль)", "path": str(s1)})

    # Sample 2: Angled 32° entrance corridor 2773 mm (Магнитогорск-style)
    s2 = SAMPLES_DIR / "demo_angled_fitness_2773mm.dxf"
    if not s2.exists():
        doc = ezdxf.new("R2018")
        doc.header["$INSUNITS"] = 4
        doc.layers.add("AR_WALLS", color=7)
        doc.layers.add("AR_DOORS", color=3)
        doc.layers.add("AR_TEXT", color=5)
        msp = doc.modelspace()
        th = math.radians(32.0)

        def rot(x: float, y: float) -> tuple[float, float]:
            return (1500.0 + x * math.cos(th) - y * math.sin(th), 1200.0 + x * math.sin(th) + y * math.cos(th))

        msp.add_lwpolyline([rot(-280, -2200), rot(0, -2200), rot(0, 2200), rot(-280, 2200)], close=True, dxfattribs={"layer": "AR_WALLS"})
        msp.add_lwpolyline([rot(2773, -2200), rot(3053, -2200), rot(3053, 2200), rot(2773, 2200)], close=True, dxfattribs={"layer": "AR_WALLS"})
        msp.add_line(rot(-1200, 2200), rot(4200, 2200), dxfattribs={"layer": "AR_WALLS"})
        msp.add_circle(rot(3600, 1200), 380, dxfattribs={"layer": "AR_DOORS"})
        msp.add_text("ВХОДНАЯ ГРУППА (32°)", height=150, dxfattribs={"layer": "AR_TEXT", "rotation": 32.0}).set_placement(rot(550, 1600))
        doc.saveas(str(s2))
    samples.append({"id": "demo_angled_fitness_2773mm", "title": "Демо-план: наклонная стена 32° (проем 2773 мм)", "path": str(s2)})

    return samples
