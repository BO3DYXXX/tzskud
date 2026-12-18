"""Catalog CRUD and CAD block import endpoints."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response

from app.config import INPUT_DIR, UPLOAD_DIR
from app.database import (
    delete_device,
    delete_equipment,
    get_equipment_map,
    list_devices,
    list_equipment,
    upsert_device,
    upsert_equipment,
)
from app.models import ControlDeviceModel, TurnstileGateModel
from app.services.dwg_library_importer import extract_blocks_from_cad
from app.services.geometry import build_equipment_detail_svg

router = APIRouter(prefix="/api/catalog", tags=["catalog"])


@router.get("/equipment")
def api_list_equipment() -> list[dict[str, Any]]:
    return list_equipment()


@router.post("/equipment")
def api_upsert_equipment(item: TurnstileGateModel) -> dict[str, Any]:
    return upsert_equipment(item.model_dump())


@router.put("/equipment/{code}")
def api_update_equipment(code: str, item: TurnstileGateModel) -> dict[str, Any]:
    data = item.model_dump()
    data["code"] = code
    return upsert_equipment(data)


@router.delete("/equipment/{code}")
def api_delete_equipment(code: str) -> dict[str, bool]:
    ok = delete_equipment(code)
    if not ok:
        raise HTTPException(status_code=404, detail="Оборудование не найдено")
    return {"deleted": True}


@router.get("/equipment/{code}/svg")
def api_equipment_svg(code: str) -> Response:
    eq_map = get_equipment_map()
    eq = eq_map.get(code)
    if not eq:
        raise HTTPException(status_code=404, detail="Оборудование не найдено")
    return Response(content=build_equipment_detail_svg(eq), media_type="image/svg+xml")


@router.get("/devices")
def api_list_devices() -> list[dict[str, Any]]:
    return list_devices()


@router.post("/devices")
def api_upsert_device(item: ControlDeviceModel) -> dict[str, Any]:
    return upsert_device(item.model_dump())


@router.put("/devices/{code}")
def api_update_device(code: str, item: ControlDeviceModel) -> dict[str, Any]:
    data = item.model_dump()
    data["code"] = code
    return upsert_device(data)


@router.delete("/devices/{code}")
def api_delete_device(code: str) -> dict[str, bool]:
    ok = delete_device(code)
    if not ok:
        raise HTTPException(status_code=404, detail="Устройство не найдено")
    return {"deleted": True}


def _block_to_equipment_payload(b: dict[str, Any]) -> dict[str, Any]:
    return {
        "code": b["suggested_code"],
        "name": b["name"],
        "brand": "CAD Import",
        "category": b["category"],
        "topology": b.get("topology", "standalone"),
        "shape": b.get("shape", "custom_cad"),
        "body_length_mm": b["body_length_mm"],
        "body_width_mm": b["body_width_mm"],
        "passage_width_mm": b.get("passage_width_mm", 500.0),
        "total_width_mm": b["total_width_mm"],
        "cable_entries": b.get("cable_entries", []),
        "mount_holes": b.get("mount_holes", []),
        "custom_contour": b.get("custom_contour"),
    }


def _attach_preview_svgs(blocks: list[dict[str, Any]]) -> None:
    for b in blocks:
        b["preview_svg"] = build_equipment_detail_svg(_block_to_equipment_payload(b))


@router.post("/import-cad")
async def api_import_cad_blocks(file: UploadFile = File(...), auto_save: bool = False) -> dict[str, Any]:
    suffix = Path(file.filename or "library.dxf").suffix.lower()
    if suffix not in (".dxf", ".dwg"):
        raise HTTPException(status_code=400, detail="Поддерживаются только .dxf и .dwg файлы")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir) / f"lib_upload{suffix}"
        with tmp_path.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        try:
            blocks = extract_blocks_from_cad(tmp_path)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    _attach_preview_svgs(blocks)

    imported_codes: list[str] = []
    if auto_save:
        for b in blocks:
            saved = upsert_equipment(_block_to_equipment_payload(b))
            imported_codes.append(saved["code"])

    return {"blocks": blocks, "imported_codes": imported_codes}


@router.post("/import-input-library")
def api_import_input_library() -> dict[str, Any]:
    """Scan input/ for Турникеты_.dwg / .dxf and extract CAD blocks if converter is available."""
    candidates = [
        INPUT_DIR / "Турникеты_.dxf",
        INPUT_DIR / "Турникеты_.dwg",
    ]
    target = next((p for p in candidates if p.exists()), None)
    if not target:
        raise HTTPException(status_code=404, detail="Файл Турникеты_.dwg / .dxf не найден в папке input/")
    try:
        blocks = extract_blocks_from_cad(target)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _attach_preview_svgs(blocks)
    return {"source": str(target), "blocks": blocks}
