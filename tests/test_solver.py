"""Tests for opening layout auto-solver."""

from __future__ import annotations

from app.database import get_equipment_map, init_db
from app.models import SuggestRequest
from app.seed import seed_all
from app.services.solver import suggest_layouts


def _setup_catalog(tmp_path):
    db_path = tmp_path / "test_solver.db"
    init_db(db_path)
    seed_all(db_path)
    return get_equipment_map(db_path)


def test_suggest_3722mm_with_emergency_exit(tmp_path):
    eq_map = _setup_catalog(tmp_path)
    req = SuggestRequest(
        opening_width_mm=3722.0,
        require_emergency_exit=True,
        has_reception=False,
    )
    variants = suggest_layouts(req, eq_map)
    assert len(variants) >= 1
    for v in variants:
        assert v["metrics"]["fits"] is True
        assert v["metrics"]["occupied_width_mm"] <= 3722.0
        assert v["metrics"]["emergency_clear_width_mm"] >= 1000.0


def test_suggest_2400mm_compact_opening(tmp_path):
    eq_map = _setup_catalog(tmp_path)
    req = SuggestRequest(
        opening_width_mm=2400.0,
        require_emergency_exit=True,
        has_reception=False,
    )
    variants = suggest_layouts(req, eq_map)
    assert len(variants) >= 1
    for v in variants:
        assert v["metrics"]["fits"] is True
        assert v["metrics"]["occupied_width_mm"] <= 2400.0
        assert v["metrics"]["total_passages"] <= 3


def test_suggest_with_reception_desk_6140mm(tmp_path):
    eq_map = _setup_catalog(tmp_path)
    req = SuggestRequest(
        opening_width_mm=6140.0,
        require_emergency_exit=False,
        has_reception=True,
        reception_width_mm=2000.0,
        reception_has_niche=True,
        preferred_category="tripod",
    )
    variants = suggest_layouts(req, eq_map)
    assert len(variants) >= 1
    first_items = variants[0]["opening"]["items"]
    kinds = [it["item_kind"] for it in first_items]
    assert "reception" in kinds
    rec_idx = kinds.index("reception")
    assert rec_idx > 0
    assert rec_idx < len(kinds) - 1
