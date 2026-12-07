"""Tests for SVG rendering, DXF export, 2-point angled client overlay, and CAD block import."""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET

import ezdxf

from app.database import get_devices_map, get_equipment_map, init_db
from app.models import OpeningConfig, PlacedItem
from app.seed import seed_all
from app.services.cabling import build_cabling_plan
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
