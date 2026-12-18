"""Initial equipment, control devices, company profiles, and authors seed data."""

from __future__ import annotations

import json
from pathlib import Path

from app.database import (
    delete_equipment,
    get_conn,
    list_authors,
    list_clients,
    list_companies,
    list_devices,
    list_equipment,
    save_client,
    upsert_author,
    upsert_company,
    upsert_device,
    upsert_equipment,
)


CONTOURS_PATH = Path(__file__).resolve().parent / "cad_contours.json"


def _load_contours() -> dict[str, dict]:
    if not CONTOURS_PATH.exists():
        return {}
    return json.loads(CONTOURS_PATH.read_text(encoding="utf-8"))


_CONTOURS: dict[str, dict] = _load_contours()


SEED_EQUIPMENT: list[dict] = [
    {
        "code": "CARDDEX_STR03",
        "name": "Тумбовый турникет Carddex STR-03",
        "brand": "Carddex",
        "category": "tripod",
        "topology": "standalone",
        "shape": "rect_chamfer",
        "body_length_mm": 912.0,
        "body_width_mm": 204.0,
        "passage_width_mm": 502.0,
        "total_width_mm": 706.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "12v_external",
        "psu_model_name": "Блок питания 10A 12V",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": ["Планки антипаника Carddex PPS-06R (STR)"],
        "cable_entries": [
            {"id": "in_entry", "x_mm": -30.0, "y_mm": 411.0, "diameter_mm": 16.5, "max_cables": 2, "label": "Центр. отв. опорной пластины (вход)"},
            {"id": "in_exit", "x_mm": -30.0, "y_mm": -411.0, "diameter_mm": 16.5, "max_cables": 2, "label": "Центр. отв. опорной пластины (выход)"},
        ],
        "mount_holes": [
            {"x_mm": -75.0, "y_mm": 411.0, "diameter_mm": 16.5, "slot_length_mm": 0.0},
            {"x_mm": 15.0, "y_mm": 411.0, "diameter_mm": 16.5, "slot_length_mm": 0.0},
            {"x_mm": -75.0, "y_mm": -411.0, "diameter_mm": 16.5, "slot_length_mm": 0.0},
            {"x_mm": 15.0, "y_mm": -411.0, "diameter_mm": 16.5, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": (
            "Питание каждого турникета Carddex STR-03 осуществляется от отдельного блока питания 12В 10А. "
            "От ниши с блоками питания протянуть кабель ВВГнг(А)-LS 2х1,5 (при длине трассы более 10 м — 2х2,5). "
            "В одно отверстие основания Ø16,5 мм заводится не более двух кабелей."
        ),
        "tz_mounting_notes": (
            "В каждой из двух опорных пластин турникета имеется 3 отверстия Ø16,5 мм: крайние — для крепления "
            "на шпильки с химическим анкером, центральное (на расстоянии 411 мм от центра) — для ввода кабелей. "
            "Под центральными отверстиями (-30, ±411 мм) рекомендуется установить подрозетники Ø72 мм "
            "(вывод в полу от Ø45 мм), а кабельную трассу подводить со стороны середины тумбы в обход крайних анкеров."
        ),
    },
    {
        "code": "CARDDEX_STR01",
        "name": "Компактный турникет-трипод Carddex STR-01",
        "brand": "Carddex",
        "category": "tripod",
        "topology": "standalone",
        "shape": "compact_post",
        "body_length_mm": 780.0,
        "body_width_mm": 257.0,
        "passage_width_mm": 488.0,
        "total_width_mm": 745.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "12v_external",
        "psu_model_name": "Блок питания 10A 12V",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": ["Планки антипаника Carddex PPS-06R (STR)"],
        "cable_entries": [
            {"id": "in_cutout", "x_mm": -81.6, "y_mm": 29.5, "diameter_mm": 40.0, "max_cables": 4, "label": "Вывод кабелей (пропил 60×40, стакан Ø72 мм)"},
        ],
        "mount_holes": [
            {"x_mm": -110.0, "y_mm": -59.0, "diameter_mm": 16.5, "slot_length_mm": 0.0},
            {"x_mm": -110.0, "y_mm": 0.0, "diameter_mm": 16.5, "slot_length_mm": 0.0},
            {"x_mm": -110.0, "y_mm": 59.0, "diameter_mm": 16.5, "slot_length_mm": 0.0},
            {"x_mm": -10.0, "y_mm": -109.0, "diameter_mm": 16.5, "slot_length_mm": 0.0},
            {"x_mm": -10.0, "y_mm": 109.0, "diameter_mm": 16.5, "slot_length_mm": 0.0},
            {"x_mm": 40.0, "y_mm": -109.0, "diameter_mm": 16.5, "slot_length_mm": 0.0},
            {"x_mm": 40.0, "y_mm": 109.0, "diameter_mm": 16.5, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": "Питание от отдельного БП 12В 10А кабелем ВВГнг(А)-LS 2х1,5 (при трассе >10 м — 2х2,5).",
        "tz_mounting_notes": (
            "Крепление стойки к полу на 7 анкеров Ø16,5 мм; центральное отверстие в плите отсутствует. "
            "В задней части опорной плиты (на расстоянии ~47 мм от заднего края) требуется пропил 60×40 мм "
            "под стакан/подрозетник Ø72 мм для вывода кабелей. Положение средней пары отверстий рекомендуется "
            "сверить по фактической опорной плите перед сверлением."
        ),
    },
    {
        "code": "HF_TR04",
        "name": "Тумбовый турникет HF-TR04",
        "brand": "HFSecurity",
        "category": "tripod",
        "topology": "standalone",
        "shape": "rect_chamfer",
        "body_length_mm": 1200.0,
        "body_width_mm": 280.0,
        "passage_width_mm": 510.0,
        "total_width_mm": 790.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "230v_internal",
        "psu_model_name": "",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": [],
        "cable_entries": [
            {"id": "in_top", "x_mm": 0.0, "y_mm": 475.0, "diameter_mm": 45.0, "max_cables": 4, "label": "Точка ввода (125 мм от торца, перед пластиной)"},
            {"id": "in_bot", "x_mm": 0.0, "y_mm": -475.0, "diameter_mm": 45.0, "max_cables": 4, "label": "Точка ввода (125 мм от торца, перед пластиной)"},
        ],
        "mount_holes": [
            {"x_mm": -75.0, "y_mm": -530.0, "diameter_mm": 16.0, "slot_length_mm": 26.0, "slot_dir": "y"},
            {"x_mm": 75.0, "y_mm": -530.0, "diameter_mm": 16.0, "slot_length_mm": 26.0, "slot_dir": "y"},
            {"x_mm": -75.0, "y_mm": 530.0, "diameter_mm": 16.0, "slot_length_mm": 26.0, "slot_dir": "y"},
            {"x_mm": 75.0, "y_mm": 530.0, "diameter_mm": 16.0, "slot_length_mm": 26.0, "slot_dir": "y"},
        ],
        "tz_power_notes": (
            "Турникет HF-TR04 питается от сети переменного тока 230В (потребляемая мощность 100 Вт). "
            "Блок питания 12В 10А для планшетов и терминалов установлен внутри корпуса турникета — "
            "отдельная линия 12В к терминалам не требуется. Протянуть ВВГнг(А)-LS 3х1,5 от электрощита."
        ),
        "tz_mounting_notes": (
            "Точки ввода кабелей (вывод Ø45 мм / подрозетник Ø72 мм) расположены перед торцевыми опорными "
            "пластинами на расстоянии 125 мм от торцов тумбы. Крепление к полу выполняется через 4 продольных "
            "паза 16×26 мм по сетке 150×1060 мм; не прокладывать кабели под монтажными пластинами."
        ),
    },
    {
        "code": "HF_SG04",
        "name": "Скоростной турникет с распашными створками HF-SG04",
        "brand": "HFSecurity",
        "category": "speedgate",
        "topology": "corridor_pedestals",
        "shape": "oval",
        "body_length_mm": 1200.0,
        "body_width_mm": 200.0,
        "passage_width_mm": 730.0,
        "total_width_mm": 1130.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "230v_internal",
        "psu_model_name": "",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "UTP Cat.5e",
        "outer_pedestal_name": "Тумба турникета HF-SG04 (крайняя)",
        "center_pedestal_name": "Тумба турникета HF-SG04 (центральная)",
        "included_accessories": ["Створка из оргстекла (350 мм)", "Встроенный БП и плата управления"],
        "cable_entries": [
            {"id": "in_main", "x_mm": 0.0, "y_mm": 320.0, "diameter_mm": 32.0, "max_cables": 6, "label": "Нижний ввод в основании"},
            {"id": "in_link", "x_mm": 0.0, "y_mm": -320.0, "diameter_mm": 25.0, "max_cables": 4, "label": "Ввод межтумбовой линии"},
        ],
        "mount_holes": [
            {"x_mm": -67.0, "y_mm": -408.0, "diameter_mm": 16.0, "slot_length_mm": 51.0, "slot_dir": "x"},
            {"x_mm": 67.0, "y_mm": -408.0, "diameter_mm": 16.0, "slot_length_mm": 51.0, "slot_dir": "x"},
            {"x_mm": -67.0, "y_mm": 408.0, "diameter_mm": 16.0, "slot_length_mm": 51.0, "slot_dir": "x"},
            {"x_mm": 67.0, "y_mm": 408.0, "diameter_mm": 16.0, "slot_length_mm": 51.0, "slot_dir": "x"},
        ],
        "tz_power_notes": (
            "Каждая тумба HF-SG04 питается от сети 230В (100 Вт) кабелем ВВГнг(А)-LS 3х1,5. "
            "Между соседними тумбами прохода прокладывается межтумбовая линия связи RS-485/UTP."
        ),
        "tz_mounting_notes": (
            "Тумба крепится через 4 поперечных паза 16×51 мм (межцентровое расстояние 134 мм, ось пазов в 192 мм от торца тумбы). "
            "Стандартная ширина прохода между тумбами — 730 мм (створки 350 мм + зазор 30 мм)."
        ),
    },
    {
        "code": "HF_ST02",
        "name": "Скоростной турникет с распашными створками HF-ST-02",
        "brand": "HFSecurity",
        "category": "speedgate",
        "topology": "corridor_pedestals",
        "shape": "rect_chamfer",
        "body_length_mm": 1402.0,
        "body_width_mm": 122.0,
        "passage_width_mm": 809.0,
        "total_width_mm": 1053.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "230v_internal",
        "psu_model_name": "",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "КГППнг(А)-HF 4х0,75",
        "outer_pedestal_name": "Турникет крайний элемент HF-ST-02",
        "center_pedestal_name": "Турникет центральный элемент HF-ST-02C",
        "included_accessories": [],
        "cable_entries": [
            {"id": "in_top", "x_mm": 0.0, "y_mm": 665.0, "diameter_mm": 40.0, "max_cables": 6, "label": "Ввод кабелей (верх)"},
            {"id": "in_bot", "x_mm": 0.0, "y_mm": -665.0, "diameter_mm": 40.0, "max_cables": 6, "label": "Ввод кабелей (низ)"},
        ],
        "mount_holes": [
            {"x_mm": -25.0, "y_mm": -560.0, "diameter_mm": 12.0, "slot_length_mm": 30.0, "slot_dir": "x"},
            {"x_mm": 25.0, "y_mm": -560.0, "diameter_mm": 12.0, "slot_length_mm": 30.0, "slot_dir": "x"},
            {"x_mm": -25.0, "y_mm": -110.0, "diameter_mm": 12.0, "slot_length_mm": 30.0, "slot_dir": "x"},
            {"x_mm": 25.0, "y_mm": -110.0, "diameter_mm": 12.0, "slot_length_mm": 30.0, "slot_dir": "x"},
            {"x_mm": -25.0, "y_mm": 110.0, "diameter_mm": 12.0, "slot_length_mm": 30.0, "slot_dir": "x"},
            {"x_mm": 25.0, "y_mm": 110.0, "diameter_mm": 12.0, "slot_length_mm": 30.0, "slot_dir": "x"},
            {"x_mm": -25.0, "y_mm": 560.0, "diameter_mm": 12.0, "slot_length_mm": 30.0, "slot_dir": "x"},
            {"x_mm": 25.0, "y_mm": 560.0, "diameter_mm": 12.0, "slot_length_mm": 30.0, "slot_dir": "x"},
        ],
        "tz_power_notes": (
            "Питание 230В к каждой крайней и центральной тумбе кабелем ВВГнг(А)-LS 3х1,5 через вводы Ø40 мм в торцевых зонах (±665 мм). "
            "Между стойками прохода прокладывается межстоечная шина синхронизации КГППнг(А)-HF 4х0,75."
        ),
        "tz_mounting_notes": (
            "Узкая тумба шириной 122 мм, длина 1402 мм; крепление через 4 монтажные пластины с 8 поперечными пазами 30×12 мм. "
            "Кабельные вводы Ø40 мм расположены в торцевых зонах (±665 мм). Ширина 1 прохода по внешним габаритам 1053 мм, 2 проходов — 1984 мм."
        ),
    },
    {
        "code": "OXGARD_T01",
        "name": "Турникет-трипод Oxgard Praktika Т-01",
        "brand": "Oxgard",
        "category": "tripod",
        "topology": "standalone",
        "shape": "oval",
        "body_length_mm": 790.0,
        "body_width_mm": 345.0,
        "passage_width_mm": 515.0,
        "total_width_mm": 860.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "12v_external",
        "psu_model_name": "Блок питания 12V 5A",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": ["Преграждающие планки «Антипаника»"],
        "cable_entries": [
            {"id": "in_a", "x_mm": -90.5, "y_mm": 0.0, "diameter_mm": 40.0, "max_cables": 4, "label": "Кабельный ввод"},
        ],
        "mount_holes": [
            {"x_mm": -132.5, "y_mm": 0.0, "diameter_mm": 20.0, "slot_length_mm": 0.0},
            {"x_mm": 24.5, "y_mm": 82.2, "diameter_mm": 20.0, "slot_length_mm": 0.0},
            {"x_mm": 24.5, "y_mm": -82.2, "diameter_mm": 20.0, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": "Питание 12В от выносного БП кабелем ВВГнг(А)-LS 2х1,5 (более 10 м — 2х2,5).",
        "tz_mounting_notes": "Стойка овального сечения из библиотеки Турникеты_.dwg. Не закладывать кабели под отверстиями крепления.",
    },
    {
        "code": "OXGARD_T02",
        "name": "Турникет-трипод Oxgard Praktika Т-02",
        "brand": "Oxgard",
        "category": "tripod",
        "topology": "standalone",
        "shape": "oval",
        "body_length_mm": 1100.0,
        "body_width_mm": 200.0,
        "passage_width_mm": 640.0,
        "total_width_mm": 840.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "12v_external",
        "psu_model_name": "Блок питания 12V 5A",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": ["Преграждающие планки «Антипаника»"],
        "cable_entries": [
            {"id": "in_a", "x_mm": 0.0, "y_mm": 384.0, "diameter_mm": 32.0, "max_cables": 4, "label": "Кабельный ввод 1"},
            {"id": "in_b", "x_mm": 0.0, "y_mm": -384.0, "diameter_mm": 32.0, "max_cables": 4, "label": "Кабельный ввод 2"},
        ],
        "mount_holes": [
            {"x_mm": 0.0, "y_mm": 502.0, "diameter_mm": 12.0, "slot_length_mm": 0.0},
            {"x_mm": -50.0, "y_mm": 462.0, "diameter_mm": 12.0, "slot_length_mm": 0.0},
            {"x_mm": 50.0, "y_mm": 462.0, "diameter_mm": 12.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": 384.0, "diameter_mm": 20.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": 384.0, "diameter_mm": 20.0, "slot_length_mm": 0.0},
            {"x_mm": 0.0, "y_mm": -502.0, "diameter_mm": 12.0, "slot_length_mm": 0.0},
            {"x_mm": -50.0, "y_mm": -462.0, "diameter_mm": 12.0, "slot_length_mm": 0.0},
            {"x_mm": 50.0, "y_mm": -462.0, "diameter_mm": 12.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": -384.0, "diameter_mm": 20.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": -384.0, "diameter_mm": 20.0, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": "Питание 12В от выносного БП кабелем ВВГнг(А)-LS 2х1,5 (более 10 м — 2х2,5).",
        "tz_mounting_notes": "Тумбовый трипод Oxgard Praktika Т-02 из библиотеки Турникеты_.dwg.",
    },
    {
        "code": "OXGARD_T03",
        "name": "Тумбовый турникет Oxgard Praktika Т-03",
        "brand": "Oxgard",
        "category": "tripod",
        "topology": "standalone",
        "shape": "oval",
        "body_length_mm": 1424.0,
        "body_width_mm": 220.0,
        "passage_width_mm": 755.0,
        "total_width_mm": 975.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "12v_external",
        "psu_model_name": "Блок питания 12V 10A",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": ["Преграждающие планки «Антипаника»"],
        "cable_entries": [
            {"id": "in_a", "x_mm": 0.0, "y_mm": 587.0, "diameter_mm": 32.0, "max_cables": 4, "label": "Кабельный ввод (торц. 1)"},
            {"id": "in_b", "x_mm": 0.0, "y_mm": -587.0, "diameter_mm": 32.0, "max_cables": 4, "label": "Кабельный ввод (торц. 2)"},
            {"id": "in_c", "x_mm": 0.0, "y_mm": 500.0, "diameter_mm": 32.0, "max_cables": 4, "label": "Кабельный ввод (осн. 1)"},
            {"id": "in_d", "x_mm": 0.0, "y_mm": -500.0, "diameter_mm": 32.0, "max_cables": 4, "label": "Кабельный ввод (осн. 2)"},
        ],
        "mount_holes": [
            {"x_mm": 0.0, "y_mm": 705.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": 587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": 587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 0.0, "y_mm": -705.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": -587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": -587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": "Питание 12В от БП, кабель ВВГ 2х1,5 / 2х2,5. АПС — сухой контакт.",
        "tz_mounting_notes": "Крепление анкерами к полу по 6 точкам Ø14 мм; ввод кабелей через вводы Ø32 мм.",
    },
    {
        "code": "OXGARD_T03D",
        "name": "Тумбовый двухпроходный турникет Oxgard Praktika Т-03Д",
        "brand": "Oxgard",
        "category": "tripod",
        "topology": "standalone",
        "shape": "oval",
        "body_length_mm": 1506.0,
        "body_width_mm": 220.0,
        "passage_width_mm": 755.0,
        "total_width_mm": 1730.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "12v_external",
        "psu_model_name": "Блок питания 12V 10A",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": ["Преграждающие планки «Антипаника» (2 компл.)"],
        "cable_entries": [
            {"id": "in_a", "x_mm": 0.0, "y_mm": 587.0, "diameter_mm": 32.0, "max_cables": 4, "label": "Кабельный ввод (торц. 1)"},
            {"id": "in_b", "x_mm": 0.0, "y_mm": -587.0, "diameter_mm": 32.0, "max_cables": 4, "label": "Кабельный ввод (торц. 2)"},
            {"id": "in_c", "x_mm": 0.0, "y_mm": 500.0, "diameter_mm": 32.0, "max_cables": 4, "label": "Кабельный ввод (осн. 1)"},
            {"id": "in_d", "x_mm": 0.0, "y_mm": -500.0, "diameter_mm": 32.0, "max_cables": 4, "label": "Кабельный ввод (осн. 2)"},
        ],
        "mount_holes": [
            {"x_mm": 0.0, "y_mm": 705.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": 587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": 587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 0.0, "y_mm": -705.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": -587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": -587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": "Питание 12В от БП 10А, кабель ВВГ 2х1,5 / 2х2,5. Двухсторонняя тумба из библиотеки Турникеты_.dwg.",
        "tz_mounting_notes": "Двухпроходный тумбовый трипод (общая ширина 1730 мм), крепление на 6 анкеров Ø14 мм, вводы Ø32 мм.",
    },
    {
        "code": "OXGARD_T05_660",
        "name": "Скоростной турникет Oxgard Praktika Т-05 (модуль 660)",
        "brand": "Oxgard",
        "category": "speedgate",
        "topology": "corridor_pedestals",
        "shape": "oval",
        "body_length_mm": 1500.0,
        "body_width_mm": 200.0,
        "passage_width_mm": 660.0,
        "total_width_mm": 1060.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "12v_external",
        "psu_model_name": "Блок питания 12V 10A (Oxgard T-05)",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "UTP Cat.5e",
        "outer_pedestal_name": "Стойка крайняя Oxgard Т-05 (660)",
        "center_pedestal_name": "Стойка центральная Oxgard Т-05 (660)",
        "included_accessories": [],
        "cable_entries": [
            {"id": "in_a", "x_mm": 0.0, "y_mm": 587.0, "diameter_mm": 32.0, "max_cables": 6, "label": "Ввод кабелей 1"},
            {"id": "in_b", "x_mm": 0.0, "y_mm": -587.0, "diameter_mm": 32.0, "max_cables": 6, "label": "Ввод кабелей 2"},
            {"id": "in_c", "x_mm": 0.0, "y_mm": 500.0, "diameter_mm": 50.0, "max_cables": 6, "label": "Основной ввод 1"},
            {"id": "in_d", "x_mm": 0.0, "y_mm": -500.0, "diameter_mm": 50.0, "max_cables": 6, "label": "Основной ввод 2"},
        ],
        "mount_holes": [
            {"x_mm": 0.0, "y_mm": 705.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": 587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": 587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 0.0, "y_mm": -705.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": -587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": -587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": (
            "Питание 12В DC от внешнего БП 12V 10A кабелем ВВГнг(А)-LS 2х1,5 (при длине трассы >10 м — 2х2,5). "
            "Между стойками прохода прокладывается межстоечная шина управления и синхронизации UTP Cat.5e."
        ),
        "tz_mounting_notes": "Не закладывать кабельные линии под местами крепления стоек к полу во избежание их повреждения при монтаже.",
    },
    {
        "code": "OXGARD_T05_900",
        "name": "Скоростной турникет Oxgard Praktika Т-05 (модуль 900, МГН)",
        "brand": "Oxgard",
        "category": "speedgate",
        "topology": "corridor_pedestals",
        "shape": "oval",
        "body_length_mm": 1500.0,
        "body_width_mm": 200.0,
        "passage_width_mm": 900.0,
        "total_width_mm": 1300.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": True,
        "emergency_clear_width_mm": 900.0,
        "power_type": "12v_external",
        "psu_model_name": "Блок питания 12V 10A (Oxgard T-05)",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "UTP Cat.5e",
        "outer_pedestal_name": "Стойка крайняя Oxgard Т-05 (900)",
        "center_pedestal_name": "Стойка центральная Oxgard Т-05 (900)",
        "included_accessories": [],
        "cable_entries": [
            {"id": "in_a", "x_mm": 0.0, "y_mm": 587.0, "diameter_mm": 32.0, "max_cables": 6, "label": "Ввод кабелей 1"},
            {"id": "in_b", "x_mm": 0.0, "y_mm": -587.0, "diameter_mm": 32.0, "max_cables": 6, "label": "Ввод кабелей 2"},
            {"id": "in_c", "x_mm": 0.0, "y_mm": 500.0, "diameter_mm": 50.0, "max_cables": 6, "label": "Основной ввод 1"},
            {"id": "in_d", "x_mm": 0.0, "y_mm": -500.0, "diameter_mm": 50.0, "max_cables": 6, "label": "Основной ввод 2"},
        ],
        "mount_holes": [
            {"x_mm": 0.0, "y_mm": 705.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": 587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": 587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 0.0, "y_mm": -705.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": -587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": -587.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": (
            "Расширенный модуль 900 мм для МГН. Питание 12В DC от внешнего БП 12V 10A кабелем 2х1,5 / 2х2,5; "
            "между стойками прохода прокладывается межстоечная шина UTP Cat.5e."
        ),
        "tz_mounting_notes": "Ширина прохода между створками 900 мм.",
    },
    {
        "code": "OXGARD_QL04_660",
        "name": "Створчатый турникет Oxgard QL-04 (660 мм)",
        "brand": "Oxgard",
        "category": "speedgate",
        "topology": "corridor_pedestals",
        "shape": "oval",
        "body_length_mm": 1330.0,
        "body_width_mm": 208.0,
        "passage_width_mm": 660.0,
        "total_width_mm": 1076.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "12v_external",
        "psu_model_name": "ББП Резерв 10А (12V, 1 БП на каждую створку)",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "UTP Cat.5e",
        "outer_pedestal_name": "Стойка крайняя Oxgard QL-04",
        "center_pedestal_name": "Стойка центральная Oxgard QL-04",
        "included_accessories": [],
        "cable_entries": [
            {"id": "in_a", "x_mm": 0.0, "y_mm": 360.0, "diameter_mm": 40.0, "max_cables": 6, "label": "Ввод кабелей 1"},
            {"id": "in_b", "x_mm": 0.0, "y_mm": -360.0, "diameter_mm": 40.0, "max_cables": 6, "label": "Ввод кабелей 2"},
        ],
        "mount_holes": [
            {"x_mm": -45.0, "y_mm": 480.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": 45.0, "y_mm": 480.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": 260.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": 260.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": -45.0, "y_mm": -480.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": 45.0, "y_mm": -480.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": -260.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": -260.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": (
            "Питание 12В DC, отдельный ББП Резерв 10А на каждую створку — 1 БП на крайнюю тумбу, 2 БП на центральную "
            "(кабель ВВГнг(А)-LS 2х2,5). Между стойками прокладывается перемычка CAN-шины UTP Cat.5e (ПЕР)."
        ),
        "tz_mounting_notes": (
            "Крепление к полу на 8 анкеров Ø11 мм каждой тумбы; кабельные вводы Ø40 мм на отметках ±360 мм "
            "(подготовка стакана/подрозетника Ø68–72 мм)."
        ),
    },
    {
        "code": "OXGARD_QL04_900",
        "name": "Створчатый турникет Oxgard QL-04 (900 мм, МГН)",
        "brand": "Oxgard",
        "category": "speedgate",
        "topology": "corridor_pedestals",
        "shape": "oval",
        "body_length_mm": 1330.0,
        "body_width_mm": 208.0,
        "passage_width_mm": 900.0,
        "total_width_mm": 1316.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": True,
        "emergency_clear_width_mm": 900.0,
        "power_type": "12v_external",
        "psu_model_name": "ББП Резерв 10А (12V, 1 БП на каждую створку)",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "UTP Cat.5e",
        "outer_pedestal_name": "Стойка крайняя Oxgard QL-04 (900)",
        "center_pedestal_name": "Стойка центральная Oxgard QL-04 (900)",
        "included_accessories": [],
        "cable_entries": [
            {"id": "in_a", "x_mm": 0.0, "y_mm": 360.0, "diameter_mm": 40.0, "max_cables": 6, "label": "Ввод кабелей 1"},
            {"id": "in_b", "x_mm": 0.0, "y_mm": -360.0, "diameter_mm": 40.0, "max_cables": 6, "label": "Ввод кабелей 2"},
        ],
        "mount_holes": [
            {"x_mm": -45.0, "y_mm": 480.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": 45.0, "y_mm": 480.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": 260.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": 260.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": -45.0, "y_mm": -480.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": 45.0, "y_mm": -480.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": -65.0, "y_mm": -260.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
            {"x_mm": 65.0, "y_mm": -260.0, "diameter_mm": 11.0, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": (
            "Расширенный проход 900 мм для МГН. Питание 12В DC, отдельный ББП Резерв 10А на каждую створку — "
            "1 БП на крайнюю тумбу, 2 БП на центральную (кабель 2х2,5); перемычка CAN-шины UTP Cat.5e (ПЕР)."
        ),
        "tz_mounting_notes": (
            "Крепление к полу на 8 анкеров Ø11 мм каждой тумбы; кабельные вводы Ø40 мм на отметках ±360 мм "
            "(подготовка стакана/подрозетника Ø68–72 мм)."
        ),
    },
    {
        "code": "ZKTECO_TS1000M",
        "name": "Турникет-трипод ZKTeco TS1000M PRO",
        "brand": "ZKTeco",
        "category": "tripod",
        "topology": "standalone",
        "shape": "rect_chamfer",
        "body_length_mm": 806.0,
        "body_width_mm": 280.0,
        "passage_width_mm": 500.0,
        "total_width_mm": 780.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "230v_internal",
        "psu_model_name": "",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": [],
        "cable_entries": [
            {"id": "in_a", "x_mm": -99.0, "y_mm": 45.0, "diameter_mm": 30.0, "max_cables": 4, "label": "Кабельный ввод 1"},
            {"id": "in_b", "x_mm": -99.0, "y_mm": -45.0, "diameter_mm": 30.0, "max_cables": 4, "label": "Кабельный ввод 2"},
        ],
        "mount_holes": [
            {"x_mm": -67.0, "y_mm": 158.0, "diameter_mm": 22.0, "slot_length_mm": 32.0, "slot_dir": "x"},
            {"x_mm": -67.0, "y_mm": -158.0, "diameter_mm": 22.0, "slot_length_mm": 32.0, "slot_dir": "x"},
            {"x_mm": -113.0, "y_mm": 158.0, "diameter_mm": 22.0, "slot_length_mm": 32.0, "slot_dir": "x"},
            {"x_mm": -113.0, "y_mm": -158.0, "diameter_mm": 22.0, "slot_length_mm": 32.0, "slot_dir": "x"},
        ],
        "tz_power_notes": "Питание 230В кабелем ВВГнг(А)-LS 3х1,5.",
        "tz_mounting_notes": "Компактный трипод ZKTeco TS1000M PRO из библиотеки Турникеты_.dwg.",
    },
    {
        "code": "ZKTECO_TS1000PRO",
        "name": "Тумбовый турникет ZKTeco TS1000 PRO",
        "brand": "ZKTeco",
        "category": "tripod",
        "topology": "standalone",
        "shape": "rect_chamfer",
        "body_length_mm": 780.0,
        "body_width_mm": 310.0,
        "passage_width_mm": 500.0,
        "total_width_mm": 810.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "230v_internal",
        "psu_model_name": "",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": [],
        "cable_entries": [
            {"id": "in_top", "x_mm": -95.0, "y_mm": 30.0, "diameter_mm": 30.0, "max_cables": 4, "label": "Кабельный ввод 1"},
            {"id": "in_bot", "x_mm": -95.0, "y_mm": -30.0, "diameter_mm": 30.0, "max_cables": 4, "label": "Кабельный ввод 2"},
        ],
        "mount_holes": [
            {"x_mm": -123.7, "y_mm": -160.0, "diameter_mm": 25.0, "slot_length_mm": 40.0, "slot_dir": "x"},
            {"x_mm": -123.7, "y_mm": 160.0, "diameter_mm": 25.0, "slot_length_mm": 40.0, "slot_dir": "x"},
            {"x_mm": -66.3, "y_mm": -160.0, "diameter_mm": 25.0, "slot_length_mm": 40.0, "slot_dir": "x"},
            {"x_mm": -66.3, "y_mm": 160.0, "diameter_mm": 25.0, "slot_length_mm": 40.0, "slot_dir": "x"},
        ],
        "tz_power_notes": "Питание 230В кабелем ВВГнг(А)-LS 3х1,5.",
        "tz_mounting_notes": "Тумбовый турникет ZKTeco TS1000 PRO (310×780 мм) из библиотеки Турникеты_.dwg.",
    },
    {
        "code": "ZKTECO_TS1200",
        "name": "Тумбовый турникет ZKTeco 1200",
        "brand": "ZKTeco",
        "category": "tripod",
        "topology": "standalone",
        "shape": "rect_chamfer",
        "body_length_mm": 770.0,
        "body_width_mm": 330.0,
        "passage_width_mm": 520.0,
        "total_width_mm": 1370.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "230v_internal",
        "psu_model_name": "",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": [],
        "cable_entries": [
            {"id": "in_top", "x_mm": 0.0, "y_mm": 30.0, "diameter_mm": 30.0, "max_cables": 4, "label": "Кабельный ввод 1"},
            {"id": "in_bot", "x_mm": 0.0, "y_mm": -30.0, "diameter_mm": 30.0, "max_cables": 4, "label": "Кабельный ввод 2"},
        ],
        "mount_holes": [
            {"x_mm": -75.0, "y_mm": -200.0, "diameter_mm": 16.0, "slot_length_mm": 36.0, "slot_dir": "y"},
            {"x_mm": 75.0, "y_mm": -200.0, "diameter_mm": 16.0, "slot_length_mm": 36.0, "slot_dir": "y"},
            {"x_mm": -75.0, "y_mm": 0.0, "diameter_mm": 16.0, "slot_length_mm": 36.0, "slot_dir": "y"},
            {"x_mm": 75.0, "y_mm": 0.0, "diameter_mm": 16.0, "slot_length_mm": 36.0, "slot_dir": "y"},
            {"x_mm": -75.0, "y_mm": 200.0, "diameter_mm": 16.0, "slot_length_mm": 36.0, "slot_dir": "y"},
            {"x_mm": 75.0, "y_mm": 200.0, "diameter_mm": 16.0, "slot_length_mm": 36.0, "slot_dir": "y"},
        ],
        "tz_power_notes": "Питание 230В кабелем ВВГнг(А)-LS 3х1,5.",
        "tz_mounting_notes": "Двухпроходный тумбовый трипод ZKTeco 1200 из библиотеки Турникеты_.dwg.",
    },
    {
        "code": "OMA_TURNSTILE",
        "name": "Колонный турникет-трипод OMA",
        "brand": "OMA",
        "category": "tripod",
        "topology": "standalone",
        "shape": "rect_chamfer",
        "body_length_mm": 505.0,
        "body_width_mm": 210.0,
        "passage_width_mm": 518.0,
        "total_width_mm": 728.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 60.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "12v_external",
        "psu_model_name": "Блок питания 12V 5A",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": ["Преграждающие планки"],
        "cable_entries": [
            {"id": "in_top", "x_mm": -84.4, "y_mm": 50.0, "diameter_mm": 30.0, "max_cables": 4, "label": "Кабельный ввод 1"},
            {"id": "in_bot", "x_mm": -84.4, "y_mm": -50.0, "diameter_mm": 30.0, "max_cables": 4, "label": "Кабельный ввод 2"},
        ],
        "mount_holes": [
            {"x_mm": -75.4, "y_mm": -177.0, "diameter_mm": 12.0, "slot_length_mm": 0.0},
            {"x_mm": -75.4, "y_mm": 177.0, "diameter_mm": 12.0, "slot_length_mm": 0.0},
            {"x_mm": -78.5, "y_mm": -225.1, "diameter_mm": 12.0, "slot_length_mm": 0.0},
            {"x_mm": -78.5, "y_mm": 225.1, "diameter_mm": 12.0, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": "Питание 12В от внешнего БП 5А кабелем ВВГнг(А)-LS 2х1,5 (более 10 м — 2х2,5).",
        "tz_mounting_notes": "Колонный турникет-трипод OMA (210×505 мм) из библиотеки Турникеты_.dwg.",
    },
    {
        "code": "OXGARD_K14_1000",
        "name": "Моторизованная калитка Oxgard K-14-1000",
        "brand": "Oxgard",
        "category": "swing_gate",
        "topology": "standalone",
        "shape": "round_column",
        "body_length_mm": 264.0,
        "body_width_mm": 264.0,
        "passage_width_mm": 936.0,
        "total_width_mm": 1200.0,
        "opening_radius_mm": 1068.0,
        "min_wall_gap_mm": 50.0,
        "is_emergency_exit": True,
        "emergency_clear_width_mm": 1000.0,
        "power_type": "24v_external",
        "psu_model_name": "Блок питания S-600-24 (24V 25A)",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": ["Щит монтажный (для БП)"],
        "cable_entries": [
            {"id": "in_col", "x_mm": 0.0, "y_mm": 0.0, "diameter_mm": 20.0, "max_cables": 4, "label": "Центр стойки Ø20 мм"},
        ],
        "mount_holes": [
            {"x_mm": 0.0, "y_mm": -110.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 110.0, "y_mm": 0.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": 0.0, "y_mm": 110.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
            {"x_mm": -110.0, "y_mm": 0.0, "diameter_mm": 14.0, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": (
            "Питание от БП S-600-24 (24В 25А), кабель ВВГ 2х1,5 (более 10 м — 2х2,5). "
            "Пульт управления подключается кабелем UTP Cat.5e (не использовать телефонный кабель >10 м). "
            "Запрещается устанавливать БП внутри корпуса калитки."
        ),
        "tz_mounting_notes": (
            "Фланец Ø264 мм, 4 анкера Ø14 мм (разметку выполнять по фактическому фланцу — Ø220 / Ø190 мм в ИМ), "
            "ввод кабеля Ø20 мм и стакан Ø68–72 мм в центре (0, 0), створка 936 мм."
        ),
    },
    {
        "code": "OXGARD_K13_600",
        "name": "Калитка Oxgard К-13 (600)",
        "brand": "Oxgard",
        "category": "swing_gate",
        "topology": "standalone",
        "shape": "round_column",
        "body_length_mm": 145.0,
        "body_width_mm": 145.0,
        "passage_width_mm": 579.0,
        "total_width_mm": 724.0,
        "opening_radius_mm": 651.5,
        "min_wall_gap_mm": 50.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 579.0,
        "power_type": "12v_external",
        "psu_model_name": "ББП Резерв 50-5А (Акб. 12В 7 А/ч)",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": ["Аккумуляторная батарея 12В 7 А"],
        "cable_entries": [
            {"id": "in_col", "x_mm": 0.0, "y_mm": 0.0, "diameter_mm": 15.0, "max_cables": 3, "label": "Центральный ввод в стойку К-13 Ø15 мм (стакан Ø72 мм)"},
        ],
        "mount_holes": [
            {"x_mm": 0.0, "y_mm": -60.5, "diameter_mm": 10.5, "slot_length_mm": 0.0},
            {"x_mm": -52.39, "y_mm": 30.25, "diameter_mm": 10.5, "slot_length_mm": 0.0},
            {"x_mm": 52.39, "y_mm": 30.25, "diameter_mm": 10.5, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": (
            "Соленоидная нормально закрытая калитка 12В DC с резервированием от ББП Резерв 50-5А (АКБ 12В 7 А/ч), "
            "кабель ВВГнг(А)-LS 2х1,5 (при трассе >10 м — 2х2,5). Разблокировка по сигналу АПС — сухой контакт NO."
        ),
        "tz_mounting_notes": "Компактный фланец Ø145 мм, 3 анкера Ø10,5 мм на Ø121 мм (120°), центральный кабельный ввод Ø15 мм / подрозетник Ø72 мм.",
    },
    {
        "code": "OXGARD_K13_800",
        "name": "Калитка Oxgard К-13 (800)",
        "brand": "Oxgard",
        "category": "swing_gate",
        "topology": "standalone",
        "shape": "round_column",
        "body_length_mm": 145.0,
        "body_width_mm": 145.0,
        "passage_width_mm": 779.0,
        "total_width_mm": 924.0,
        "opening_radius_mm": 851.5,
        "min_wall_gap_mm": 50.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 779.0,
        "power_type": "12v_external",
        "psu_model_name": "ББП Резерв 50-5А (Акб. 12В 7 А/ч)",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": ["Аккумуляторная батарея 12В 7 А"],
        "cable_entries": [
            {"id": "in_col", "x_mm": 0.0, "y_mm": 0.0, "diameter_mm": 15.0, "max_cables": 3, "label": "Центральный ввод в стойку К-13 Ø15 мм (стакан Ø72 мм)"},
        ],
        "mount_holes": [
            {"x_mm": 0.0, "y_mm": -60.5, "diameter_mm": 10.5, "slot_length_mm": 0.0},
            {"x_mm": -52.39, "y_mm": 30.25, "diameter_mm": 10.5, "slot_length_mm": 0.0},
            {"x_mm": 52.39, "y_mm": 30.25, "diameter_mm": 10.5, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": (
            "Соленоидная нормально закрытая калитка 12В DC с резервированием от ББП Резерв 50-5А (АКБ 12В 7 А/ч), "
            "кабель ВВГнг(А)-LS 2х1,5 (при трассе >10 м — 2х2,5). Разблокировка по сигналу АПС — сухой контакт NO."
        ),
        "tz_mounting_notes": "Компактный фланец Ø145 мм, 3 анкера Ø10,5 мм на Ø121 мм (120°), центральный кабельный ввод Ø15 мм / подрозетник Ø72 мм.",
    },
    {
        "code": "OXGARD_K13_1000",
        "name": "Калитка Oxgard К-13 (1000)",
        "brand": "Oxgard",
        "category": "swing_gate",
        "topology": "standalone",
        "shape": "round_column",
        "body_length_mm": 145.0,
        "body_width_mm": 145.0,
        "passage_width_mm": 979.0,
        "total_width_mm": 1124.0,
        "opening_radius_mm": 1051.5,
        "min_wall_gap_mm": 50.0,
        "is_emergency_exit": True,
        "emergency_clear_width_mm": 979.0,
        "power_type": "12v_external",
        "psu_model_name": "ББП Резерв 50-5А (Акб. 12В 7 А/ч)",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": ["Аккумуляторная батарея 12В 7 А"],
        "cable_entries": [
            {"id": "in_col", "x_mm": 0.0, "y_mm": 0.0, "diameter_mm": 15.0, "max_cables": 3, "label": "Центральный ввод в стойку К-13 Ø15 мм (стакан Ø72 мм)"},
        ],
        "mount_holes": [
            {"x_mm": 0.0, "y_mm": -60.5, "diameter_mm": 10.5, "slot_length_mm": 0.0},
            {"x_mm": -52.39, "y_mm": 30.25, "diameter_mm": 10.5, "slot_length_mm": 0.0},
            {"x_mm": 52.39, "y_mm": 30.25, "diameter_mm": 10.5, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": (
            "Соленоидная нормально закрытая калитка 12В DC с резервированием от ББП Резерв 50-5А (АКБ 12В 7 А/ч), "
            "кабель ВВГнг(А)-LS 2х1,5 (при трассе >10 м — 2х2,5). Разблокировка по сигналу АПС — сухой контакт NO."
        ),
        "tz_mounting_notes": "Компактный фланец Ø145 мм, 3 анкера Ø10,5 мм на Ø121 мм (120°), центральный кабельный ввод Ø15 мм / подрозетник Ø72 мм.",
    },
    {
        "code": "OXGARD_K13_1200",
        "name": "Калитка Oxgard К-13 (1200)",
        "brand": "Oxgard",
        "category": "swing_gate",
        "topology": "standalone",
        "shape": "round_column",
        "body_length_mm": 145.0,
        "body_width_mm": 145.0,
        "passage_width_mm": 1179.0,
        "total_width_mm": 1324.0,
        "opening_radius_mm": 1251.5,
        "min_wall_gap_mm": 50.0,
        "is_emergency_exit": True,
        "emergency_clear_width_mm": 1179.0,
        "power_type": "12v_external",
        "psu_model_name": "ББП Резерв 50-5А (Акб. 12В 7 А/ч)",
        "fire_alarm_contact": "NO",
        "inter_pedestal_cable": "",
        "included_accessories": ["Аккумуляторная батарея 12В 7 А"],
        "cable_entries": [
            {"id": "in_col", "x_mm": 0.0, "y_mm": 0.0, "diameter_mm": 15.0, "max_cables": 3, "label": "Центральный ввод в стойку К-13 Ø15 мм (стакан Ø72 мм)"},
        ],
        "mount_holes": [
            {"x_mm": 0.0, "y_mm": -60.5, "diameter_mm": 10.5, "slot_length_mm": 0.0},
            {"x_mm": -52.39, "y_mm": 30.25, "diameter_mm": 10.5, "slot_length_mm": 0.0},
            {"x_mm": 52.39, "y_mm": 30.25, "diameter_mm": 10.5, "slot_length_mm": 0.0},
        ],
        "tz_power_notes": (
            "Соленоидная нормально закрытая калитка 12В DC с резервированием от ББП Резерв 50-5А (АКБ 12В 7 А/ч), "
            "кабель ВВГнг(А)-LS 2х1,5 (при трассе >10 м — 2х2,5). Разблокировка по сигналу АПС — сухой контакт NO."
        ),
        "tz_mounting_notes": "Компактный фланец Ø145 мм, 3 анкера Ø10,5 мм на Ø121 мм (120°), центральный кабельный ввод Ø15 мм / подрозетник Ø72 мм.",
    },
    {
        "code": "CARDDEX_XTA04",
        "name": "Секция «Антипаника» Carddex XTA-04",
        "brand": "Carddex",
        "category": "antipanic_barrier",
        "topology": "standalone",
        "shape": "two_post_barrier",
        "body_length_mm": 133.0,
        "body_width_mm": 133.0,
        "passage_width_mm": 1260.0,
        "total_width_mm": 1514.0,
        "opening_radius_mm": 1260.0,
        "min_wall_gap_mm": 50.0,
        "is_emergency_exit": True,
        "emergency_clear_width_mm": 1260.0,
        "power_type": "12v_ups_nc",
        "psu_model_name": "ББП Резерв 50-5А (Акб. 12В 7 А/ч)",
        "fire_alarm_contact": "NC",
        "inter_pedestal_cable": "",
        "included_accessories": ["Аккумуляторная батарея 12В 7 А"],
        "cable_entries": [
            {"id": "in_post", "x_mm": 1381.0, "y_mm": 0.0, "diameter_mm": 45.0, "max_cables": 3, "label": "Вывод кабелей в замковую стойку Ø45 мм (стакан Ø72 мм)"},
        ],
        "mount_holes": [
            {"x_mm": 0.0, "y_mm": 45.1, "diameter_mm": 16.8, "slot_length_mm": 24.4, "slot_dir": "x"},
            {"x_mm": 0.0, "y_mm": -45.1, "diameter_mm": 16.8, "slot_length_mm": 24.4, "slot_dir": "x"},
            {"x_mm": -45.1, "y_mm": 0.0, "diameter_mm": 16.8, "slot_length_mm": 24.4, "slot_dir": "y"},
            {"x_mm": 45.1, "y_mm": 0.0, "diameter_mm": 16.8, "slot_length_mm": 24.4, "slot_dir": "y"},
            {"x_mm": 1381.0, "y_mm": 45.1, "diameter_mm": 16.8, "slot_length_mm": 24.4, "slot_dir": "x"},
            {"x_mm": 1381.0, "y_mm": -45.1, "diameter_mm": 16.8, "slot_length_mm": 24.4, "slot_dir": "x"},
            {"x_mm": 1335.9, "y_mm": 0.0, "diameter_mm": 16.8, "slot_length_mm": 24.4, "slot_dir": "y"},
            {"x_mm": 1426.1, "y_mm": 0.0, "diameter_mm": 16.8, "slot_length_mm": 24.4, "slot_dir": "y"},
        ],
        "tz_power_notes": (
            "Питание электромагнитного замка секции осуществляется от источника постоянного тока 12В "
            "(ББП Резерв 50-5А с АКБ 12В 7 А/ч). Тип контакта АПС: сухой контакт, нормально замкнутый (NC) — "
            "при срабатывании АПС цепь питания замка разрывается и проход 1260 мм освобождается."
        ),
        "tz_mounting_notes": (
            "Оба фланца Ø133 мм крепятся на 4 паза 24,4×16,8 мм каждый (межцентровое расстояние стоек 1381 мм, "
            "чистый проход 1260 мм, габаритная длина 1514 мм). Вывод кабеля питания Ø45 мм (стакан Ø72 мм) "
            "выполняется в основании замковой стойки (+1381,0 мм)."
        ),
    },
    {
        "code": "RAILING_500",
        "name": "Секция ограждения стационарная 500 мм",
        "brand": "UNIVERSE",
        "category": "railing",
        "topology": "standalone",
        "shape": "railing_bar",
        "body_length_mm": 100.0,
        "body_width_mm": 50.0,
        "passage_width_mm": 450.0,
        "total_width_mm": 500.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 30.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "none",
        "psu_model_name": "",
        "fire_alarm_contact": "none",
        "inter_pedestal_cable": "",
        "included_accessories": [],
        "cable_entries": [],
        "mount_holes": [],
        "tz_power_notes": "",
        "tz_mounting_notes": "Стационарная перегородка из нержавеющей трубы для перекрытия остаточного просвета проема.",
    },
    {
        "code": "RAILING_1000",
        "name": "Секция ограждения стационарная 1000 мм",
        "brand": "UNIVERSE",
        "category": "railing",
        "topology": "standalone",
        "shape": "railing_bar",
        "body_length_mm": 100.0,
        "body_width_mm": 50.0,
        "passage_width_mm": 950.0,
        "total_width_mm": 1000.0,
        "opening_radius_mm": 0.0,
        "min_wall_gap_mm": 30.0,
        "is_emergency_exit": False,
        "emergency_clear_width_mm": 0.0,
        "power_type": "none",
        "psu_model_name": "",
        "fire_alarm_contact": "none",
        "inter_pedestal_cable": "",
        "included_accessories": [],
        "cable_entries": [],
        "mount_holes": [],
        "tz_power_notes": "",
        "tz_mounting_notes": "Стационарная перегородка из нержавеющей трубы длиной 1000 мм.",
    },
]

for _eq in SEED_EQUIPMENT:
    _contour = _CONTOURS.get(_eq["code"])
    if _contour is not None:
        _eq["shape"] = "custom_cad"
        _eq["custom_contour"] = _contour


OBSOLETE_EQUIPMENT_CODES: tuple[str, ...] = (
    "OXGARD_K14_600",
    "OXGARD_K14_800",
    "OXGARD_K14_900",
    "OXGARD_K14_1200",
)


SEED_DEVICES: list[dict] = [
    {
        "code": "RA08_TABLET",
        "name": 'Планшет 8" HFSecurity RA-08 (Face ID, RFID, QR, Вены ладони) + стойка',
        "device_type": "face_tablet",
        "mount_target": "turnstile",
        "power_source": "from_turnstile",
        "cables_per_unit": [
            {
                "system": "SCS",
                "cable_type": "UTP Cat.5e",
                "prefix_ru": "СР",
                "prefix_lat": "S",
                "target_node": "Сетевое оборудование (роутер / коммутатор)",
            }
        ],
        "tz_notes": "Питание 12В от БП турникета (отдельная линия питания не требуется). Связь с сервером — UTP Cat.5e.",
    },
    {
        "code": "QR_RFID_EMBED",
        "name": "Терминал доступа QR+RFID (Mifare) / DW200",
        "device_type": "qr_rfid_reader",
        "mount_target": "turnstile",
        "power_source": "from_turnstile",
        "cables_per_unit": [
            {
                "system": "SCS",
                "cable_type": "UTP Cat.5e",
                "prefix_ru": "СР",
                "prefix_lat": "S",
                "target_node": "Сетевое оборудование (роутер / коммутатор)",
            }
        ],
        "tz_notes": "Устанавливается на корпус/кронштейн турникета. Связь с сервером — UTP Cat.5e.",
    },
    {
        "code": "POCKETFACE",
        "name": "Терминал распознавания лиц PocketFace",
        "device_type": "face_tablet",
        "mount_target": "turnstile",
        "power_source": "from_turnstile",
        "cables_per_unit": [
            {
                "system": "SCS",
                "cable_type": "UTP Cat.5e",
                "prefix_ru": "СР",
                "prefix_lat": "S",
                "target_node": "Сетевое оборудование (роутер / коммутатор)",
            }
        ],
        "tz_notes": "Биометрический терминал PocketFace с подключением по Ethernet UTP Cat.5e.",
    },
    {
        "code": "CARD_COLLECTOR",
        "name": "Картоприемник тумбовый для гостевых карт",
        "device_type": "card_collector",
        "mount_target": "turnstile",
        "power_source": "from_turnstile",
        "cables_per_unit": [
            {
                "system": "SCS",
                "cable_type": "UTP Cat.5e",
                "prefix_ru": "СР",
                "prefix_lat": "S",
                "target_node": "Сетевое оборудование (роутер / коммутатор)",
            }
        ],
        "tz_notes": "Картоприемник на выходе из зоны СКУД.",
    },
    {
        "code": "REMOTE_WIRELESS",
        "name": "Беспроводной пульт для турникета",
        "device_type": "wireless_remote",
        "mount_target": "reception",
        "power_source": "none",
        "cables_per_unit": [],
        "tz_notes": "Управление турникетом с беспроводного радиопульта — прокладка кабеля к пульту не требуется.",
    },
    {
        "code": "REMOTE_UPU02",
        "name": "Проводной пульт управления Oxgard УПУ-02",
        "device_type": "wired_remote",
        "mount_target": "reception",
        "power_source": "from_turnstile",
        "cables_per_unit": [
            {
                "system": "CONTROL",
                "cable_type": "UTP Cat.5e",
                "prefix_ru": "ПУ",
                "prefix_lat": "PU",
                "target_node": "Стойка ресепшн (пульт управления)",
            }
        ],
        "tz_notes": "Подключение по UTP Cat.5e (не использовать телефонный кабель длиной более 10 м).",
    },
    {
        "code": "SIGUR_E510",
        "name": "Контроллер СКУД Sigur E510",
        "device_type": "controller",
        "mount_target": "reception",
        "power_source": "external_12v",
        "cables_per_unit": [
            {
                "system": "SCS",
                "cable_type": "UTP Cat.5e",
                "prefix_ru": "СР",
                "prefix_lat": "S",
                "target_node": "Сетевое оборудование (сервер)",
            },
            {
                "system": "CONTROL",
                "cable_type": "КСПВ 8х0,5",
                "prefix_ru": "КОНТ",
                "prefix_lat": "CTRL",
                "target_node": "Исполнительное устройство",
            },
        ],
        "tz_notes": "Шина связи с сервером UTP Cat.5e; управление проходом по КСПВ 8х0,5.",
    },
    {
        "code": "POCKETKEY_PAL200",
        "name": "Контроллер Pocketkey + замок PAL-200-12",
        "device_type": "controller",
        "mount_target": "wall",
        "power_source": "external_12v",
        "cables_per_unit": [
            {
                "system": "CONTROL",
                "cable_type": "КГППнг(A)-HF 4х0,75",
                "prefix_ru": "ПК",
                "prefix_lat": "PK",
                "target_node": "Замок / считыватель",
            }
        ],
        "tz_notes": "Схема подключения замка PAL-200-12 к контроллеру Pocketkey (из библиотеки Турникеты_.dwg).",
    },
]


SEED_COMPANIES: list[dict] = [
    {
        "code": "UNIVERSE_SOFT",
        "brand_title": "UNIVERSE SOFT",
        "legal_name": "Общество с ограниченной ответственностью «ЮНИВЕРС-СОФТ»",
        "inn": "",
        "kpp": "",
        "address": "г. Москва",
        "phone": "+7 (495) 150-21-52",
        "sales_email": "manager@universe-soft.ru",
        "support_email": "tech@universe-soft.ru",
        "website": "https://universe-soft.ru/",
        "logo_svg": "universe_soft.svg",
        "extra_contacts": [
            "бот в Telegram: https://t.me/KerongRussiabot",
            "клиентский портал: https://universe-soft.okdesk.ru/",
        ],
    },
    {
        "code": "UNIVERSE_SYSTEMS",
        "brand_title": "UNIVERSE SYSTEMS",
        "legal_name": "ОБЩЕСТВО С ОГРАНИЧЕННОЙ ОТВЕТСТВЕННОСТЬЮ «ЮНИВЕРС-СИСТЕМЫ»",
        "inn": "2452050755",
        "kpp": "245201001",
        "address": "Красноярский край, г.о. ЗАТО город Железногорск, тер. снт № 23, ул. 3, дом 2",
        "phone": "+7 (967) 603-38-08",
        "sales_email": "universe-systems@mail.ru",
        "support_email": "tech@universe-soft.ru",
        "website": "https://universe-soft.ru/",
        "logo_svg": "universe_systems.svg",
        "extra_contacts": [
            "ЭДО: СБИС, Диадок",
            "клиентский портал: https://universe-soft.okdesk.ru/",
        ],
    },
]


SEED_AUTHORS: list[dict] = [
    {
        "full_name": "Кириллов Ким Романович",
        "phone": "+7 (495) 150-21-52",
        "ext": "144",
        "email": "k.kirillov@universe-soft.ru",
        "position": "Инженер отдела сопровождения СКУД",
    },
    {
        "full_name": "Сырова А. М.",
        "phone": "+7 (967) 603-38-08",
        "ext": "",
        "email": "universe-systems@mail.ru",
        "position": "Менеджер проектов СКУД",
    },
]


def seed_all(db_path: Path | None = None) -> None:
    """Populate initial catalog, company profiles, authors, and sample client."""
    contours = _load_contours()
    for eq in SEED_EQUIPMENT:
        item = dict(eq)
        contour = contours.get(item["code"])
        if contour is not None:
            item["shape"] = "custom_cad"
            item["custom_contour"] = contour
        upsert_equipment(item, db_path)
    for obsolete_code in OBSOLETE_EQUIPMENT_CODES:
        delete_equipment(obsolete_code, db_path)
    if not list_devices(db_path):
        for dev in SEED_DEVICES:
            upsert_device(dev, db_path)
    if not list_companies(db_path):
        for comp in SEED_COMPANIES:
            upsert_company(comp, db_path)
    if not list_authors(db_path):
        for author in SEED_AUTHORS:
            upsert_author(author, db_path)
    if not list_clients(db_path):
        save_client(
            {
                "company_name": 'ООО СК "АЛГА"',
                "inn": "",
                "kpp": "",
                "object_name": "Фитнес-клуб (входная группа)",
                "object_address": "г. Казань",
                "contract_number": "Договор-Счет 408/Т",
                "contract_date": "04.09.2026",
                "contact_person": "",
            },
            db_path,
        )
