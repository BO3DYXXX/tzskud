"""Tests for BOM, cable schedule, and Russian TZ prose synchronization."""

from __future__ import annotations

from app.database import get_devices_map, get_equipment_map, init_db
from app.models import OpeningConfig, PlacedItem
from app.seed import seed_all
from app.services.cabling import build_cabling_plan
from app.services.geometry import build_plan_scene


def _setup_maps(tmp_path):
    db_path = tmp_path / "test_cabling.db"
    init_db(db_path)
    seed_all(db_path)
    return get_equipment_map(db_path), get_devices_map(db_path)


def test_alga_configuration_bom_cables_and_tz_sync(tmp_path):
    eq_map, dev_map = _setup_maps(tmp_path)
    opening = OpeningConfig(
        opening_width_mm=3722.0,
        show_cabling=True,
        cable_tag_style="ru",
        items=[
            PlacedItem(
                instance_id="t1",
                catalog_code="HF_TR04",
                gap_before_mm=60,
                entry_devices=["RA08_TABLET"],
                exit_devices=["QR_RFID_EMBED"],
                common_devices=["REMOTE_WIRELESS"],
            ),
            PlacedItem(
                instance_id="t2",
                catalog_code="HF_TR04",
                gap_before_mm=40,
                entry_devices=["RA08_TABLET"],
                exit_devices=["QR_RFID_EMBED"],
                common_devices=["REMOTE_WIRELESS"],
            ),
            PlacedItem(
                instance_id="k1",
                catalog_code="CARDDEX_XTA04",
                gap_before_mm=40,
            ),
        ],
    )
    scene = build_plan_scene(opening, eq_map)
    cabling = build_cabling_plan(scene, dev_map)

    bom_by_name = {r["name"]: r["qty"] for r in cabling.equipment_list}
    assert bom_by_name["Тумбовый турникет HF-TR04"] == 2
    assert bom_by_name["Секция «Антипаника» Carddex XTA-04"] == 1
    assert bom_by_name["ББП Резерв 50-5А (Акб. 12В 7 А/ч)"] == 1
    assert bom_by_name["Аккумуляторная батарея 12В 7 А"] == 1
    assert bom_by_name['Планшет 8" HFSecurity RA-08 (Face ID, RFID, QR, Вены ладони) + стойка'] == 2
    assert bom_by_name["Терминал доступа QR+RFID (Mifare) / DW200"] == 2

    tags = {c.tag for c in cabling.cables}
    assert {"П1", "П2", "П3", "АП1", "АП2", "АП3", "СР1.1", "СР1.2", "СР2.1", "СР2.2"}.issubset(tags)

    # Ensure every generated tag appears in TZ text sections
    all_prose = cabling.tz_sections["configuration"] + " " + " ".join(
        " ".join(s["power"] + s["aps"] + s["scs"]) for s in cabling.tz_sections["per_model_sections"]
    )
    for tag in ("П1", "П2", "П3", "АП1", "СР1.1", "СР2.2"):
        assert tag in all_prose
    assert "беспроводными пультами" in cabling.tz_sections["configuration"]


def test_corridor_pedestals_bom_splitting_and_jumpers(tmp_path):
    eq_map, dev_map = _setup_maps(tmp_path)
    opening = OpeningConfig(
        opening_width_mm=2400.0,
        show_cabling=True,
        items=[
            PlacedItem(
                instance_id="sg1",
                catalog_code="HF_ST02",
                lanes=2,
                gap_before_mm=80,
                entry_devices=["RA08_TABLET"],
                exit_devices=["QR_RFID_EMBED"],
            )
        ],
    )
    scene = build_plan_scene(opening, eq_map)
    cabling = build_cabling_plan(scene, dev_map)

    bom_by_name = {r["name"]: r["qty"] for r in cabling.equipment_list}
    assert bom_by_name["Турникет крайний элемент HF-ST-02"] == 2
    assert bom_by_name["Турникет центральный элемент HF-ST-02C"] == 1
    assert scene.metrics["occupied_width_mm"] == 2064.0  # 80 + 1984
    assert any(c.system == "INTER" for c in cabling.cables)


def test_oxgard_k14_with_wired_remote(tmp_path):
    eq_map, dev_map = _setup_maps(tmp_path)
    opening = OpeningConfig(
        opening_width_mm=1400.0,
        items=[
            PlacedItem(
                instance_id="g1",
                catalog_code="OXGARD_K14_1000",
                gap_before_mm=60,
                common_devices=["REMOTE_UPU02"],
            )
        ],
    )
    scene = build_plan_scene(opening, eq_map)
    cabling = build_cabling_plan(scene, dev_map)
    bom_by_name = {r["name"]: r["qty"] for r in cabling.equipment_list}
    assert bom_by_name["Блок питания S-600-24 (24V 25A)"] == 1
    assert any(c.tag == "ПУ1" and c.system == "CONTROL" for c in cabling.cables)
