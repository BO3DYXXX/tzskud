"""Layout auto-solver and live 2D/cabling preview endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.database import get_devices_map, get_equipment_map
from app.models import OpeningConfig, SuggestRequest
from app.services.cabling import build_cabling_plan
from app.services.geometry import build_plan_scene
from app.services.solver import suggest_layouts
from app.services.svg_renderer import render_cables_schematic_svg, render_plan_svg

router = APIRouter(prefix="/api/layout", tags=["layout"])


@router.post("/suggest")
def api_suggest_layouts(req: SuggestRequest) -> dict[str, Any]:
    eq_map = get_equipment_map()
    variants = suggest_layouts(req, eq_map)
    return {"variants": variants}


@router.post("/preview")
def api_preview_layout(opening: OpeningConfig) -> dict[str, Any]:
    eq_map = get_equipment_map()
    dev_map = get_devices_map()
    scene = build_plan_scene(opening, eq_map)
    cabling = build_cabling_plan(scene, dev_map)
    plan_svg = render_plan_svg(scene, theme="editor")
    cables_svg = render_cables_schematic_svg(scene, cabling)

    return {
        "plan_svg": plan_svg,
        "cables_svg": cables_svg,
        "bom": cabling.equipment_list,
        "cables": [
            {
                "tag": c.tag,
                "system": c.system,
                "cable_type": c.cable_type,
                "source_node": c.source_node,
                "target_unit": c.target_unit,
                "target_pedestal_label": c.target_pedestal_label,
                "description": c.description,
            }
            for c in cabling.cables
        ],
        "tz_sections": cabling.tz_sections,
        "warnings": scene.warnings,
        "metrics": scene.metrics,
    }
