"""Client DWG/DXF upload, sample loading, and 2-point angled overlay endpoints."""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.config import EXPORT_DIR, UPLOAD_DIR, save_settings
from app.database import get_devices_map, get_equipment_map
from app.models import CadOverlayRequest
from app.services.cabling import build_cabling_plan
from app.services.cad_converter import get_converter_status
from app.services.cad_service import ensure_sample_dxf_plans, overlay_scene_on_client_cad, parse_client_cad
from app.services.geometry import build_plan_scene

router = APIRouter(prefix="/api/cad", tags=["cad"])


class ConverterConfigRequest(BaseModel):
    oda_converter_path: str = ""


@router.get("/status")
def api_cad_status() -> dict[str, Any]:
    return get_converter_status()


@router.post("/converter-config")
def api_set_converter_config(cfg: ConverterConfigRequest) -> dict[str, Any]:
    save_settings({"oda_converter_path": cfg.oda_converter_path.strip()})
    return get_converter_status()


@router.get("/samples")
def api_list_samples() -> list[dict[str, str]]:
    return ensure_sample_dxf_plans()


def _create_session_from_file(src_path: Path, display_name: str) -> dict[str, Any]:
    session_id = uuid.uuid4().hex[:12]
    session_dir = UPLOAD_DIR / session_id
    session_dir.mkdir(parents=True, exist_ok=True)
    staged = session_dir / f"source{src_path.suffix.lower()}"
    shutil.copy2(src_path, staged)

    try:
        parsed = parse_client_cad(staged, session_dir)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    meta = {
        "session_id": session_id,
        "filename": display_name,
        "dxf_path": parsed["dxf_path"],
    }
    (session_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")

    return {
        "session_id": session_id,
        "filename": display_name,
        "layers": parsed["layers"],
        "bounds": parsed["bounds"],
        "suggested_unit_scale": parsed["suggested_unit_scale"],
        "snap_points": parsed["snap_points"],
        "preview_svg": parsed["preview_svg"],
    }


@router.post("/load-sample/{sample_id}")
def api_load_sample(sample_id: str) -> dict[str, Any]:
    samples = {s["id"]: s for s in ensure_sample_dxf_plans()}
    sample = samples.get(sample_id)
    if not sample:
        raise HTTPException(status_code=404, detail="Демо-план не найден")
    return _create_session_from_file(Path(sample["path"]), f"{sample_id}.dxf")


@router.post("/upload")
async def api_upload_cad(file: UploadFile = File(...)) -> dict[str, Any]:
    fname = file.filename or "plan.dxf"
    suffix = Path(fname).suffix.lower()
    if suffix not in (".dxf", ".dwg"):
        raise HTTPException(status_code=400, detail="Допустимы только файлы .dwg и .dxf")

    session_id = uuid.uuid4().hex[:12]
    session_dir = UPLOAD_DIR / session_id
    session_dir.mkdir(parents=True, exist_ok=True)
    staged = session_dir / f"source{suffix}"
    with staged.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        parsed = parse_client_cad(staged, session_dir)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    meta = {
        "session_id": session_id,
        "filename": fname,
        "dxf_path": parsed["dxf_path"],
    }
    (session_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")

    return {
        "session_id": session_id,
        "filename": fname,
        "layers": parsed["layers"],
        "bounds": parsed["bounds"],
        "suggested_unit_scale": parsed["suggested_unit_scale"],
        "snap_points": parsed["snap_points"],
        "preview_svg": parsed["preview_svg"],
    }


@router.post("/overlay")
def api_overlay_cad(req: CadOverlayRequest) -> dict[str, Any]:
    session_dir = UPLOAD_DIR / req.session_id
    meta_path = session_dir / "meta.json"
    if not meta_path.exists():
        raise HTTPException(status_code=404, detail="CAD-сессия не найдена")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    dxf_path = Path(meta["dxf_path"])

    eq_map = get_equipment_map()
    dev_map = get_devices_map()
    scene = build_plan_scene(req.opening, eq_map)
    cabling = build_cabling_plan(scene, dev_map)

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    out_dxf = session_dir / "merged_layout.dxf"
    res = overlay_scene_on_client_cad(
        session_dxf_path=dxf_path,
        scene=scene,
        cabling=cabling,
        point_a=req.point_a,
        point_b=req.point_b,
        unit_scale_to_mm=req.unit_scale_to_mm,
        flip_side=req.flip_side,
        visible_layers=req.visible_layers or None,
        crop_box=req.crop_box,
        out_dxf_path=out_dxf,
    )
    (session_dir / "latest_overlay.svg").write_text(res["overlay_svg"], encoding="utf-8")

    return {
        "overlay_svg": res["overlay_svg"],
        "detected_width_mm": res["detected_width_mm"],
        "angle_deg": res["angle_deg"],
        "warnings": scene.warnings,
        "download_dxf_url": f"/api/cad/download/{req.session_id}/dxf",
        "download_dwg_url": f"/api/cad/download/{req.session_id}/dwg" if res["out_dwg_path"] else None,
    }


@router.get("/download/{session_id}/{fmt}")
def api_download_overlaid_cad(session_id: str, fmt: str) -> FileResponse:
    session_dir = UPLOAD_DIR / session_id
    if fmt == "dxf":
        target = session_dir / "merged_layout.dxf"
        if not target.exists():
            raise HTTPException(status_code=404, detail="DXF ещё не сформирован")
        return FileResponse(path=str(target), filename="Входная_группа_с_СКУД.dxf", media_type="application/dxf")
    if fmt == "dwg":
        target = session_dir / "merged_layout.dwg"
        if not target.exists():
            raise HTTPException(status_code=404, detail="DWG конвертер не настроен")
        return FileResponse(path=str(target), filename="Входная_группа_с_СКУД.dwg", media_type="application/acad")
    raise HTTPException(status_code=400, detail="Неверный формат")
