"""End-to-end API, Typst PDF compilation, and ZIP package tests."""

from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.main import app


def test_end_to_end_api_pdf_and_zip(tmp_path, monkeypatch):
    import app.config as cfg
    import app.database as db
    import app.routers.cad as cad_router
    import app.routers.projects as proj_router
    import app.services.cad_service as cad_srv

    test_data = tmp_path / "data"
    monkeypatch.setattr(cfg, "DATA_DIR", test_data)
    monkeypatch.setattr(cfg, "DB_PATH", test_data / "tz_test.db")
    monkeypatch.setattr(cfg, "UPLOAD_DIR", test_data / "uploads")
    monkeypatch.setattr(cfg, "EXPORT_DIR", test_data / "exports")
    monkeypatch.setattr(cfg, "SAMPLES_DIR", test_data / "samples")
    monkeypatch.setattr(db, "DB_PATH", test_data / "tz_test.db")
    monkeypatch.setattr(cad_router, "UPLOAD_DIR", test_data / "uploads")
    monkeypatch.setattr(cad_router, "EXPORT_DIR", test_data / "exports")
    monkeypatch.setattr(proj_router, "UPLOAD_DIR", test_data / "uploads")
    monkeypatch.setattr(cad_srv, "SAMPLES_DIR", test_data / "samples")

    with TestClient(app) as client:
        # 1. Catalog & profiles loaded
        eq_res = client.get("/api/catalog/equipment")
        assert eq_res.status_code == 200
        assert len(eq_res.json()) >= 12

        comp_res = client.get("/api/profiles/companies")
        assert comp_res.status_code == 200
        assert any(c["code"] == "UNIVERSE_SOFT" for c in comp_res.json())

        # 2. Auto-suggest layout for 3722 mm
        sug_res = client.post("/api/layout/suggest", json={"opening_width_mm": 3722, "require_emergency_exit": True})
        assert sug_res.status_code == 200
        variants = sug_res.json()["variants"]
        assert len(variants) >= 1

        chosen_opening = variants[0]["opening"]
        chosen_opening["show_cabling"] = True

        # 3. Preview endpoint
        prev_res = client.post("/api/layout/preview", json=chosen_opening)
        assert prev_res.status_code == 200
        assert "<svg" in prev_res.json()["plan_svg"]

        # 4. Load sample CAD & 2-point overlay
        cad_res = client.post("/api/cad/load-sample/demo_angled_fitness_2773mm")
        assert cad_res.status_code == 200
        sid = cad_res.json()["session_id"]

        ov_res = client.post(
            "/api/cad/overlay",
            json={
                "session_id": sid,
                "point_a": [1500.0, 1200.0],
                "point_b": [3851.6, 2669.5],
                "unit_scale_to_mm": 1.0,
                "flip_side": False,
                "visible_layers": ["AR_WALLS", "AR_TEXT"],
                "opening": chosen_opening,
            },
        )
        assert ov_res.status_code == 200
        assert "<svg" in ov_res.json()["overlay_svg"]

        # 5. Export full PDF TZ (with quotes & special chars in client name)
        proj_payload = {
            "name": "Тест Алга 3722",
            "company_code": "UNIVERSE_SOFT",
            "include_it_section": True,
            "use_cad_overlay_in_pdf": False,
            "client": {
                "company_name": 'ООО СК "АЛГА"',
                "inn": "1655000001",
                "kpp": "165501001",
                "object_name": "Фитнес-клуб №1",
                "object_address": "г. Казань, ул. Спортивная, д. 5",
                "contract_number": "Договор-Счет 408/Т",
                "contract_date": "04.09.2026",
            },
            "opening": chosen_opening,
        }
        pdf_res = client.post("/api/export/pdf", json=proj_payload)
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"

        reader = PdfReader(io.BytesIO(pdf_res.content))
        assert len(reader.pages) >= 8
        full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        assert "Техническое задание" in full_text
        assert "Оглавление" in full_text
        assert "Перечень оборудования" in full_text
        assert 'ООО СК "АЛГА"' in full_text
        assert "ОШИБКА!" not in full_text

        # 6. Export full ZIP package
        zip_res = client.post("/api/export/zip", json=proj_payload)
        assert zip_res.status_code == 200
        with zipfile.ZipFile(io.BytesIO(zip_res.content)) as zf:
            names = zf.namelist()
            assert "Техническое_задание_СКУД.pdf" in names
            assert "Чертежи/Входная_группа_расстановка.pdf" in names
            assert "Чертежи/Кабельные_линии.pdf" in names
            assert "Чертежи/Входная_группа_расстановка.dxf" in names
            for n in names:
                assert zf.getinfo(n).file_size > 500
