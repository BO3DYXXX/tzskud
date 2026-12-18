"""Tests for SVG rendering, DXF export, 2-point angled client overlay, and CAD block import."""

from __future__ import annotations

import math
import os
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import ezdxf
import pytest

from app.database import get_devices_map, get_equipment_map, init_db
from app.models import MountHole, OpeningConfig, PlacedItem, TurnstileGateModel
from app.seed import SEED_EQUIPMENT, seed_all
from app.services.cabling import build_cabling_plan
from app.services.cad_converter import convert_dxf_to_dwg, get_converter_status
from app.services.cad_service import export_scene_to_dxf, overlay_scene_on_client_cad
from app.services.dwg_library_importer import extract_blocks_from_cad
from app.services.geometry import build_equipment_detail_svg, build_plan_scene
from app.services.svg_renderer import render_cables_schematic_svg, render_plan_svg


def _sample_scene(tmp_path, show_cabling=True):
    db_path = tmp_path / "test_cad.db"
    init_db(db_path)
    seed_all(db_path)
    eq_map = get_equipment_map(db_path)
    dev_map = get_devices_map(db_path)
    opening = OpeningConfig(
        opening_width_mm=2773.0,
        show_cabling=show_cabling,
        items=[
            PlacedItem(
                instance_id="t1",
                catalog_code="CARDDEX_STR03",
                gap_before_mm=60,
                entry_devices=["RA08_TABLET"],
                exit_devices=["QR_RFID_EMBED"],
            ),
            PlacedItem(
                instance_id="k1",
                catalog_code="OXGARD_K14_1000",
                gap_before_mm=40,
                common_devices=["REMOTE_UPU02"],
            ),
        ],
    )
    scene = build_plan_scene(opening, eq_map)
    cabling = build_cabling_plan(scene, dev_map)
    return eq_map, scene, cabling


def test_svg_outputs_are_valid_xml(tmp_path):
    eq_map, scene_cables, cabling = _sample_scene(tmp_path, show_cabling=True)
    _, scene_plain, cabling_plain = _sample_scene(tmp_path, show_cabling=False)

    svg_plain = render_plan_svg(scene_plain)
    svg_cables = render_plan_svg(scene_cables)
    svg_sch = render_cables_schematic_svg(scene_cables, cabling)
    svg_det = build_equipment_detail_svg(eq_map["CARDDEX_STR03"])

    for s in (svg_plain, svg_cables, svg_sch, svg_det):
        root = ET.fromstring(s)
        assert root.tag.endswith("svg")

    assert "СР1.1" in svg_cables
    assert "СР1.1" not in svg_plain
    assert "П1" in svg_sch


def test_dxf_export_and_angled_overlay(tmp_path):
    _, scene, cabling = _sample_scene(tmp_path, show_cabling=True)
    out_dxf = tmp_path / "standalone.dxf"
    export_scene_to_dxf(scene, cabling, out_dxf)
    doc = ezdxf.readfile(str(out_dxf))
    assert "UNIVERSE_SKUD" in doc.layers
    assert "UNIVERSE_CABLES" in doc.layers
    assert "UNIVERSE_DIMS" in doc.layers

    # Build a synthetic client DXF with walls inclined at 32 degrees
    client_dxf = tmp_path / "client_angled.dxf"
    cdoc = ezdxf.new("R2018")
    cdoc.layers.add("CLIENT_WALLS", color=7)
    cmsp = cdoc.modelspace()
    th = math.radians(32.0)
    ax, ay = 1000.0, 1000.0
    bx, by = ax + 2773.0 * math.cos(th), ay + 2773.0 * math.sin(th)
    cmsp.add_line((ax, ay - 500), (ax, ay + 500), dxfattribs={"layer": "CLIENT_WALLS"})
    cmsp.add_line((bx, by - 500), (bx, by + 500), dxfattribs={"layer": "CLIENT_WALLS"})
    cdoc.saveas(str(client_dxf))

    merged_dxf = tmp_path / "merged.dxf"
    res = overlay_scene_on_client_cad(
        session_dxf_path=client_dxf,
        scene=scene,
        cabling=cabling,
        point_a=(ax, ay),
        point_b=(bx, by),
        unit_scale_to_mm=1.0,
        flip_side=False,
        visible_layers=["CLIENT_WALLS"],
        crop_box=None,
        out_dxf_path=merged_dxf,
    )
    assert abs(res["detected_width_mm"] - 2773.0) < 1.0
    assert abs(res["angle_deg"] - 32.0) < 0.2
    ET.fromstring(res["overlay_svg"])
    merged_doc = ezdxf.readfile(str(merged_dxf))
    skud_inserts = [e for e in merged_doc.modelspace() if e.dxftype() == "INSERT" and e.dxf.layer == "UNIVERSE_SKUD"]
    assert len(skud_inserts) >= 2
    assert abs(skud_inserts[0].dxf.rotation - 32.0) < 0.2


def test_cad_library_block_importer(tmp_path):
    lib_dxf = tmp_path / "lib.dxf"
    doc = ezdxf.new("R2018")
    blk = doc.blocks.new(name="Oxgard_T05_660")
    blk.add_lwpolyline([(-90, -660), (90, -660), (90, 660), (-90, 660)], close=True)
    blk.add_circle((0, -350), 10.0)   # cable entry Ø20
    blk.add_circle((-60, -550), 7.0)  # mount hole Ø14
    blk.add_circle((60, -550), 7.0)
    doc.saveas(str(lib_dxf))

    blocks = extract_blocks_from_cad(lib_dxf)
    assert len(blocks) == 1
    b = blocks[0]
    assert b["block_name"] == "Oxgard_T05_660"
    assert b["category"] == "speedgate"
    assert abs(b["width_mm"] - 180.0) < 1.0
    assert abs(b["length_mm"] - 1320.0) < 1.0
    assert len(b["cable_entries"]) == 1
    assert len(b["mount_holes"]) == 2


def test_k13_vs_k14_catalog_and_distinct_posts(tmp_path):
    db_path = tmp_path / "k13_k14.db"
    init_db(db_path)
    seed_all(db_path)
    eq_map = get_equipment_map(db_path)

    for code in ("OXGARD_K13_600", "OXGARD_K13_800", "OXGARD_K13_1000", "OXGARD_K13_1200"):
        assert code in eq_map
        k13 = eq_map[code]
        assert k13["body_width_mm"] == 145.0
        assert len(k13["mount_holes"]) == 3
        assert all(mh["diameter_mm"] == 10.5 for mh in k13["mount_holes"])

    assert "OXGARD_K14_1000" in eq_map
    for absent in ("OXGARD_K14_600", "OXGARD_K14_800", "OXGARD_K14_900", "OXGARD_K14_1200"):
        assert absent not in eq_map

    k14 = eq_map["OXGARD_K14_1000"]
    assert k14["body_width_mm"] == 264.0
    assert len(k14["mount_holes"]) == 4
    assert all(mh["diameter_mm"] == 14.0 for mh in k14["mount_holes"])
    assert k14.get("custom_contour") is not None
    assert any(abs(c[2] - 80.0) < 0.1 for c in k14["custom_contour"].get("circles", []))

    svg_k13 = build_equipment_detail_svg(eq_map["OXGARD_K13_1000"])
    svg_k14 = build_equipment_detail_svg(k14)
    assert ET.fromstring(svg_k13).tag.endswith("svg")
    assert ET.fromstring(svg_k14).tag.endswith("svg")
    assert "Узел крепления стойки (Ø145 мм, 3 отв. Ø10.5)" in svg_k13
    assert "Узел крепления стойки (Ø264 мм, 4 отв. Ø14)" in svg_k14

    left_scene = build_plan_scene(
        OpeningConfig(
            opening_width_mm=2000.0,
            items=[PlacedItem(instance_id="g1", catalog_code="OXGARD_K13_1000", gap_before_mm=100.0, swing_hinge="left")],
        ),
        eq_map,
    )
    right_scene = build_plan_scene(
        OpeningConfig(
            opening_width_mm=2000.0,
            items=[PlacedItem(instance_id="g1", catalog_code="OXGARD_K13_1000", gap_before_mm=100.0, swing_hinge="right")],
        ),
        eq_map,
    )
    ped_l = left_scene.units[0].pedestals[0]
    ped_r = right_scene.units[0].pedestals[0]
    assert ped_r.cx_mm > ped_l.cx_mm
    assert getattr(ped_r, "mirror_x", False) is True
    assert getattr(ped_l, "mirror_x", False) is False
    local_x_l = sorted(round(mh["x_mm"] - ped_l.cx_mm, 2) for mh in ped_l.mount_holes)
    local_x_r_neg = sorted(round(-(mh["x_mm"] - ped_r.cx_mm), 2) for mh in ped_r.mount_holes)
    assert local_x_l == local_x_r_neg

    svg_left = render_plan_svg(left_scene)
    svg_right = render_plan_svg(right_scene)
    assert ET.fromstring(svg_left).tag.endswith("svg")
    assert ET.fromstring(svg_right).tag.endswith("svg")
    assert svg_left != svg_right


def test_all_seeded_models_render_detailed_contours(tmp_path):
    db_path = tmp_path / "all_models.db"
    init_db(db_path)
    seed_all(db_path)
    eq_map = get_equipment_map(db_path)
    dev_map = get_devices_map(db_path)
    assert len(eq_map) > 0

    for code, eq in eq_map.items():
        detail_svg = build_equipment_detail_svg(eq)
        assert ET.fromstring(detail_svg).tag.endswith("svg")

        lanes = 2 if eq["topology"] == "corridor_pedestals" else 1
        item = PlacedItem(instance_id=f"item_{code}", catalog_code=code, lanes=lanes, gap_before_mm=60.0)
        opening_w = max(4000.0, float(eq["total_width_mm"]) * lanes + 500.0)
        scene = build_plan_scene(
            OpeningConfig(opening_width_mm=opening_w, show_cabling=True, items=[item]),
            eq_map,
        )
        cabling = build_cabling_plan(scene, dev_map)

        plan_svg = render_plan_svg(scene)
        cables_svg = render_cables_schematic_svg(scene, cabling)
        assert ET.fromstring(plan_svg).tag.endswith("svg")
        assert ET.fromstring(cables_svg).tag.endswith("svg")

        if eq["topology"] == "corridor_pedestals":
            s1 = build_plan_scene(
                OpeningConfig(
                    opening_width_mm=opening_w,
                    show_cabling=True,
                    items=[PlacedItem(instance_id=f"item_{code}_1", catalog_code=code, lanes=1, gap_before_mm=60.0)],
                ),
                eq_map,
            )
            c1 = build_cabling_plan(s1, dev_map)
            sc1 = render_cables_schematic_svg(s1, c1)
            root1 = ET.fromstring(sc1)
            inter_polys = [
                el.attrib.get("points", "")
                for el in root1.iter()
                if el.tag.endswith("polyline") and el.attrib.get("stroke") == "#2563EB"
            ]
            assert len(inter_polys) == 1
            p_vals = [tuple(map(float, pt.split(","))) for pt in inter_polys[0].split()]
            assert len(p_vals) == 2 and abs(p_vals[1][0] - p_vals[0][0]) > 400.0

        out_dxf = tmp_path / f"{code}.dxf"
        export_scene_to_dxf(scene, cabling, out_dxf)
        assert out_dxf.exists()
        doc = ezdxf.readfile(str(out_dxf))
        inserts = [e for e in doc.modelspace() if e.dxftype() == "INSERT"]
        assert len(inserts) >= 1


def test_str03_cable_entry_and_unified_schematic_drawings(tmp_path):
    db_path = tmp_path / "str03_unified.db"
    init_db(db_path)
    seed_all(db_path)
    eq_map = get_equipment_map(db_path)
    dev_map = get_devices_map(db_path)

    str03 = eq_map["CARDDEX_STR03"]
    assert str03["body_width_mm"] == 204.0
    assert str03["total_width_mm"] == 706.0

    entries = {(round(float(ce["x_mm"]), 1), round(float(ce["y_mm"]), 1)) for ce in str03["cable_entries"]}
    assert entries == {(-30.0, 411.0), (-30.0, -411.0)}
    hole_xs = {round(float(mh["x_mm"]), 1) for mh in str03["mount_holes"]}
    assert hole_xs == {-75.0, 15.0}

    opening = OpeningConfig(
        opening_width_mm=2400.0,
        show_cabling=True,
        items=[
            PlacedItem(
                instance_id="t1",
                catalog_code="CARDDEX_STR03",
                gap_before_mm=60.0,
                entry_devices=["RA08_TABLET"],
            ),
            PlacedItem(
                instance_id="k1",
                catalog_code="OXGARD_K13_1000",
                gap_before_mm=40.0,
            ),
        ],
    )
    scene = build_plan_scene(opening, eq_map)
    cabling = build_cabling_plan(scene, dev_map)
    svg_sch = render_cables_schematic_svg(scene, cabling)

    root = ET.fromstring(svg_sch)
    assert root.tag.endswith("svg")
    assert "<polygon" in svg_sch
    assert "<polyline" in svg_sch
    assert 'width="44" height="150"' not in svg_sch
    assert 'r="22"' not in svg_sch
    for tag in ("П1", "АП1", "СР1.1", "П2", "АП2"):
        assert tag in svg_sch


def test_importer_modelspace_fallback_and_left_leaf_normalization(tmp_path):
    gate_dxf = tmp_path / "Oxgard_K13_gate.dxf"
    doc = ezdxf.new("R2018")
    msp = doc.modelspace()
    cx, cy = 1000.0, 500.0
    msp.add_circle((cx, cy), 72.5)
    msp.add_circle((cx, cy), 15.0)
    msp.add_lwpolyline(
        [
            (cx, cy - 15.0),
            (cx - 1051.5, cy - 15.0),
            (cx - 1051.5, cy + 15.0),
            (cx, cy + 15.0),
        ],
        close=True,
    )
    doc.saveas(str(gate_dxf))

    blocks = extract_blocks_from_cad(gate_dxf)
    assert len(blocks) == 1
    b = blocks[0]
    assert b["category"] == "swing_gate"
    assert b["topology"] == "standalone"
    assert abs(b["body_width_mm"] - 145.0) < 0.5
    assert abs(b["body_length_mm"] - 145.0) < 0.5
    assert abs(b["total_width_mm"] - 1124.0) < 0.5
    assert abs(b["passage_width_mm"] - 979.0) < 0.5
    assert b["custom_contour"]["has_leaves"] is True

    # Verify -X leaf was flipped to +X around flange anchor (0, 0)
    poly_xs = [px for poly in b["custom_contour"]["polylines"] for px, _ in poly]
    assert max(poly_xs) > 1000.0
    assert min(poly_xs) >= -72.5 - 0.1

    svg = build_equipment_detail_svg({
        "code": b["suggested_code"],
        "name": b["name"],
        "brand": "CAD Import",
        "category": b["category"],
        "topology": b["topology"],
        "shape": b["shape"],
        "body_length_mm": b["body_length_mm"],
        "body_width_mm": b["body_width_mm"],
        "passage_width_mm": b["passage_width_mm"],
        "total_width_mm": b["total_width_mm"],
        "cable_entries": b["cable_entries"],
        "mount_holes": b["mount_holes"],
        "custom_contour": b["custom_contour"],
    })
    assert ET.fromstring(svg).tag.endswith("svg")


def test_dwg_roundtrip_via_libredwg_if_available(tmp_path):
    status = get_converter_status()
    if not status.get("dwg_read_supported") or not status.get("dwg_write_supported"):
        pytest.skip("DWG converter (LibreDWG/ODA) is not available in this environment")

    src_dxf = tmp_path / "roundtrip_src.dxf"
    doc = ezdxf.new("R2000")
    blk = doc.blocks.new(name="Oxgard_K13_1000_DWG")
    blk.add_circle((0.0, 0.0), 72.5)
    blk.add_circle((0.0, 0.0), 15.0)
    blk.add_lwpolyline([(0.0, -15.0), (1051.5, -15.0), (1051.5, 15.0), (0.0, 15.0)], close=True)
    doc.saveas(str(src_dxf))

    dwg_path = convert_dxf_to_dwg(src_dxf, tmp_path / "dwg_out")
    if dwg_path is None or not dwg_path.exists():
        pytest.skip("dxf2dwg is not available to build roundtrip DWG")

    blocks = extract_blocks_from_cad(dwg_path)
    assert len(blocks) >= 1
    gate = next((item for item in blocks if item["category"] == "swing_gate"), blocks[0])
    assert gate["category"] == "swing_gate"
    assert abs(gate["total_width_mm"] - 1124.0) < 1.0


def _point_in_polygon(x: float, y: float, poly: list[list[float]]) -> bool:
    inside = False
    for i in range(len(poly) - 1):
        x1, y1 = poly[i]
        x2, y2 = poly[i + 1]
        if (y1 > y) != (y2 > y):
            x_inter = (y - y1) * (x2 - x1) / (y2 - y1) + x1
            if x < x_inter:
                inside = not inside
    return inside


def _distance_to_polygon(x: float, y: float, poly: list[list[float]]) -> float:
    best = float("inf")
    for i in range(len(poly) - 1):
        ax, ay = poly[i]
        bx, by = poly[i + 1]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 == 0.0:
            dist = math.hypot(x - ax, y - ay)
        else:
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
            dist = math.hypot(x - (ax + t * dx), y - (ay + t * dy))
        best = min(best, dist)
    return best


def test_all_cad_models_holes_and_entries_inside_fill_polygons():
    cad_models = [eq for eq in SEED_EQUIPMENT if eq.get("custom_contour")]
    assert len(cad_models) == 23

    for eq in cad_models:
        code = eq["code"]
        cc = eq["custom_contour"]
        fps = cc.get("fill_polygons", [])
        assert fps, f"{code} must define fill_polygons"

        outline_xs: list[float] = []
        outline_ys: list[float] = []
        for x1, y1, x2, y2 in cc.get("lines", []):
            outline_xs.extend([x1, x2])
            outline_ys.extend([y1, y2])
        for poly in cc.get("polylines", []):
            for px, py in poly:
                outline_xs.append(px)
                outline_ys.append(py)
        for cx, cy, r in cc.get("circles", []):
            outline_xs.extend([cx - r, cx + r])
            outline_ys.extend([cy - r, cy + r])
        fp_xs = [px for fp in fps for px, _ in fp]
        fp_ys = [py for fp in fps for _, py in fp]
        assert min(outline_xs) <= min(fp_xs) + 5.0, f"{code} outline missing left side of fill_polygons"
        assert max(outline_xs) >= max(fp_xs) - 5.0, f"{code} outline missing right side of fill_polygons"
        assert min(outline_ys) <= min(fp_ys) + 5.0, f"{code} outline missing bottom of fill_polygons"
        assert max(outline_ys) >= max(fp_ys) - 5.0, f"{code} outline missing top of fill_polygons"

        for ce in eq["cable_entries"]:
            x, y = float(ce["x_mm"]), float(ce["y_mm"])
            containing = [fp for fp in fps if _point_in_polygon(x, y, fp)]
            assert containing, f"{code} cable_entry {ce['id']} ({x}, {y}) lies outside fill_polygons"
            margin = max(_distance_to_polygon(x, y, fp) for fp in containing)
            assert margin >= 2.0, f"{code} cable_entry {ce['id']} too close to edge ({margin:.2f} mm)"

        for mh in eq["mount_holes"]:
            x, y = float(mh["x_mm"]), float(mh["y_mm"])
            containing = [fp for fp in fps if _point_in_polygon(x, y, fp)]
            assert containing, f"{code} mount_hole ({x}, {y}) lies outside fill_polygons"
            margin = max(_distance_to_polygon(x, y, fp) for fp in containing)
            assert margin >= 2.0, f"{code} mount_hole ({x}, {y}) too close to edge ({margin:.2f} mm)"


def test_reference_catalog_and_contour_geometry(tmp_path):
    db_path = tmp_path / "ref_catalog.db"
    init_db(db_path)
    seed_all(db_path)
    eq_map = get_equipment_map(db_path)

    # 1. CARDDEX_STR01
    str01 = eq_map["CARDDEX_STR01"]
    assert str01["body_width_mm"] == 257.0
    assert str01["passage_width_mm"] == 488.0
    assert str01["total_width_mm"] == 745.0
    assert str01["body_length_mm"] == 780.0
    assert str01["included_accessories"] == ["Планки антипаника Carddex PPS-06R (STR)"]
    assert len(str01["mount_holes"]) == 7
    assert {(round(m["x_mm"], 2), round(m["y_mm"], 2)) for m in str01["mount_holes"]} == {
        (-110.0, -59.0), (-110.0, 0.0), (-110.0, 59.0),
        (-10.0, -109.0), (-10.0, 109.0),
        (40.0, -109.0), (40.0, 109.0),
    }
    assert all(m["diameter_mm"] == 16.5 for m in str01["mount_holes"])
    assert len(str01["cable_entries"]) == 1
    assert (str01["cable_entries"][0]["x_mm"], str01["cable_entries"][0]["y_mm"]) == (-81.6, 29.5)
    assert str01["cable_entries"][0]["diameter_mm"] == 40.0
    cc_str01 = str01["custom_contour"]
    fp_str01 = cc_str01["fill_polygons"][0]
    ys_str01 = [p[1] for p in fp_str01]
    assert (min(ys_str01) + max(ys_str01)) / 2.0 == 0.0
    assert min(p[0] for p in fp_str01) == -128.5
    assert len(cc_str01["polylines"]) == 29
    assert len(cc_str01["detail_polylines"]) == 1
    cutout_xs = [p[0] for p in cc_str01["detail_polylines"][0]]
    cutout_ys = [p[1] for p in cc_str01["detail_polylines"][0]]
    assert abs((max(cutout_xs) - min(cutout_xs)) - 40.85) < 0.05
    assert abs((max(cutout_ys) - min(cutout_ys)) - 59.0) < 0.05

    # 2. CARDDEX_STR03
    str03 = eq_map["CARDDEX_STR03"]
    leaf_poly = max(str03["custom_contour"]["polylines"], key=lambda pl: max(p[0] for p in pl))
    assert min(p[1] for p in leaf_poly) == -16.0
    assert max(p[1] for p in leaf_poly) == 16.0
    assert "Ø72" in str03["tz_mounting_notes"]

    # 3. CARDDEX_XTA04
    xta = eq_map["CARDDEX_XTA04"]
    assert xta["body_length_mm"] == 133.0
    assert xta["body_width_mm"] == 133.0
    assert xta["passage_width_mm"] == 1260.0
    assert xta["total_width_mm"] == 1514.0
    assert xta["opening_radius_mm"] == 1260.0
    assert len(xta["cable_entries"]) == 1
    assert (xta["cable_entries"][0]["x_mm"], xta["cable_entries"][0]["y_mm"]) == (1381.0, 0.0)
    assert xta["cable_entries"][0]["diameter_mm"] == 45.0
    assert len(xta["mount_holes"]) == 8
    assert all(m["diameter_mm"] == 16.8 and m["slot_length_mm"] == 24.4 for m in xta["mount_holes"])
    assert {(m["x_mm"], m["y_mm"], m["slot_dir"]) for m in xta["mount_holes"]} == {
        (0.0, 45.1, "x"), (0.0, -45.1, "x"), (-45.1, 0.0, "y"), (45.1, 0.0, "y"),
        (1381.0, 45.1, "x"), (1381.0, -45.1, "x"), (1335.9, 0.0, "y"), (1426.1, 0.0, "y"),
    }
    xta_fps = xta["custom_contour"]["fill_polygons"]
    assert abs((min(p[0] for p in xta_fps[0]) + max(p[0] for p in xta_fps[0])) / 2.0) < 0.01
    assert abs((min(p[0] for p in xta_fps[1]) + max(p[0] for p in xta_fps[1])) / 2.0 - 1381.0) < 0.01
    assert any(min(p[0] for p in pl) > 1250.0 for pl in xta["custom_contour"]["polylines"])

    # 4. HF_TR04
    tr04 = eq_map["HF_TR04"]
    assert {(ce["x_mm"], ce["y_mm"], ce["diameter_mm"]) for ce in tr04["cable_entries"]} == {
        (0.0, 475.0, 45.0), (0.0, -475.0, 45.0)
    }
    assert {(mh["x_mm"], mh["y_mm"], mh["diameter_mm"], mh["slot_length_mm"], mh["slot_dir"]) for mh in tr04["mount_holes"]} == {
        (-75.0, -530.0, 16.0, 26.0, "y"), (75.0, -530.0, 16.0, 26.0, "y"),
        (-75.0, 530.0, 16.0, 26.0, "y"), (75.0, 530.0, 16.0, 26.0, "y"),
    }
    cc_tr04 = tr04["custom_contour"]
    assert all(
        500.0 <= abs(p[1]) <= 559.5 for dp in cc_tr04["detail_polylines"] for p in dp
    )
    leaf_hlines = [l for l in cc_tr04["lines"] if l[1] == l[3] and abs(l[1]) == 20.0]
    assert len(leaf_hlines) == 2

    # 5. HF_SG04
    sg04 = eq_map["HF_SG04"]
    assert {(mh["x_mm"], mh["y_mm"], mh["diameter_mm"], mh["slot_length_mm"], mh["slot_dir"]) for mh in sg04["mount_holes"]} == {
        (-67.0, -408.0, 16.0, 51.0, "x"), (67.0, -408.0, 16.0, 51.0, "x"),
        (-67.0, 408.0, 16.0, 51.0, "x"), (67.0, 408.0, 16.0, 51.0, "x"),
    }
    for variant in (sg04["custom_contour"], sg04["custom_contour"]["center_variant"]):
        tr_ys = {l[1] for l in variant["detail_lines"] if abs(l[0]) == 100.0}
        assert tr_ys == {-423.0, -393.0, 393.0, 423.0}

    # 6. HF_ST02
    st02 = eq_map["HF_ST02"]
    assert st02["inter_pedestal_cable"] == "КГППнг(А)-HF 4х0,75"
    assert {(ce["x_mm"], ce["y_mm"], ce["diameter_mm"]) for ce in st02["cable_entries"]} == {
        (0.0, 665.0, 40.0), (0.0, -665.0, 40.0)
    }
    assert len(st02["mount_holes"]) == 8
    assert all(m["diameter_mm"] == 12.0 and m["slot_length_mm"] == 30.0 and m["slot_dir"] == "x" for m in st02["mount_holes"])
    cc_st02 = st02["custom_contour"]
    assert cc_st02["detail_lines"] == []
    assert len(cc_st02["detail_polylines"]) == 4
    assert max(p[0] for p in cc_st02["polylines"][-1]) == 445.5
    assert min(p[0] for p in cc_st02["center_variant"]["polylines"][-1]) == -445.5

    # 7. OXGARD_K13_*
    for code, pw in (("OXGARD_K13_600", 579.0), ("OXGARD_K13_800", 779.0), ("OXGARD_K13_1000", 979.0), ("OXGARD_K13_1200", 1179.0)):
        k13 = eq_map[code]
        assert k13["power_type"] == "12v_external"
        assert k13["fire_alarm_contact"] == "NO"
        assert k13["psu_model_name"] == "ББП Резерв 50-5А (Акб. 12В 7 А/ч)"
        assert k13["emergency_clear_width_mm"] == pw
        assert (k13["cable_entries"][0]["x_mm"], k13["cable_entries"][0]["y_mm"], k13["cable_entries"][0]["diameter_mm"]) == (0.0, 0.0, 15.0)
        assert {(mh["x_mm"], mh["y_mm"], mh["diameter_mm"]) for mh in k13["mount_holes"]} == {
            (0.0, -60.5, 10.5), (-52.39, 30.25, 10.5), (52.39, 30.25, 10.5)
        }

    # 8. OXGARD_K14_1000
    k14 = eq_map["OXGARD_K14_1000"]
    assert k14["total_width_mm"] == 1200.0
    assert k14["passage_width_mm"] == 936.0
    assert k14["opening_radius_mm"] == 1068.0
    assert k14["emergency_clear_width_mm"] == 1000.0
    k14_xs = [l[0] for l in k14["custom_contour"]["lines"]] + [l[2] for l in k14["custom_contour"]["lines"]]
    assert max(k14_xs) == 1068.0

    # 9. OXGARD_QL04_*
    for code in ("OXGARD_QL04_660", "OXGARD_QL04_900"):
        ql = eq_map[code]
        assert ql["power_type"] == "12v_external"
        assert ql["psu_model_name"] == "ББП Резерв 10А (12V, 1 БП на каждую створку)"

    # 10. OXGARD_T05_*, OXGARD_T03, OXGARD_T03D
    for code in ("OXGARD_T05_660", "OXGARD_T05_900"):
        t05 = eq_map[code]
        assert t05["power_type"] == "12v_external"
        assert t05["psu_model_name"] == "Блок питания 12V 10A (Oxgard T-05)"
        assert t05["inter_pedestal_cable"] == "UTP Cat.5e"
        for variant in (t05["custom_contour"], t05["custom_contour"]["center_variant"]):
            ys = [p[1] for p in variant["fill_polygons"][0]]
            assert (min(ys), max(ys)) == (-750.0, 750.0)
    assert eq_map["OXGARD_T03"]["passage_width_mm"] == 755.0
    assert eq_map["OXGARD_T03"]["total_width_mm"] == 975.0
    t03d_ys = [p[1] for p in eq_map["OXGARD_T03D"]["custom_contour"]["fill_polygons"][0]]
    assert (min(t03d_ys), max(t03d_ys)) == (-753.0, 753.0)

    # 11. ZKTeco & OMA
    assert {(m["x_mm"], m["y_mm"], m["diameter_mm"], m["slot_length_mm"], m["slot_dir"]) for m in eq_map["ZKTECO_TS1000PRO"]["mount_holes"]} == {
        (-123.7, -160.0, 25.0, 40.0, "x"), (-123.7, 160.0, 25.0, 40.0, "x"),
        (-66.3, -160.0, 25.0, 40.0, "x"), (-66.3, 160.0, 25.0, 40.0, "x"),
    }
    assert {(m["x_mm"], m["y_mm"], m["diameter_mm"], m["slot_length_mm"], m["slot_dir"]) for m in eq_map["ZKTECO_TS1000M"]["mount_holes"]} == {
        (-67.0, 158.0, 22.0, 32.0, "x"), (-67.0, -158.0, 22.0, 32.0, "x"),
        (-113.0, 158.0, 22.0, 32.0, "x"), (-113.0, -158.0, 22.0, 32.0, "x"),
    }
    assert {(m["x_mm"], m["y_mm"], m["diameter_mm"], m["slot_length_mm"], m["slot_dir"]) for m in eq_map["ZKTECO_TS1200"]["mount_holes"]} == {
        (-75.0, -200.0, 16.0, 36.0, "y"), (75.0, -200.0, 16.0, 36.0, "y"),
        (-75.0, 0.0, 16.0, 36.0, "y"), (75.0, 0.0, 16.0, 36.0, "y"),
        (-75.0, 200.0, 16.0, 36.0, "y"), (75.0, 200.0, 16.0, 36.0, "y"),
    }
    oma = eq_map["OMA_TURNSTILE"]
    assert {(m["x_mm"], m["y_mm"], m["diameter_mm"]) for m in oma["mount_holes"]} == {
        (-75.4, -177.0, 12.0), (-75.4, 177.0, 12.0), (-78.5, -225.1, 12.0), (-78.5, 225.1, 12.0)
    }
    assert {(ce["x_mm"], ce["y_mm"], ce["diameter_mm"], ce["max_cables"]) for ce in oma["cable_entries"]} == {
        (-84.4, 50.0, 30.0, 4), (-84.4, -50.0, 30.0, 4)
    }


def test_slot_dir_rendering_diameters_and_dxf_cable_grouping(tmp_path):
    # Pydantic MountHole & TurnstileGateModel preserve slot_dir
    mh = MountHole(x_mm=10.0, y_mm=20.0, diameter_mm=12.0, slot_length_mm=30.0, slot_dir="x")
    assert mh.slot_dir == "x"
    gate_model = TurnstileGateModel(
        code="TEST_SLOTS",
        name="Test Slots",
        category="tripod",
        mount_holes=[mh],
    )
    assert gate_model.mount_holes[0].slot_dir == "x"

    db_path = tmp_path / "slots_dxf.db"
    init_db(db_path)
    seed_all(db_path)
    eq_map = get_equipment_map(db_path)
    dev_map = get_devices_map(db_path)

    # Horizontal slots in SVG (HF_SG04 has slot_length=51, d=16, slot_dir="x")
    sg_scene = build_plan_scene(
        OpeningConfig(opening_width_mm=2400.0, items=[PlacedItem(instance_id="sg", catalog_code="HF_SG04", lanes=1)]),
        eq_map,
    )
    sg_svg = render_plan_svg(sg_scene)
    sg_root = ET.fromstring(sg_svg)
    slot_rects_sg = [
        el for el in sg_root.iter()
        if el.tag.endswith("rect") and el.attrib.get("stroke") == "#64748B"
    ]
    assert len(slot_rects_sg) >= 8
    assert all(float(r.attrib["width"]) > float(r.attrib["height"]) for r in slot_rects_sg)

    # Vertical slots in SVG & DXF (HF_TR04 has slot_length=26, d=16, slot_dir="y")
    tr_scene = build_plan_scene(
        OpeningConfig(
            opening_width_mm=1800.0,
            show_cabling=True,
            items=[
                PlacedItem(
                    instance_id="tr",
                    catalog_code="HF_TR04",
                    entry_devices=["RA08_TABLET"],
                    exit_devices=["QR_RFID_EMBED"],
                )
            ],
        ),
        eq_map,
    )
    tr_svg = render_plan_svg(tr_scene)
    tr_root = ET.fromstring(tr_svg)
    slot_rects_tr = [
        el for el in tr_root.iter()
        if el.tag.endswith("rect") and el.attrib.get("stroke") == "#64748B"
    ]
    assert len(slot_rects_tr) == 4
    assert all(float(r.attrib["height"]) > float(r.attrib["width"]) for r in slot_rects_tr)

    # DXF export: vertical slots must be LINE+ARC without any extra CIRCLE on UNIVERSE_ANCHORS
    tr_cabling = build_cabling_plan(tr_scene, dev_map)
    tr_dxf = tmp_path / "tr04.dxf"
    export_scene_to_dxf(tr_scene, tr_cabling, tr_dxf)
    tr_doc = ezdxf.readfile(str(tr_dxf))
    tr_blk = next(b for b in tr_doc.blocks if b.name.startswith("TZ_HF_TR04"))
    anchor_circles = [e for e in tr_blk if e.dxftype() == "CIRCLE" and e.dxf.layer == "UNIVERSE_ANCHORS"]
    anchor_arcs = [e for e in tr_blk if e.dxftype() == "ARC" and e.dxf.layer == "UNIVERSE_ANCHORS"]
    assert anchor_circles == []
    assert len(anchor_arcs) == 8  # 2 semicircular caps per vertical slot * 4 slots

    # Cable label grouping in DXF: multiple tags sharing an endpoint are joined with ", "
    cable_texts = [
        e.dxf.text for e in tr_doc.modelspace()
        if e.dxftype() == "TEXT" and e.dxf.layer == "UNIVERSE_CABLES"
    ]
    assert any(", " in txt for txt in cable_texts), f"Expected grouped cable labels, got {cable_texts}"

    # Exact diameters Ø10.5 (K13) and Ø11.0 (QL04) in detail SVG and DXF
    k13_det = build_equipment_detail_svg(eq_map["OXGARD_K13_1000"])
    ql04_det = build_equipment_detail_svg(eq_map["OXGARD_QL04_660"])
    assert "Ø10.5" in k13_det
    assert 'r="5.5"' in ql04_det

    k13_scene = build_plan_scene(
        OpeningConfig(opening_width_mm=2000.0, items=[PlacedItem(instance_id="k13", catalog_code="OXGARD_K13_1000")]),
        eq_map,
    )
    k13_dxf = tmp_path / "k13.dxf"
    export_scene_to_dxf(k13_scene, build_cabling_plan(k13_scene, dev_map), k13_dxf)
    k13_doc = ezdxf.readfile(str(k13_dxf))
    k13_blk = next(b for b in k13_doc.blocks if b.name.startswith("TZ_OXGARD_K13"))
    k13_radii = sorted(round(e.dxf.radius, 2) for e in k13_blk if e.dxftype() == "CIRCLE" and e.dxf.layer == "UNIVERSE_ANCHORS")
    assert k13_radii == [5.25, 5.25, 5.25]

    ql_scene = build_plan_scene(
        OpeningConfig(opening_width_mm=2400.0, items=[PlacedItem(instance_id="ql", catalog_code="OXGARD_QL04_660", lanes=1)]),
        eq_map,
    )
    ql_dxf = tmp_path / "ql04.dxf"
    export_scene_to_dxf(ql_scene, build_cabling_plan(ql_scene, dev_map), ql_dxf)
    ql_doc = ezdxf.readfile(str(ql_dxf))
    ql_blk = next(b for b in ql_doc.blocks if b.name.startswith("TZ_OXGARD_QL04"))
    ql_radii = {round(e.dxf.radius, 2) for e in ql_blk if e.dxftype() == "CIRCLE" and e.dxf.layer == "UNIVERSE_ANCHORS"}
    assert ql_radii == {5.5}

    # Horizontal slots in DXF (HF_SG04: 4 slots 51x16, slot_dir="x")
    sg_scene = build_plan_scene(
        OpeningConfig(opening_width_mm=2000.0, items=[PlacedItem(instance_id="sg", catalog_code="HF_SG04", lanes=1)]),
        eq_map,
    )
    sg_dxf = tmp_path / "sg04.dxf"
    export_scene_to_dxf(sg_scene, build_cabling_plan(sg_scene, dev_map), sg_dxf)
    sg_doc = ezdxf.readfile(str(sg_dxf))
    sg_blk = next(b for b in sg_doc.blocks if b.name.startswith("TZ_HF_SG04"))
    assert [e for e in sg_blk if e.dxftype() == "CIRCLE" and e.dxf.layer == "UNIVERSE_ANCHORS"] == []
    assert len([e for e in sg_blk if e.dxftype() == "ARC" and e.dxf.layer == "UNIVERSE_ANCHORS"]) == 8

    # Mixed slots in DXF (CARDDEX_XTA04: 8 slots 24.4x16.8 across both posts)
    xta_scene = build_plan_scene(
        OpeningConfig(opening_width_mm=2200.0, items=[PlacedItem(instance_id="xta", catalog_code="CARDDEX_XTA04")]),
        eq_map,
    )
    xta_dxf = tmp_path / "xta04.dxf"
    export_scene_to_dxf(xta_scene, build_cabling_plan(xta_scene, dev_map), xta_dxf)
    xta_doc = ezdxf.readfile(str(xta_dxf))
    xta_blk = next(b for b in xta_doc.blocks if b.name.startswith("TZ_CARDDEX_XTA04"))
    assert [e for e in xta_blk if e.dxftype() == "CIRCLE" and e.dxf.layer == "UNIVERSE_ANCHORS"] == []
    assert len([e for e in xta_blk if e.dxftype() == "ARC" and e.dxf.layer == "UNIVERSE_ANCHORS"]) == 16


def test_importer_arc_flange_k13_centering(tmp_path):
    arc_dxf = tmp_path / "k13_arc.dxf"
    doc = ezdxf.new("R2018")
    blk = doc.blocks.new(name="Oxgard_K13_ARC")
    cx, cy = 500.0, 300.0
    # Flange Ø145 represented by an ARC (12°..348° open at leaf attachment, no CIRCLE entity)
    blk.add_arc((cx, cy), 72.5, 12.0, 348.0)
    blk.add_circle((cx, cy), 7.5)
    blk.add_lwpolyline(
        [(cx, cy - 15.0), (cx + 1051.5, cy - 15.0), (cx + 1051.5, cy + 15.0), (cx, cy + 15.0)],
        close=True,
    )
    doc.saveas(str(arc_dxf))

    blocks = extract_blocks_from_cad(arc_dxf)
    assert len(blocks) == 1
    b = blocks[0]
    assert b["category"] == "swing_gate"
    assert abs(b["body_width_mm"] - 145.0) < 0.5
    assert abs(b["body_length_mm"] - 145.0) < 0.5
    assert abs(b["total_width_mm"] - 1124.0) < 0.5
    poly_xs = [px for poly in b["custom_contour"]["polylines"] for px, _ in poly]
    assert abs(min(poly_xs) - (-72.5)) < 1.0
    assert abs(max(poly_xs) - 1051.5) < 1.0
