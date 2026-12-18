"""Import turnstile/gate vector blocks from CAD (.dxf / .dwg) files."""

from __future__ import annotations

import math
import re
import tempfile
from pathlib import Path
from typing import Any

import ezdxf
import ezdxf.path

from app.services.cad_converter import convert_dwg_to_dxf

SKIP_BLOCK_PREFIXES = ("*", "_ARCH", "_CLOSE", "_OBLIQUE", "_DOT", "_OPEN", "_ORIGIN", "_NONE", "AVE_RENDER")
IGNORE_ENTITY_TYPES = frozenset({"DIMENSION", "TEXT", "MTEXT", "HATCH", "MULTILEADER", "SOLID"})


def _dedup_points(raw_pts: list[tuple[float, float]], min_dist: float = 0.4) -> list[list[float]]:
    pts: list[list[float]] = []
    for x, y in raw_pts:
        if not pts or math.hypot(x - pts[-1][0], y - pts[-1][1]) >= min_dist:
            pts.append([x, y])
    if raw_pts and len(pts) >= 3:
        if math.hypot(raw_pts[-1][0] - raw_pts[0][0], raw_pts[-1][1] - raw_pts[0][1]) < min_dist:
            if math.hypot(pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1]) < min_dist:
                pts[-1] = [pts[0][0], pts[0][1]]
            else:
                pts.append([pts[0][0], pts[0][1]])
    return pts


def _extract_entities_primitives(entities: Any) -> tuple[dict[str, list], tuple[float, float, float, float] | None]:
    lines: list[list[float]] = []
    polylines: list[list[list[float]]] = []
    circles: list[list[float]] = []

    xs: list[float] = []
    ys: list[float] = []

    def add_pt(x: float, y: float) -> None:
        xs.append(x)
        ys.append(y)

    for ent in entities:
        etype = ent.dxftype()
        if etype in IGNORE_ENTITY_TYPES:
            continue
        try:
            if etype == "LINE":
                x1, y1 = float(ent.dxf.start.x), float(ent.dxf.start.y)
                x2, y2 = float(ent.dxf.end.x), float(ent.dxf.end.y)
                if math.hypot(x2 - x1, y2 - y1) >= 0.4:
                    lines.append([x1, y1, x2, y2])
                    add_pt(x1, y1)
                    add_pt(x2, y2)
            elif etype == "CIRCLE":
                cx, cy, r = float(ent.dxf.center.x), float(ent.dxf.center.y), float(ent.dxf.radius)
                if r > 0.0:
                    circles.append([cx, cy, r])
                    add_pt(cx - r, cy - r)
                    add_pt(cx + r, cy + r)
            elif etype in ("LWPOLYLINE", "POLYLINE", "ARC", "ELLIPSE", "SPLINE"):
                path = ezdxf.path.make_path(ent)
                for sub in path.sub_paths():
                    raw_pts = [(float(p.x), float(p.y)) for p in sub.flattening(distance=0.5)]
                    pts = _dedup_points(raw_pts, min_dist=0.4)
                    if len(pts) >= 2:
                        polylines.append(pts)
                        for px, py in pts:
                            add_pt(px, py)
        except Exception:
            continue

    if not xs or not ys:
        return {"lines": [], "polylines": [], "circles": []}, None

    bbox = (min(xs), min(ys), max(xs), max(ys))
    return {"lines": lines, "polylines": polylines, "circles": circles}, bbox


def _slugify_code(name: str) -> str:
    translit = {
        "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
        "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
        "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
        "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
        "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    }
    out = []
    for ch in name.lower():
        if ch in translit:
            out.append(translit[ch])
        elif ch.isalnum():
            out.append(ch)
        else:
            out.append("_")
    slug = re.sub(r"_+", "_", "".join(out)).strip("_").upper()
    return f"CAD_{slug[:36]}" if slug else "CAD_CUSTOM"


def _detect_category(bname: str) -> str:
    lower_name = bname.lower()
    if any(k in lower_name for k in ("k-1", "k13", "k14", "калит", "gate")):
        return "swing_gate"
    if any(k in lower_name for k in ("xta", "антипан")):
        return "antipanic_barrier"
    if any(k in lower_name for k in ("t-05", "t05", "ql", "sg", "st-", "st0", "centr", "speed")):
        return "speedgate"
    return "tripod"


def _analyze_and_normalize_unit(
    bname: str,
    prims: dict[str, list],
    bbox: tuple[float, float, float, float],
) -> dict[str, Any]:
    min_x, min_y, max_x, max_y = bbox
    w = max_x - min_x
    h = max_y - min_y
    category = _detect_category(bname)

    small_circles = [c for c in prims["circles"] if 4.0 <= c[2] <= 35.0]
    flange_circles = list(c for c in prims["circles"] if 45.0 <= c[2] <= 160.0)
    if category in ("swing_gate", "antipanic_barrier") and not flange_circles:
        for poly in prims["polylines"]:
            if len(poly) < 5:
                continue
            p1, p2, p3 = poly[0], poly[len(poly) // 3], poly[(2 * len(poly)) // 3]
            d = 2.0 * (p1[0] * (p2[1] - p3[1]) + p2[0] * (p3[1] - p1[1]) + p3[0] * (p1[1] - p2[1]))
            if abs(d) < 1e-3:
                continue
            sq1 = p1[0] ** 2 + p1[1] ** 2
            sq2 = p2[0] ** 2 + p2[1] ** 2
            sq3 = p3[0] ** 2 + p3[1] ** 2
            ux = (sq1 * (p2[1] - p3[1]) + sq2 * (p3[1] - p1[1]) + sq3 * (p1[1] - p2[1])) / d
            uy = (sq1 * (p3[0] - p2[0]) + sq2 * (p1[0] - p3[0]) + sq3 * (p2[0] - p1[0])) / d
            r_fit = math.hypot(p1[0] - ux, p1[1] - uy)
            if 45.0 <= r_fit <= 160.0 and all(abs(math.hypot(px - ux, py - uy) - r_fit) <= 1.8 for px, py in poly):
                angles = sorted((math.atan2(py - uy, px - ux) + 2.0 * math.pi) % (2.0 * math.pi) for px, py in poly)
                max_gap = max((angles[i + 1] - angles[i] for i in range(len(angles) - 1)), default=0.0)
                wrap_gap = (2.0 * math.pi - angles[-1]) + angles[0]
                span_rad = 2.0 * math.pi - max(max_gap, wrap_gap)
                if span_rad >= math.pi:
                    flange_circles.append([ux, uy, r_fit])

    anchor_cx = (min_x + max_x) / 2.0
    anchor_cy = (min_y + max_y) / 2.0
    flip_x = False
    has_leaves = False
    pedestal_centered = False
    is_flange_post = False

    body_width_mm = round(w, 1)
    body_length_mm = round(h, 1)
    total_width_mm = round(w, 1)
    passage_width_mm = 660.0 if category == "speedgate" else 500.0

    if category in ("swing_gate", "antipanic_barrier") and flange_circles:
        if category == "antipanic_barrier":
            flange_cx, flange_cy, flange_r = min(flange_circles, key=lambda c: c[0])
        else:
            flange_cx, flange_cy, flange_r = max(flange_circles, key=lambda c: c[2])
        if w > flange_r * 2.5:
            anchor_cx = flange_cx
            anchor_cy = flange_cy
            flip_x = (max_x - flange_cx) < (flange_cx - min_x)
            has_leaves = True
            is_flange_post = True
            body_width_mm = round(flange_r * 2.0, 1)
            body_length_mm = body_width_mm
    elif category in ("tripod", "speedgate") and w > 380.0:
        tall_thresh = max(h * 0.50, 100.0)
        cab_spans: list[tuple[float, float]] = []
        for poly in prims["polylines"]:
            pxs = [p[0] for p in poly]
            pys = [p[1] for p in poly]
            if (max(pys) - min(pys)) >= tall_thresh and (max(pxs) - min(pxs)) <= w * 0.55:
                cab_spans.append((min(pxs), max(pxs)))
        for x1, y1, x2, y2 in prims["lines"]:
            if abs(y2 - y1) >= tall_thresh and abs(x2 - x1) <= w * 0.55:
                cab_spans.append((min(x1, x2), max(x1, x2)))

        if cab_spans:
            left_lim = min_x + w * 0.55
            right_lim = max_x - w * 0.55
            left_cabs = [s for s in cab_spans if s[1] <= left_lim]
            right_cabs = [s for s in cab_spans if s[0] >= right_lim]
            left_circles_ok = all((c[0] + c[2]) <= left_lim for c in small_circles)
            right_circles_ok = all((c[0] - c[2]) >= right_lim for c in small_circles)

            chosen_spans: list[tuple[float, float]] | None = None
            if len(left_cabs) == len(cab_spans) and left_circles_ok:
                cab_min_x = min(s[0] for s in left_cabs)
                cab_max_x = max(s[1] for s in left_cabs)
                if (cab_max_x - cab_min_x) >= 60.0 and cab_min_x <= min_x + w * 0.15:
                    chosen_spans = left_cabs
                    flip_x = False
            elif len(right_cabs) == len(cab_spans) and right_circles_ok:
                cab_min_x = min(s[0] for s in right_cabs)
                cab_max_x = max(s[1] for s in right_cabs)
                if (cab_max_x - cab_min_x) >= 60.0 and cab_max_x >= max_x - w * 0.15:
                    chosen_spans = right_cabs
                    flip_x = True

            if chosen_spans is not None:
                cab_min_x = min(s[0] for s in chosen_spans)
                cab_max_x = max(s[1] for s in chosen_spans)
                cab_w = cab_max_x - cab_min_x
                anchor_cx = (cab_min_x + cab_max_x) / 2.0
                anchor_cy = (min_y + max_y) / 2.0
                body_width_mm = round(cab_w, 1)
                body_length_mm = round(h, 1)
                total_width_mm = round(w, 1)
                passage_width_mm = round(max(total_width_mm - body_width_mm, 400.0), 1)
                has_leaves = total_width_mm > body_width_mm + 40.0

    sx = -1.0 if flip_x else 1.0

    def tx(x: float) -> float:
        return round((x - anchor_cx) * sx, 2)

    def ty(y: float) -> float:
        return round(y - anchor_cy, 2)

    norm_lines = [[tx(x1), ty(y1), tx(x2), ty(y2)] for x1, y1, x2, y2 in prims["lines"]]
    norm_polys = [[[tx(px), ty(py)] for px, py in poly] for poly in prims["polylines"]]
    norm_circles = [[tx(x), ty(y), round(r, 2)] for x, y, r in prims["circles"]]

    if is_flange_post:
        norm_xs: list[float] = []
        for x1, _, x2, _ in norm_lines:
            norm_xs.extend((x1, x2))
        for poly in norm_polys:
            for px, _ in poly:
                norm_xs.append(px)
        for cx, _, r in norm_circles:
            norm_xs.extend((cx - r, cx + r))
        if norm_xs:
            total_width_mm = round(max(norm_xs) - min(norm_xs), 1)
            passage_width_mm = round(max(total_width_mm - body_width_mm, 0.0), 1)

    if is_flange_post:
        r_flange = body_width_mm / 2.0
        pts_flange = [
            [
                round(r_flange * math.cos(2.0 * math.pi * i / 32), 2),
                round(r_flange * math.sin(2.0 * math.pi * i / 32), 2),
            ]
            for i in range(32)
        ]
        pts_flange.append(list(pts_flange[0]))
        fill_polygons = [pts_flange]
    else:
        hw = round(body_width_mm / 2.0, 2)
        hl = round(body_length_mm / 2.0, 2)
        fill_polygons = [[[-hw, -hl], [hw, -hl], [hw, hl], [-hw, hl], [-hw, -hl]]]

    cable_entries: list[dict[str, Any]] = []
    mount_holes: list[dict[str, Any]] = []
    structural_circles: list[list[float]] = []

    entry_x_thresh = max(body_width_mm * 0.2, 25.0)
    for nx, ny, nr in norm_circles:
        diam = round(nr * 2.0, 1)
        is_small_hole = False
        if 8.0 <= diam <= 64.0:
            if abs(nx) <= entry_x_thresh or diam >= 24.0:
                is_small_hole = True
                cable_entries.append({
                    "id": "",
                    "x_mm": nx,
                    "y_mm": ny,
                    "diameter_mm": diam,
                    "max_cables": 4,
                    "label": f"Кабельный ввод (Ø{diam:g})",
                })
            elif 8.0 <= diam <= 26.0:
                is_small_hole = True
                mount_holes.append({
                    "x_mm": nx,
                    "y_mm": ny,
                    "diameter_mm": diam,
                    "slot_length_mm": 0.0,
                })
        if nr >= 14.0 or not is_small_hole:
            structural_circles.append([nx, ny, nr])

    cable_entries.sort(key=lambda ce: (-ce["y_mm"], ce["x_mm"]))
    for idx, ce in enumerate(cable_entries):
        ce["id"] = f"cad_in_{idx + 1}"

    if not cable_entries:
        cable_entries.append({
            "id": "cad_in_center",
            "x_mm": 0.0,
            "y_mm": 0.0,
            "diameter_mm": 20.0,
            "max_cables": 4,
            "label": "Центральный ввод",
        })

    topology = "corridor_pedestals" if category == "speedgate" else "standalone"

    return {
        "block_name": bname,
        "suggested_code": _slugify_code(bname),
        "name": f"Блок CAD: {bname}",
        "category": category,
        "topology": topology,
        "shape": "custom_cad",
        "width_mm": body_width_mm,
        "length_mm": body_length_mm,
        "body_width_mm": body_width_mm,
        "body_length_mm": body_length_mm,
        "passage_width_mm": passage_width_mm,
        "total_width_mm": total_width_mm,
        "cable_entries": cable_entries,
        "mount_holes": mount_holes,
        "custom_contour": {
            "has_leaves": has_leaves,
            "pedestal_centered": pedestal_centered,
            "fill_polygons": fill_polygons,
            "lines": norm_lines,
            "detail_lines": [],
            "polylines": norm_polys,
            "detail_polylines": [],
            "circles": structural_circles,
        },
    }


def extract_blocks_from_cad(file_path: Path) -> list[dict[str, Any]]:
    """Extract named equipment blocks (or modelspace fallback) with normalized local geometry."""
    dxf_path = file_path
    with tempfile.TemporaryDirectory() as tmpdir:
        if file_path.suffix.lower() == ".dwg":
            dxf_path = convert_dwg_to_dxf(file_path, Path(tmpdir))

        doc = ezdxf.readfile(str(dxf_path))
        results: list[dict[str, Any]] = []

        for block in doc.blocks:
            bname = block.name
            upper = bname.upper()
            if any(upper.startswith(p) for p in SKIP_BLOCK_PREFIXES):
                continue

            prims, bbox = _extract_entities_primitives(block)
            if not bbox:
                continue

            min_x, min_y, max_x, max_y = bbox
            w = max_x - min_x
            h = max_y - min_y
            if max(w, h) < 80.0 or max(w, h) > 5000.0:
                continue

            results.append(_analyze_and_normalize_unit(bname, prims, bbox))

        if not results:
            prims, bbox = _extract_entities_primitives(doc.modelspace())
            if bbox:
                min_x, min_y, max_x, max_y = bbox
                w = max_x - min_x
                h = max_y - min_y
                if 80.0 <= max(w, h) <= 5000.0:
                    results.append(_analyze_and_normalize_unit(file_path.stem, prims, bbox))

        return results
