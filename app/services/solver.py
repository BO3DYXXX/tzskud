"""Auto-layout solver for fitting turnstiles, gates, and reception desks into an opening width W."""

from __future__ import annotations

from typing import Any

from app.models import OpeningConfig, PlacedItem, SuggestRequest
from app.services.geometry import build_plan_scene, compute_item_width_mm


def _make_equipment_item(
    idx: int,
    eq: dict[str, Any],
    req: SuggestRequest,
    gap_before_mm: float,
    lanes: int = 1,
    width_override: float | None = None,
) -> PlacedItem:
    is_passive = eq["category"] == "railing"
    is_gate = eq["category"] in ("swing_gate", "antipanic_barrier")
    entry_devs = [req.default_entry_device] if (not is_passive and not is_gate and req.default_entry_device) else []
    exit_devs = [req.default_exit_device] if (not is_passive and not is_gate and req.default_exit_device) else []
    common_devs: list[str] = []
    if not is_passive:
        if eq["brand"] == "Oxgard" and eq["category"] == "swing_gate":
            common_devs = ["REMOTE_UPU02"]
        elif eq["category"] in ("tripod", "speedgate") and req.default_remote_device:
            common_devs = [req.default_remote_device]

    return PlacedItem(
        instance_id=f"auto_{idx}_{eq['code']}",
        item_kind="equipment",
        catalog_code=eq["code"],
        lanes=lanes,
        width_override_mm=width_override,
        gap_before_mm=gap_before_mm,
        swing_hinge="left",
        swing_dir="out",
        entry_devices=entry_devs,
        exit_devices=exit_devs,
        common_devices=common_devs,
    )


def _fill_zone(
    zone_width_mm: float,
    models_turnstiles: list[dict[str, Any]],
    models_emergency: list[dict[str, Any]],
    req: SuggestRequest,
    require_emergency: bool,
    desired_passages: int | None,
) -> list[tuple[float, str, list[PlacedItem]]]:
    """Generate candidate equipment lineups fitting inside zone_width_mm."""
    candidates: list[tuple[float, str, list[PlacedItem]]] = []

    emerg_options: list[dict[str, Any] | None] = (
        models_emergency if require_emergency else [None] + models_emergency[:2]
    )

    # 1. Standalone tripods (+ optional emergency gate/antipanic)
    tripods = [m for m in models_turnstiles if m["topology"] == "standalone"]
    for tr in tripods:
        passages_per_unit = 2 if (tr.get("custom_contour") or {}).get("pedestal_centered") else 1
        for em in emerg_options:
            for count in range(1, 5):
                if desired_passages is not None:
                    total_p = count * passages_per_unit + (1 if em else 0)
                    if total_p != desired_passages and not (em is None and count * passages_per_unit == desired_passages):
                        continue

                items: list[PlacedItem] = []
                used = 0.0
                for c_i in range(count):
                    gap = float(tr["min_wall_gap_mm"]) if c_i == 0 else 40.0
                    it = _make_equipment_item(len(items) + 1, tr, req, gap_before_mm=gap)
                    items.append(it)
                    used += gap + compute_item_width_mm(it, tr)

                if em:
                    gap_em = 40.0
                    it_em = _make_equipment_item(len(items) + 1, em, req, gap_before_mm=gap_em)
                    items.append(it_em)
                    used += gap_em + compute_item_width_mm(it_em, em)

                right_margin = float(em["min_wall_gap_mm"] if em else tr["min_wall_gap_mm"])
                leftover = zone_width_mm - used
                if leftover < right_margin - 5.0:
                    continue

                note_filler = ""
                # If leftover gap > 140 mm, add stationary railing filler
                if leftover > 140.0 and leftover - 60.0 >= 250.0:
                    filler_w = round(leftover - 60.0, 0)
                    railing_eq = {
                        "code": "RAILING_500",
                        "category": "railing",
                        "topology": "standalone",
                        "brand": "UNIVERSE",
                        "total_width_mm": filler_w,
                    }
                    it_rail = _make_equipment_item(len(items) + 1, railing_eq, req, gap_before_mm=30.0, width_override=filler_w)
                    items.append(it_rail)
                    used += 30.0 + filler_w
                    leftover = zone_width_mm - used
                    note_filler = f" + ограждение {filler_w:.0f} мм"

                # Score: prefer tight fit, desired brand, emergency exit when requested
                score = abs(leftover - 60.0)
                if em and em.get("emergency_clear_width_mm", 0) >= 1200:
                    score -= 45.0
                if req.preferred_brand and tr["brand"].lower() == req.preferred_brand.lower():
                    score -= 30.0
                desc = f"{count} × {tr['name']}" + (f" + {em['name']}" if em else "") + note_filler
                candidates.append((score, desc, items))

    # 2. Speed-gate corridors (+ optional emergency gate)
    speedgates = [m for m in models_turnstiles if m["topology"] == "corridor_pedestals"]
    for sg in speedgates:
        for lanes in range(1, 5):
            if desired_passages is not None and lanes > desired_passages:
                continue
            for em in emerg_options:
                if em is None and require_emergency and not sg.get("is_emergency_exit"):
                    continue
                if desired_passages is not None:
                    total_p = lanes + (1 if em else 0)
                    if total_p != desired_passages:
                        continue

                gap0 = float(sg["min_wall_gap_mm"])
                it_sg = _make_equipment_item(1, sg, req, gap_before_mm=gap0, lanes=lanes)
                items = [it_sg]
                used = gap0 + compute_item_width_mm(it_sg, sg)

                if em:
                    it_em = _make_equipment_item(2, em, req, gap_before_mm=40.0)
                    items.append(it_em)
                    used += 40.0 + compute_item_width_mm(it_em, em)

                right_margin = float(em["min_wall_gap_mm"] if em else sg["min_wall_gap_mm"])
                leftover = zone_width_mm - used
                if leftover < right_margin - 5.0:
                    continue

                note_filler = ""
                if leftover > 140.0 and leftover - 60.0 >= 250.0:
                    filler_w = round(leftover - 60.0, 0)
                    railing_eq = {
                        "code": "RAILING_500",
                        "category": "railing",
                        "topology": "standalone",
                        "brand": "UNIVERSE",
                        "total_width_mm": filler_w,
                    }
                    it_rail = _make_equipment_item(len(items) + 1, railing_eq, req, gap_before_mm=30.0, width_override=filler_w)
                    items.append(it_rail)
                    used += 30.0 + filler_w
                    leftover = zone_width_mm - used
                    note_filler = f" + ограждение {filler_w:.0f} мм"

                score = abs(leftover - 60.0) - 10.0
                if req.preferred_brand and sg["brand"].lower() == req.preferred_brand.lower():
                    score -= 30.0
                desc = f"{sg['name']} ({lanes} проход(а))" + (f" + {em['name']}" if em else "") + note_filler
                candidates.append((score, desc, items))

    candidates.sort(key=lambda c: c[0])
    return candidates


def suggest_layouts(
    req: SuggestRequest,
    equipment_map: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return top ranked OpeningConfig layout suggestions fitting the given opening width."""
    all_eq = list(equipment_map.values())
    models_turnstiles = [
        m for m in all_eq
        if m["category"] in ("tripod", "speedgate")
        and (req.preferred_category == "any" or m["category"] == req.preferred_category)
    ]
    models_emergency = [
        m for m in all_eq
        if m["category"] in ("swing_gate", "antipanic_barrier")
        and (not req.require_emergency_exit or m.get("emergency_clear_width_mm", 0) >= 1000.0)
    ]

    variants: list[dict[str, Any]] = []
    seen_sigs: set[str] = set()

    if req.has_reception:
        rec_w = float(req.reception_width_mm or 1600.0)
        rem_total = req.opening_width_mm - rec_w
        if rem_total < 900.0:
            return []
        left_w = rem_total / 2.0
        right_w = rem_total / 2.0
        left_cands = _fill_zone(
            left_w, models_turnstiles, models_emergency, req,
            require_emergency=False, desired_passages=None,
        )
        right_cands = _fill_zone(
            right_w, models_turnstiles, models_emergency, req,
            require_emergency=req.require_emergency_exit, desired_passages=None,
        )
        for l_score, l_desc, l_items in left_cands[:4]:
            for r_score, r_desc, r_items in right_cands[:3]:
                rec_item = PlacedItem(
                    instance_id="auto_reception",
                    item_kind="reception",
                    width_override_mm=rec_w,
                    depth_override_mm=2200.0,
                    has_psu_niche=req.reception_has_niche,
                    gap_before_mm=max(30.0, left_w - sum(it.gap_before_mm + compute_item_width_mm(it, equipment_map.get(it.catalog_code)) for it in l_items)),
                )
                # Ensure right_items first gap starts right after reception
                r_items_shifted = [it.model_copy(deep=True) for it in r_items]
                for idx_r, it_r in enumerate(r_items_shifted):
                    it_r.instance_id = f"auto_r_{idx_r}_{it_r.catalog_code}"

                combined = [it.model_copy(deep=True) for it in l_items] + [rec_item] + r_items_shifted
                sig = "|".join(f"{x.item_kind}:{x.catalog_code}:{x.lanes}" for x in combined)
                if sig in seen_sigs:
                    continue
                seen_sigs.add(sig)

                cfg = OpeningConfig(
                    opening_width_mm=req.opening_width_mm,
                    show_cabling=True,
                    items=combined,
                )
                scene = build_plan_scene(cfg, equipment_map)
                if not scene.metrics["fits"]:
                    continue
                variants.append({
                    "title": f"Слева: {l_desc} | Ресепшн {rec_w:.0f} мм | Справа: {r_desc}",
                    "score": round(l_score + r_score, 1),
                    "metrics": scene.metrics,
                    "warnings": scene.warnings,
                    "opening": cfg.model_dump(),
                })
                if len(variants) >= 6:
                    break
            if len(variants) >= 6:
                break
    else:
        cands = _fill_zone(
            req.opening_width_mm,
            models_turnstiles,
            models_emergency,
            req,
            require_emergency=req.require_emergency_exit,
            desired_passages=req.desired_passages,
        )
        for score, desc, items in cands:
            sig = "|".join(f"{x.item_kind}:{x.catalog_code}:{x.lanes}:{round(x.width_override_mm or 0)}" for x in items)
            if sig in seen_sigs:
                continue
            seen_sigs.add(sig)

            cfg = OpeningConfig(
                opening_width_mm=req.opening_width_mm,
                show_cabling=True,
                items=items,
            )
            scene = build_plan_scene(cfg, equipment_map)
            if not scene.metrics["fits"]:
                continue
            variants.append({
                "title": desc,
                "score": round(score, 1),
                "metrics": scene.metrics,
                "warnings": scene.warnings,
                "opening": cfg.model_dump(),
            })
            if len(variants) >= 8:
                break

    return variants
