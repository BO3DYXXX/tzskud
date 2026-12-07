"""Project persistence and PDF / DXF / ZIP export endpoints."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from app.config import UPLOAD_DIR
from app.database import (
    delete_project,
    get_devices_map,
    get_equipment_map,
    get_project,
    list_authors,
    list_companies,
    list_projects,
    save_project,
)
from app.models import ProjectPayload
from app.services.cabling import build_cabling_plan
from app.services.cad_service import export_scene_to_dxf, overlay_scene_on_client_cad
from app.services.geometry import build_plan_scene
from app.services.pdf_builder import build_project_zip, compile_tz_pdf

router = APIRouter(prefix="/api", tags=["projects-export"])


@router.get("/projects")
def api_list_projects() -> list[dict[str, Any]]:
    return list_projects()


@router.get("/projects/{project_id}")
def api_get_project(project_id: int) -> dict[str, Any]:
    proj = get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Проект не найден")
    return proj


@router.post("/projects")
def api_save_project(payload: ProjectPayload) -> dict[str, Any]:
    return save_project(payload.model_dump())


@router.delete("/projects/{project_id}")
def api_delete_project(project_id: int) -> dict[str, bool]:
    if not delete_project(project_id):
        raise HTTPException(status_code=404, detail="Проект не найден")
    return {"deleted": True}


def _resolve_context(payload: ProjectPayload) -> tuple[dict, dict, Any, Any, str | None, Path | None]:
    companies = {c["code"]: c for c in list_companies()}
    company = companies.get(payload.company_code) or next(iter(companies.values()), {})
    authors = {a["id"]: a for a in list_authors()}
    author = authors.get(payload.author_id) or next(iter(authors.values()), {"full_name": "Инженер СКУД"})

    eq_map = get_equipment_map()
    dev_map = get_devices_map()
    scene = build_plan_scene(payload.opening, eq_map)
    cabling = build_cabling_plan(scene, dev_map)

    plan_svg_override: str | None = None
    overlaid_dxf: Path | None = None
    if payload.use_cad_overlay_in_pdf and payload.opening.cad_overlay:
        ov = payload.opening.cad_overlay
        session_dir = UPLOAD_DIR / ov.session_id
        src_dxf = session_dir / "source.dxf"
        if not src_dxf.exists():
            # check meta.json
            meta_file = session_dir / "meta.json"
            if meta_file.exists():
                import json
                src_dxf = Path(json.loads(meta_file.read_text(encoding="utf-8"))["dxf_path"])
        if src_dxf.exists():
            out_dxf = session_dir / "merged_layout.dxf"
            res = overlay_scene_on_client_cad(
                session_dxf_path=src_dxf,
                scene=scene,
                cabling=cabling,
                point_a=ov.point_a,
                point_b=ov.point_b,
                unit_scale_to_mm=ov.unit_scale_to_mm,
                flip_side=ov.flip_side,
                visible_layers=ov.visible_layers or None,
                crop_box=ov.crop_box,
                out_dxf_path=out_dxf,
            )
            plan_svg_override = res["overlay_svg"]
            overlaid_dxf = out_dxf

    return company, author, scene, cabling, plan_svg_override, overlaid_dxf


@router.post("/export/pdf")
def api_export_pdf(payload: ProjectPayload) -> Response:
    company, author, scene, cabling, plan_svg_override, _ = _resolve_context(payload)
    with tempfile.TemporaryDirectory() as tmpdir:
        out_pdf = Path(tmpdir) / "TZ_SKUD.pdf"
        compile_tz_pdf(
            company=company,
            author=author,
            client=payload.client.model_dump(),
            scene=scene,
            cabling=cabling,
            out_pdf_path=out_pdf,
            include_it_section=payload.include_it_section,
            plan_svg_override=plan_svg_override,
        )
        pdf_bytes = out_pdf.read_bytes()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="TZ_SKUD.pdf"'},
    )


@router.post("/export/dxf")
def api_export_dxf(payload: ProjectPayload) -> Response:
    _, _, scene, cabling, _, overlaid_dxf = _resolve_context(payload)
    if overlaid_dxf and overlaid_dxf.exists():
        dxf_bytes = overlaid_dxf.read_bytes()
    else:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dxf = Path(tmpdir) / "layout.dxf"
            export_scene_to_dxf(scene, cabling, out_dxf)
            dxf_bytes = out_dxf.read_bytes()
    return Response(
        content=dxf_bytes,
        media_type="application/dxf",
        headers={"Content-Disposition": 'attachment; filename="SKUD_layout.dxf"'},
    )


@router.post("/export/zip")
def api_export_zip(payload: ProjectPayload) -> Response:
    company, author, scene, cabling, plan_svg_override, overlaid_dxf = _resolve_context(payload)
    with tempfile.TemporaryDirectory() as tmpdir:
        out_zip = Path(tmpdir) / "TZ_SKUD_package.zip"
        build_project_zip(
            company=company,
            author=author,
            client=payload.client.model_dump(),
            scene=scene,
            cabling=cabling,
            out_zip_path=out_zip,
            include_it_section=payload.include_it_section,
            plan_svg_override=plan_svg_override,
            overlaid_dxf_path=overlaid_dxf,
        )
        zip_bytes = out_zip.read_bytes()
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="TZ_SKUD_package.zip"'},
    )
