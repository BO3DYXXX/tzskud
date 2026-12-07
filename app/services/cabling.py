"""Single source of truth for BOM, cable schedule, schematic nodes, and Russian TZ text."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

from app.services.geometry import PlanScene, PlacedUnitGeometry


@dataclass
class CableLine:
    tag: str
    system: str  # POWER_230 | POWER_DC | APS | SCS | CONTROL | INTER
    cable_type: str
    source_node: str
    target_unit: str
    target_pedestal_label: str
    entry_x_mm: float
    entry_y_mm: float
    color: str
    description: str = ""


@dataclass
class CablingPlan:
    equipment_list: list[dict[str, Any]]
    cables: list[CableLine]
    bundle_summaries: list[dict[str, Any]]
    tz_sections: dict[str, Any]
    used_models: list[dict[str, Any]] = field(default_factory=list)


def _add_bom(bom: OrderedDict[str, int], name: str, qty: int) -> None:
    if not name or qty <= 0:
        return
    bom[name] = bom.get(name, 0) + qty


def build_cabling_plan(
    scene: PlanScene,
    devices_map: dict[str, dict[str, Any]],
) -> CablingPlan:
    """Calculate BOM, all cable lines with tags, floor routes, and TZ text blocks."""
    ru = scene.cable_tag_style != "lat"
    p_pref = "П" if ru else "P."
    ap_pref = "АП" if ru else "AP."
    scs_pref = "СР" if ru else "S."
    pu_pref = "ПУ" if ru else "PU."
    per_pref = "ПЕР" if ru else "PER."

    bom: OrderedDict[str, int] = OrderedDict()
    cables: list[CableLine] = []
    used_models_map: OrderedDict[str, dict[str, Any]] = OrderedDict()

    pwr_idx = 0
    aps_idx = 0
    pu_idx = 0
    per_idx = 0
    turnstile_idx = 0
    gate_idx = 0
    has_wireless_remote = False

    # 1. Determine trunk origin (PSU niche or top-right riser)
    if scene.psu_niche_box:
        trunk_origin_x = scene.psu_niche_box["cx"]
        trunk_origin_y = scene.psu_niche_box["cy"]
    else:
        trunk_origin_x = max(scene.opening_width_mm * 0.85, 100.0)
        trunk_origin_y = 650.0

    for unit in scene.units:
        if unit.item.item_kind != "equipment" or not unit.equipment:
            continue
        eq = unit.equipment
        used_models_map[eq["code"]] = eq
        cat = eq["category"]
        if cat == "railing":
            _add_bom(bom, f"{eq['name']} ({unit.width_mm:.0f} мм)", 1)
            continue

        # BOM: equipment pedestals / units
        if eq["topology"] == "corridor_pedestals":
            lanes = max(1, int(unit.item.lanes or 1))
            outer_name = eq.get("outer_pedestal_name") or f"{eq['name']} (крайняя тумба)"
            center_name = eq.get("center_pedestal_name") or f"{eq['name']} (центральная тумба)"
            _add_bom(bom, outer_name, 2)
            if lanes > 1:
                _add_bom(bom, center_name, lanes - 1)
        else:
            _add_bom(bom, eq["name"], 1)

        for acc in eq.get("included_accessories", []):
            _add_bom(bom, acc, 1)

        # PSU BOM
        psu_name = eq.get("psu_model_name", "")
        if psu_name and eq["power_type"] != "230v_internal":
            _add_bom(bom, psu_name, 1)

        # Numbering index for SCS tags
        if cat in ("swing_gate", "antipanic_barrier"):
            gate_idx += 1
            unit_num = gate_idx + turnstile_idx
        else:
            turnstile_idx += 1
            unit_num = gate_idx + turnstile_idx

        # Primary pedestal entry for power & APS
        primary_ped = unit.pedestals[0] if unit.pedestals else None
        p_entry = (
            primary_ped.cable_entries[0]
            if (primary_ped and primary_ped.cable_entries)
            else {"x_mm": unit.x_start_mm + 80.0, "y_mm": unit.cy_mm}
        )

        # Power lines
        if eq["power_type"] == "230v_internal":
            ped_targets = unit.pedestals if eq["topology"] == "corridor_pedestals" else ([primary_ped] if primary_ped else [])
            for ped in ped_targets:
                if not ped:
                    continue
                pwr_idx += 1
                ce = ped.cable_entries[0] if ped.cable_entries else {"x_mm": ped.cx_mm, "y_mm": ped.cy_mm}
                cables.append(
                    CableLine(
                        tag=f"{p_pref}{pwr_idx}",
                        system="POWER_230",
                        cable_type="ВВГнг(А)-LS 3х1,5",
                        source_node="Электрощит 230В",
                        target_unit=unit.unit_tag,
                        target_pedestal_label=ped.label,
                        entry_x_mm=ce["x_mm"],
                        entry_y_mm=ce["y_mm"],
                        color="#16A34A",
                        description=f"Питание 230В к {ped.label}",
                    )
                )
        elif eq["power_type"] in ("12v_external", "24v_external", "12v_ups_nc"):
            pwr_idx += 1
            src_label = f"БП ({psu_name})" if psu_name else "Блок питания"
            cables.append(
                CableLine(
                    tag=f"{p_pref}{pwr_idx}",
                    system="POWER_DC",
                    cable_type="ВВГнг(А)-LS 2х1,5 (при >10м — 2х2,5)",
                    source_node=src_label,
                    target_unit=unit.unit_tag,
                    target_pedestal_label=primary_ped.label if primary_ped else unit.unit_tag,
                    entry_x_mm=p_entry["x_mm"],
                    entry_y_mm=p_entry["y_mm"],
                    color="#DC2626",
                    description=f"Питание DC от БП к {unit.unit_tag}",
                )
            )

        # Fire alarm (АПС)
        if eq["fire_alarm_contact"] in ("NO", "NC"):
            aps_idx += 1
            ce_aps = (
                primary_ped.cable_entries[-1]
                if (primary_ped and primary_ped.cable_entries)
                else p_entry
            )
            cables.append(
                CableLine(
                    tag=f"{ap_pref}{aps_idx}",
                    system="APS",
                    cable_type="КСПВ / КПСнг 2х0,75",
                    source_node="Пульт АПС",
                    target_unit=unit.unit_tag,
                    target_pedestal_label=primary_ped.label if primary_ped else unit.unit_tag,
                    entry_x_mm=ce_aps["x_mm"],
                    entry_y_mm=ce_aps["y_mm"],
                    color="#1E293B",
                    description=f"Сигнал АПС ({eq['fire_alarm_contact']}) к {unit.unit_tag}",
                )
            )

        # Inter-pedestal jumpers (for speedgates)
        if eq["topology"] == "corridor_pedestals" and eq.get("inter_pedestal_cable") and len(unit.pedestals) > 1:
            for j in range(len(unit.pedestals) - 1):
                per_idx += 1
                p_left = unit.pedestals[j]
                p_right = unit.pedestals[j + 1]
                cables.append(
                    CableLine(
                        tag=f"{per_pref}{per_idx}",
                        system="INTER",
                        cable_type=eq["inter_pedestal_cable"],
                        source_node=p_left.label,
                        target_unit=unit.unit_tag,
                        target_pedestal_label=p_right.label,
                        entry_x_mm=p_right.cx_mm,
                        entry_y_mm=p_right.cy_mm,
                        color="#2563EB",
                        description=f"Межтумбовая линия {p_left.label} — {p_right.label}",
                    )
                )

        # Control devices attached on entry / exit / common
        if eq["topology"] == "corridor_pedestals":
            lanes = max(1, int(unit.item.lanes or 1))
            entry_dev_count = lanes
            exit_dev_count = lanes
        else:
            entry_dev_count = 1
            exit_dev_count = 1

        scs_sub = 0
        for dev_code in unit.item.entry_devices:
            dev = devices_map.get(dev_code)
            if not dev:
                continue
            _add_bom(bom, dev["name"], entry_dev_count)
            for l_i in range(entry_dev_count):
                ped = unit.pedestals[min(l_i, len(unit.pedestals) - 1)] if unit.pedestals else None
                ce = ped.cable_entries[0] if (ped and ped.cable_entries) else p_entry
                for cb in dev.get("cables_per_unit", []):
                    scs_sub += 1
                    pref = cb["prefix_ru"] if ru else cb["prefix_lat"]
                    cables.append(
                        CableLine(
                            tag=f"{pref}{unit_num}.{scs_sub}",
                            system=cb["system"],
                            cable_type=cb["cable_type"],
                            source_node=cb["target_node"],
                            target_unit=unit.unit_tag,
                            target_pedestal_label=ped.label if ped else unit.unit_tag,
                            entry_x_mm=ce["x_mm"],
                            entry_y_mm=ce["y_mm"],
                            color="#2563EB" if cb["system"] == "SCS" else "#7C3AED",
                            description=f"{dev['name']} (вход) — {unit.unit_tag}",
                        )
                    )

        for dev_code in unit.item.exit_devices:
            dev = devices_map.get(dev_code)
            if not dev:
                continue
            _add_bom(bom, dev["name"], exit_dev_count)
            for l_i in range(exit_dev_count):
                ped_idx = min(l_i + (1 if eq["topology"] == "corridor_pedestals" else 0), len(unit.pedestals) - 1) if unit.pedestals else 0
                ped = unit.pedestals[ped_idx] if unit.pedestals else None
                ce = (
                    ped.cable_entries[-1]
                    if (ped and ped.cable_entries)
                    else p_entry
                )
                for cb in dev.get("cables_per_unit", []):
                    scs_sub += 1
                    pref = cb["prefix_ru"] if ru else cb["prefix_lat"]
                    cables.append(
                        CableLine(
                            tag=f"{pref}{unit_num}.{scs_sub}",
                            system=cb["system"],
                            cable_type=cb["cable_type"],
                            source_node=cb["target_node"],
                            target_unit=unit.unit_tag,
                            target_pedestal_label=ped.label if ped else unit.unit_tag,
                            entry_x_mm=ce["x_mm"],
                            entry_y_mm=ce["y_mm"],
                            color="#2563EB" if cb["system"] == "SCS" else "#7C3AED",
                            description=f"{dev['name']} (выход) — {unit.unit_tag}",
                        )
                    )

        for dev_code in unit.item.common_devices:
            dev = devices_map.get(dev_code)
            if not dev:
                continue
            qty_common = max(1, int(unit.item.lanes or 1)) if eq["topology"] == "corridor_pedestals" else 1
            _add_bom(bom, dev["name"], qty_common)
            if dev["device_type"] == "wireless_remote":
                has_wireless_remote = True
                continue
            for _ in range(qty_common):
                for cb in dev.get("cables_per_unit", []):
                    if cb["system"] == "CONTROL":
                        pu_idx += 1
                        tag = f"{pu_pref}{pu_idx}"
                        color = "#0284C7"
                    else:
                        scs_sub += 1
                        pref = cb["prefix_ru"] if ru else cb["prefix_lat"]
                        tag = f"{pref}{unit_num}.{scs_sub}"
                        color = "#2563EB"
                    cables.append(
                        CableLine(
                            tag=tag,
                            system=cb["system"],
                            cable_type=cb["cable_type"],
                            source_node=cb["target_node"],
                            target_unit=unit.unit_tag,
                            target_pedestal_label=primary_ped.label if primary_ped else unit.unit_tag,
                            entry_x_mm=p_entry["x_mm"],
                            entry_y_mm=p_entry["y_mm"],
                            color=color,
                            description=f"{dev['name']} — {unit.unit_tag}",
                        )
                    )

    # Populate floor routing on scene when show_cabling is enabled
    scene.cable_routes = []
    if scene.show_cabling and cables:
        trunk_y = 650.0
        for u in scene.units:
            if u.item.item_kind == "equipment" and u.equipment and u.equipment["category"] != "railing":
                trunk_y = max(trunk_y, u.length_mm / 2.0 + 180.0)
        # Route from trunk_origin -> main bus -> drop along centerline around anchor holes into entry point
        for c in cables:
            if c.system == "INTER":
                continue
            pts = [
                [trunk_origin_x, trunk_y],
                [c.entry_x_mm, trunk_y],
                [c.entry_x_mm, c.entry_y_mm],
            ]
            scene.cable_routes.append({
                "tag": c.tag,
                "system": c.system,
                "color": c.color,
                "points": pts,
                "end_x": c.entry_x_mm,
                "end_y": c.entry_y_mm,
            })

    equipment_list = [
        {"index": i + 1, "name": name, "unit": "шт.", "qty": qty}
        for i, (name, qty) in enumerate(bom.items())
    ]

    bundle_summaries = _summarize_bundles(cables)
    tz_sections = _build_tz_prose(
        scene=scene,
        cables=cables,
        used_models=list(used_models_map.values()),
        has_wireless_remote=has_wireless_remote,
    )

    return CablingPlan(
        equipment_list=equipment_list,
        cables=cables,
        bundle_summaries=bundle_summaries,
        tz_sections=tz_sections,
        used_models=list(used_models_map.values()),
    )


def _summarize_bundles(cables: list[CableLine]) -> list[dict[str, Any]]:
    groups: OrderedDict[tuple[str, str], list[str]] = OrderedDict()
    for c in cables:
        if c.system == "INTER":
            continue
        key = (c.source_node, c.cable_type)
        groups.setdefault(key, []).append(c.tag)
    return [
        {
            "source_node": src,
            "cable_type": ctype,
            "count": len(tags),
            "tags": tags,
            "label": f"{len(tags)}x {ctype} ({src})",
        }
        for (src, ctype), tags in groups.items()
    ]


def _build_tz_prose(
    scene: PlanScene,
    cables: list[CableLine],
    used_models: list[dict[str, Any]],
    has_wireless_remote: bool,
) -> dict[str, Any]:
    general_requirements = [
        "Каждую линию питания 230В защитить устройством с защитой от утечки тока (УЗО/диф. автомат).",
        "В точках ввода в стойку турникета или калитки все кабели должны выходить в одной гофрированной трубе диаметром не менее Ø20 мм и не более Ø40 мм.",
        "При прокладке кабелей учесть монтажные отверстия оборудования, ни в коем случае не прокладывать под ними кабель во избежание повреждения кабеля во время монтажа!",
        "Рекомендуется под прокладку кабеля в местах установки турникета и калитки предусмотреть установочные стаканы (подрозетники Ø72 мм).",
        "ЗАПАС КАБЕЛЯ ДОЛЖЕН СОСТАВЛЯТЬ НЕ МЕНЕЕ 3 МЕТРОВ СО СТОРОНЫ КОНЕЧНОГО ОБОРУДОВАНИЯ!",
        "Все кабели должны быть промаркированы согласно схеме до начала монтажа!",
        "Максимальная длина любой кабельной трассы питания 12В не более 20 м (при трассе 24В/12В длиннее 10 м использовать сечение 2х2,5 мм²).",
    ]

    # Configuration summary
    equip_units = [u for u in scene.units if u.item.item_kind == "equipment" and u.equipment and u.equipment["category"] != "railing"]
    parts_desc: list[str] = []
    for u in equip_units:
        eq = u.equipment
        assert eq is not None
        if eq["topology"] == "corridor_pedestals":
            lanes = max(1, int(u.item.lanes or 1))
            parts_desc.append(f"{eq['name']} ({lanes} проход(а))")
        else:
            parts_desc.append(f"{eq['name']} ({u.unit_tag})")

    emerg_w = scene.metrics.get("emergency_clear_width_mm", 0)
    emerg_text = (
        f" Аварийная эвакуация обеспечивается проходом шириной {emerg_w:.0f} мм."
        if emerg_w >= 900
        else ""
    )
    remote_text = (
        " Управление турникетами осуществляется беспроводными пультами дистанционного управления — прокладка кабеля для пульта не требуется."
        if has_wireless_remote
        else ""
    )
    config_text = (
        f"Входная группа размещается в проеме шириной {scene.opening_width_mm:.0f} мм и включает: "
        + (", ".join(parts_desc) if parts_desc else "оборудование не выбрано")
        + "."
        + emerg_text
        + remote_text
    )

    # Per-model subsections
    per_model_sections: list[dict[str, Any]] = []
    for eq in used_models:
        if eq["category"] == "railing":
            continue
        matching_units = [u for u in equip_units if u.equipment and u.equipment["code"] == eq["code"]]
        unit_tags = {u.unit_tag for u in matching_units}

        p_tags = [c.tag for c in cables if c.target_unit in unit_tags and c.system in ("POWER_230", "POWER_DC")]
        ap_tags = [c.tag for c in cables if c.target_unit in unit_tags and c.system == "APS"]
        scs_tags = [c.tag for c in cables if c.target_unit in unit_tags and c.system == "SCS"]
        ctrl_tags = [c.tag for c in cables if c.target_unit in unit_tags and c.system in ("CONTROL", "INTER")]

        power_lines: list[str] = []
        if eq.get("tz_power_notes"):
            power_lines.append(eq["tz_power_notes"])
        if eq["power_type"] in ("12v_external", "24v_external", "12v_ups_nc"):
            power_lines.append(
                f"Место установки БП: {scene.psu_location_note}. От электрощита к месту установки БП подвести кабель ВВГнг(А)-LS 3х1,5."
            )
        if p_tags:
            power_lines.append(f"Маркировка кабелей питания на схеме: {', '.join(p_tags)}.")

        aps_lines: list[str] = []
        if eq["fire_alarm_contact"] == "NO":
            aps_lines.append("Тип контакта: сухой контакт, нормально открытый (NO). Подключение к пульту АПС производится силами Заказчика. Запас кабеля — 3 м.")
        elif eq["fire_alarm_contact"] == "NC":
            aps_lines.append("Тип контакта: сухой контакт, нормально замкнутый (NC). При срабатывании АПС цепь питания разрывается и проход разблокируется.")
        if ap_tags:
            aps_lines.append(f"Протянуть кабель 2х0,75 от пульта АПС к точкам установки оборудования (маркировка {', '.join(ap_tags)}).")

        scs_lines: list[str] = []
        if scs_tags:
            scs_lines.append(
                f"Протянуть кабели UTP Cat.5e от сетевого оборудования (роутера/коммутатора) к местам установки оборудования "
                f"(маркировка {', '.join(scs_tags)})."
            )
        if ctrl_tags:
            scs_lines.append(f"Линии управления и межтумбовые соединения (маркировка {', '.join(ctrl_tags)}).")

        per_model_sections.append({
            "model_name": eq["name"],
            "power": power_lines,
            "aps": aps_lines,
            "scs": scs_lines,
            "mounting": eq.get("tz_mounting_notes", ""),
        })

    mounting_recommendations = [
        "Крепление стоек турникетов и калитки к полу рекомендуется производить на сантехнические шпильки с ввинчиваемым концом ГОСТ 22032-76 длиной не менее 80 мм (рекомендуемая длина 120 мм) с использованием химического анкера.",
        "В основании стоек предусмотрены отдельные отверстия для анкерного крепления и центральное(ые) отверстие(я) для ввода кабеля. Отводы кабельной трассы подводить строго к точкам ввода, не проходя под монтажными отверстиями.",
    ]

    return {
        "general_requirements": general_requirements,
        "configuration": config_text,
        "per_model_sections": per_model_sections,
        "mounting_recommendations": mounting_recommendations,
    }
