"""Import turnstile/gate vector blocks from CAD (.dxf / .dwg) files."""

from __future__ import annotations

import math
import re
import tempfile
from pathlib import Path
from typing import Any

import ezdxf

from app.services.cad_converter import convert_dwg_to_dxf

SKIP_BLOCK_PREFIXES = ("*", "_ARCH", "_CLOSE", "_OBLIQUE", "_DOT", "_OPEN", "_ORIGIN", "_NONE", "AVE_RENDER")


def _sample_arc(cx: float, cy: float, r: float, a1_deg: float, a2_deg: float, steps: int = 16) -> list[list[float]]:
    a1 = math.radians(a1_deg)
    a2 = math.radians(a2_deg)
    if a2 <= a1:
        a2 += 2 * math.pi
    pts = []
    for i in range(steps + 1):
        t = a1 + (a2 - a1) * (i / steps)
        pts.append([cx + r * math.cos(t), cy + r * math.sin(t)])
    return pts


def _extract_entities_primitives(entities: Any) -> tuple[dict[str, list], tuple[float, float, float, float] | None]:
    lines: list[list[float]] = []
    polylines: list[list[list[float]]] = []
    circles: list[list[float]] = []
    arcs: list[list[float]] = []

    xs: list[float] = []
    ys: list[float] = []

    def add_pt(x: float, y: float) -> None:
        xs.append(x)
        ys.append(y)

    for ent in entities:
        etype = ent.dxftype()
        try:
            if etype == "LINE":
                x1, y1 = float(ent.dxf.start.x), float(ent.dxf.start.y)
                x2, y2 = float(ent.dxf.end.x), float(ent.dxf.end.y)
                lines.append([x1, y1, x2, y2])
                add_pt(x1, y1)
                add_pt(x2, y2)
            elif etype == "LWPOLYLINE":
                pts = [[float(p[0]), float(p[1])] for p in ent.get_points("xy")]
                if len(pts) >= 2:
                    if ent.closed:
                        pts.append(pts[0])
                    polylines.append(pts)
                    for px, py in pts:
                        add_pt(px, py)
            elif etype == "POLYLINE":
                pts = [[float(v.dxf.location.x), float(v.dxf.location.y)] for v in ent.vertices]
                if len(pts) >= 2:
                    if ent.is_closed:
                        pts.append(pts[0])
                    polylines.append(pts)
                    for px, py in pts:
                        add_pt(px, py)
            elif etype == "CIRCLE":
                cx, cy, r = float(ent.dxf.center.x), float(ent.dxf.center.y), float(ent.dxf.radius)
                circles.append([cx, cy, r])
                add_pt(cx - r, cy - r)
                add_pt(cx + r, cy + r)
            elif etype == "ARC":
                cx, cy, r = float(ent.dxf.center.x), float(ent.dxf.center.y), float(ent.dxf.radius)
                a1, a2 = float(ent.dxf.start_angle), float(ent.dxf.end_angle)
                arcs.append([cx, cy, r, a1, a2])
                for px, py in _sample_arc(cx, cy, r, a1, a2, 12):
                    add_pt(px, py)
        except Exception:
            continue

    if not xs or not ys:
        return {"lines": [], "polylines": [], "circles": [], "arcs": []}, None

    bbox = (min(xs), min(ys), max(xs), max(ys))
    return {"lines": lines, "polylines": polylines, "circles": circles, "arcs": arcs}, bbox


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


def extract_blocks_from_cad(file_path: Path) -> list[dict[str, Any]]:
    """Extract named equipment blocks with normalized local geometry, anchors, and cable entries."""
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

            cx = (min_x + max_x) / 2.0
            cy = (min_y + max_y) / 2.0

            # Normalize primitives around (0, 0)
            norm_lines = [[round(x1 - cx, 2), round(y1 - cy, 2), round(x2 - cx, 2), round(y2 - cy, 2)] for x1, y1, x2, y2 in prims["lines"]]
            norm_polys = [[[round(px - cx, 2), round(py - cy, 2)] for px, py in poly] for poly in prims["polylines"]]
            norm_circles = [[round(x - cx, 2), round(y - cy, 2), round(r, 2)] for x, y, r in prims["circles"]]
            norm_arcs = [[round(x - cx, 2), round(y - cy, 2), round(r, 2), round(a1, 2), round(a2, 2)] for x, y, r, a1, a2 in prims["arcs"]]

            # Heuristic: small circles (diameter 8..32 mm) -> cable entries vs mount holes
            cable_entries: list[dict[str, Any]] = []
            mount_holes: list[dict[str, Any]] = []
            for idx, (nx, ny, nr) in enumerate(norm_circles):
                diam = round(nr * 2.0, 1)
                if 8.0 <= diam <= 32.0:
                    if abs(nx) <= max(w * 0.2, 25.0):
                        cable_entries.append({
                            "id": f"cad_in_{idx + 1}",
                            "x_mm": nx,
                            "y_mm": ny,
                            "diameter_mm": diam,
                            "max_cables": 4,
                            "label": f"Кабельный ввод (Ø{diam:g})",
                        })
                    else:
                        mount_holes.append({
                            "x_mm": nx,
                            "y_mm": ny,
                            "diameter_mm": diam,
                            "slot_length_mm": 0.0,
                        })

            if not cable_entries:
                cable_entries.append({
                    "id": "cad_in_center",
                    "x_mm": 0.0,
                    "y_mm": 0.0,
                    "diameter_mm": 20.0,
                    "max_cables": 4,
                    "label": "Центральный ввод",
                })

            lower_name = bname.lower()
            category = "tripod"
            if any(k in lower_name for k in ("k-1", "k13", "k14", "калит", "gate")):
                category = "swing_gate"
            elif any(k in lower_name for k in ("t-05", "t05", "ql", "sg", "st-", "st0", "centr")):
                category = "speedgate"
            elif any(k in lower_name for k in ("xta", "антипан")):
                category = "antipanic_barrier"

            results.append({
                "block_name": bname,
                "suggested_code": _slugify_code(bname),
                "name": f"Блок CAD: {bname}",
                "category": category,
                "width_mm": round(w, 1),
                "length_mm": round(h, 1),
                "cable_entries": cable_entries,
                "mount_holes": mount_holes,
                "custom_contour": {
                    "width_mm": round(w, 2),
                    "length_mm": round(h, 2),
                    "lines": norm_lines,
                    "polylines": norm_polys,
                    "circles": norm_circles,
                    "arcs": norm_arcs,
                },
            })

        return results
