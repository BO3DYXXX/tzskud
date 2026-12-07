"""SQLite database initialization and repository helpers for TZ Studio."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.config import DB_PATH, ensure_directories


@contextmanager
def get_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield an initialized SQLite connection with row_factory."""
    ensure_directories()
    target = db_path or DB_PATH
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    """Create all SQLite tables if they do not exist."""
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS turnstiles_gates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                brand TEXT NOT NULL DEFAULT 'UNIVERSE',
                category TEXT NOT NULL,
                topology TEXT NOT NULL DEFAULT 'standalone',
                shape TEXT NOT NULL DEFAULT 'rect_chamfer',
                body_length_mm REAL NOT NULL,
                body_width_mm REAL NOT NULL,
                passage_width_mm REAL NOT NULL,
                total_width_mm REAL NOT NULL,
                opening_radius_mm REAL NOT NULL DEFAULT 0,
                min_wall_gap_mm REAL NOT NULL DEFAULT 60,
                is_emergency_exit INTEGER NOT NULL DEFAULT 0,
                emergency_clear_width_mm REAL NOT NULL DEFAULT 0,
                power_type TEXT NOT NULL DEFAULT '230v_internal',
                psu_model_name TEXT NOT NULL DEFAULT '',
                fire_alarm_contact TEXT NOT NULL DEFAULT 'NO',
                inter_pedestal_cable TEXT NOT NULL DEFAULT '',
                extra_control_cables_json TEXT NOT NULL DEFAULT '[]',
                outer_pedestal_name TEXT NOT NULL DEFAULT '',
                center_pedestal_name TEXT NOT NULL DEFAULT '',
                included_accessories_json TEXT NOT NULL DEFAULT '[]',
                cable_entries_json TEXT NOT NULL DEFAULT '[]',
                mount_holes_json TEXT NOT NULL DEFAULT '[]',
                custom_contour_json TEXT,
                tz_power_notes TEXT NOT NULL DEFAULT '',
                tz_mounting_notes TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS control_devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                device_type TEXT NOT NULL,
                mount_target TEXT NOT NULL DEFAULT 'turnstile',
                power_source TEXT NOT NULL DEFAULT 'from_turnstile',
                cables_per_unit_json TEXT NOT NULL DEFAULT '[]',
                tz_notes TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS company_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE NOT NULL,
                brand_title TEXT NOT NULL,
                legal_name TEXT NOT NULL,
                inn TEXT NOT NULL DEFAULT '',
                kpp TEXT NOT NULL DEFAULT '',
                address TEXT NOT NULL DEFAULT '',
                phone TEXT NOT NULL DEFAULT '',
                sales_email TEXT NOT NULL DEFAULT '',
                support_email TEXT NOT NULL DEFAULT '',
                website TEXT NOT NULL DEFAULT '',
                logo_svg TEXT NOT NULL DEFAULT 'universe_soft.svg',
                extra_contacts_json TEXT NOT NULL DEFAULT '[]'
            );

            CREATE TABLE IF NOT EXISTS authors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL DEFAULT '',
                ext TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                position TEXT NOT NULL DEFAULT 'Инженер-проектировщик СКУД'
            );

            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT NOT NULL,
                inn TEXT NOT NULL DEFAULT '',
                kpp TEXT NOT NULL DEFAULT '',
                object_name TEXT NOT NULL DEFAULT '',
                object_address TEXT NOT NULL DEFAULT '',
                contract_number TEXT NOT NULL DEFAULT '',
                contract_date TEXT NOT NULL DEFAULT '',
                contact_person TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                company_code TEXT NOT NULL,
                author_id INTEGER,
                payload_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )


def _row_to_equipment(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "code": row["code"],
        "name": row["name"],
        "brand": row["brand"],
        "category": row["category"],
        "topology": row["topology"],
        "shape": row["shape"],
        "body_length_mm": row["body_length_mm"],
        "body_width_mm": row["body_width_mm"],
        "passage_width_mm": row["passage_width_mm"],
        "total_width_mm": row["total_width_mm"],
        "opening_radius_mm": row["opening_radius_mm"],
        "min_wall_gap_mm": row["min_wall_gap_mm"],
        "is_emergency_exit": bool(row["is_emergency_exit"]),
        "emergency_clear_width_mm": row["emergency_clear_width_mm"],
        "power_type": row["power_type"],
        "psu_model_name": row["psu_model_name"],
        "fire_alarm_contact": row["fire_alarm_contact"],
        "inter_pedestal_cable": row["inter_pedestal_cable"],
        "extra_control_cables": json.loads(row["extra_control_cables_json"] or "[]"),
        "outer_pedestal_name": row["outer_pedestal_name"],
        "center_pedestal_name": row["center_pedestal_name"],
        "included_accessories": json.loads(row["included_accessories_json"] or "[]"),
        "cable_entries": json.loads(row["cable_entries_json"] or "[]"),
        "mount_holes": json.loads(row["mount_holes_json"] or "[]"),
        "custom_contour": json.loads(row["custom_contour_json"]) if row["custom_contour_json"] else None,
        "tz_power_notes": row["tz_power_notes"],
        "tz_mounting_notes": row["tz_mounting_notes"],
    }


def list_equipment(db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM turnstiles_gates ORDER BY id").fetchall()
    return [_row_to_equipment(r) for r in rows]


def get_equipment_map(db_path: Path | None = None) -> dict[str, dict[str, Any]]:
    return {item["code"]: item for item in list_equipment(db_path)}


def upsert_equipment(item: dict[str, Any], db_path: Path | None = None) -> dict[str, Any]:
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO turnstiles_gates (
                code, name, brand, category, topology, shape,
                body_length_mm, body_width_mm, passage_width_mm, total_width_mm,
                opening_radius_mm, min_wall_gap_mm, is_emergency_exit, emergency_clear_width_mm,
                power_type, psu_model_name, fire_alarm_contact, inter_pedestal_cable,
                extra_control_cables_json, outer_pedestal_name, center_pedestal_name,
                included_accessories_json, cable_entries_json, mount_holes_json,
                custom_contour_json, tz_power_notes, tz_mounting_notes
            ) VALUES (
                ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?,
                ?, ?, ?,
                ?, ?, ?
            )
            ON CONFLICT(code) DO UPDATE SET
                name=excluded.name,
                brand=excluded.brand,
                category=excluded.category,
                topology=excluded.topology,
                shape=excluded.shape,
                body_length_mm=excluded.body_length_mm,
                body_width_mm=excluded.body_width_mm,
                passage_width_mm=excluded.passage_width_mm,
                total_width_mm=excluded.total_width_mm,
                opening_radius_mm=excluded.opening_radius_mm,
                min_wall_gap_mm=excluded.min_wall_gap_mm,
                is_emergency_exit=excluded.is_emergency_exit,
                emergency_clear_width_mm=excluded.emergency_clear_width_mm,
                power_type=excluded.power_type,
                psu_model_name=excluded.psu_model_name,
                fire_alarm_contact=excluded.fire_alarm_contact,
                inter_pedestal_cable=excluded.inter_pedestal_cable,
                extra_control_cables_json=excluded.extra_control_cables_json,
                outer_pedestal_name=excluded.outer_pedestal_name,
                center_pedestal_name=excluded.center_pedestal_name,
                included_accessories_json=excluded.included_accessories_json,
                cable_entries_json=excluded.cable_entries_json,
                mount_holes_json=excluded.mount_holes_json,
                custom_contour_json=excluded.custom_contour_json,
                tz_power_notes=excluded.tz_power_notes,
                tz_mounting_notes=excluded.tz_mounting_notes
            """,
            (
                item["code"],
                item["name"],
                item.get("brand", "UNIVERSE"),
                item["category"],
                item.get("topology", "standalone"),
                item.get("shape", "rect_chamfer"),
                float(item["body_length_mm"]),
                float(item["body_width_mm"]),
                float(item["passage_width_mm"]),
                float(item["total_width_mm"]),
                float(item.get("opening_radius_mm", 0.0)),
                float(item.get("min_wall_gap_mm", 60.0)),
                1 if item.get("is_emergency_exit") else 0,
                float(item.get("emergency_clear_width_mm", 0.0)),
                item.get("power_type", "230v_internal"),
                item.get("psu_model_name", ""),
                item.get("fire_alarm_contact", "NO"),
                item.get("inter_pedestal_cable", ""),
                json.dumps(item.get("extra_control_cables", []), ensure_ascii=False),
                item.get("outer_pedestal_name", ""),
                item.get("center_pedestal_name", ""),
                json.dumps(item.get("included_accessories", []), ensure_ascii=False),
                json.dumps(item.get("cable_entries", []), ensure_ascii=False),
                json.dumps(item.get("mount_holes", []), ensure_ascii=False),
                json.dumps(item["custom_contour"], ensure_ascii=False) if item.get("custom_contour") else None,
                item.get("tz_power_notes", ""),
                item.get("tz_mounting_notes", ""),
            ),
        )
        row = conn.execute("SELECT * FROM turnstiles_gates WHERE code = ?", (item["code"],)).fetchone()
    return _row_to_equipment(row)


def delete_equipment(code: str, db_path: Path | None = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM turnstiles_gates WHERE code = ?", (code,))
    return cur.rowcount > 0


def _row_to_device(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "code": row["code"],
        "name": row["name"],
        "device_type": row["device_type"],
        "mount_target": row["mount_target"],
        "power_source": row["power_source"],
        "cables_per_unit": json.loads(row["cables_per_unit_json"] or "[]"),
        "tz_notes": row["tz_notes"],
    }


def list_devices(db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM control_devices ORDER BY id").fetchall()
    return [_row_to_device(r) for r in rows]


def get_devices_map(db_path: Path | None = None) -> dict[str, dict[str, Any]]:
    return {item["code"]: item for item in list_devices(db_path)}


def upsert_device(item: dict[str, Any], db_path: Path | None = None) -> dict[str, Any]:
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO control_devices (
                code, name, device_type, mount_target, power_source, cables_per_unit_json, tz_notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(code) DO UPDATE SET
                name=excluded.name,
                device_type=excluded.device_type,
                mount_target=excluded.mount_target,
                power_source=excluded.power_source,
                cables_per_unit_json=excluded.cables_per_unit_json,
                tz_notes=excluded.tz_notes
            """,
            (
                item["code"],
                item["name"],
                item["device_type"],
                item.get("mount_target", "turnstile"),
                item.get("power_source", "from_turnstile"),
                json.dumps(item.get("cables_per_unit", []), ensure_ascii=False),
                item.get("tz_notes", ""),
            ),
        )
        row = conn.execute("SELECT * FROM control_devices WHERE code = ?", (item["code"],)).fetchone()
    return _row_to_device(row)


def delete_device(code: str, db_path: Path | None = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM control_devices WHERE code = ?", (code,))
    return cur.rowcount > 0


def _row_to_company(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "code": row["code"],
        "brand_title": row["brand_title"],
        "legal_name": row["legal_name"],
        "inn": row["inn"],
        "kpp": row["kpp"],
        "address": row["address"],
        "phone": row["phone"],
        "sales_email": row["sales_email"],
        "support_email": row["support_email"],
        "website": row["website"],
        "logo_svg": row["logo_svg"],
        "extra_contacts": json.loads(row["extra_contacts_json"] or "[]"),
    }


def list_companies(db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM company_profiles ORDER BY id").fetchall()
    return [_row_to_company(r) for r in rows]


def upsert_company(item: dict[str, Any], db_path: Path | None = None) -> dict[str, Any]:
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO company_profiles (
                code, brand_title, legal_name, inn, kpp, address, phone,
                sales_email, support_email, website, logo_svg, extra_contacts_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(code) DO UPDATE SET
                brand_title=excluded.brand_title,
                legal_name=excluded.legal_name,
                inn=excluded.inn,
                kpp=excluded.kpp,
                address=excluded.address,
                phone=excluded.phone,
                sales_email=excluded.sales_email,
                support_email=excluded.support_email,
                website=excluded.website,
                logo_svg=excluded.logo_svg,
                extra_contacts_json=excluded.extra_contacts_json
            """,
            (
                item["code"],
                item["brand_title"],
                item["legal_name"],
                item.get("inn", ""),
                item.get("kpp", ""),
                item.get("address", ""),
                item.get("phone", ""),
                item.get("sales_email", ""),
                item.get("support_email", ""),
                item.get("website", ""),
                item.get("logo_svg", "universe_soft.svg"),
                json.dumps(item.get("extra_contacts", []), ensure_ascii=False),
            ),
        )
        row = conn.execute("SELECT * FROM company_profiles WHERE code = ?", (item["code"],)).fetchone()
    return _row_to_company(row)


def list_authors(db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM authors ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def upsert_author(item: dict[str, Any], db_path: Path | None = None) -> dict[str, Any]:
    with get_conn(db_path) as conn:
        if item.get("id"):
            conn.execute(
                """
                UPDATE authors SET full_name=?, phone=?, ext=?, email=?, position=?
                WHERE id=?
                """,
                (
                    item["full_name"],
                    item.get("phone", ""),
                    item.get("ext", ""),
                    item.get("email", ""),
                    item.get("position", "Инженер-проектировщик СКУД"),
                    item["id"],
                ),
            )
            row = conn.execute("SELECT * FROM authors WHERE id=?", (item["id"],)).fetchone()
        else:
            cur = conn.execute(
                """
                INSERT INTO authors (full_name, phone, ext, email, position)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    item["full_name"],
                    item.get("phone", ""),
                    item.get("ext", ""),
                    item.get("email", ""),
                    item.get("position", "Инженер-проектировщик СКУД"),
                ),
            )
            row = conn.execute("SELECT * FROM authors WHERE id=?", (cur.lastrowid,)).fetchone()
    return dict(row)


def list_clients(db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM clients ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def save_client(item: dict[str, Any], db_path: Path | None = None) -> dict[str, Any]:
    with get_conn(db_path) as conn:
        if item.get("id"):
            conn.execute(
                """
                UPDATE clients SET company_name=?, inn=?, kpp=?, object_name=?,
                    object_address=?, contract_number=?, contract_date=?, contact_person=?
                WHERE id=?
                """,
                (
                    item["company_name"],
                    item.get("inn", ""),
                    item.get("kpp", ""),
                    item.get("object_name", ""),
                    item.get("object_address", ""),
                    item.get("contract_number", ""),
                    item.get("contract_date", ""),
                    item.get("contact_person", ""),
                    item["id"],
                ),
            )
            row = conn.execute("SELECT * FROM clients WHERE id=?", (item["id"],)).fetchone()
        else:
            cur = conn.execute(
                """
                INSERT INTO clients (company_name, inn, kpp, object_name, object_address,
                    contract_number, contract_date, contact_person)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["company_name"],
                    item.get("inn", ""),
                    item.get("kpp", ""),
                    item.get("object_name", ""),
                    item.get("object_address", ""),
                    item.get("contract_number", ""),
                    item.get("contract_date", ""),
                    item.get("contact_person", ""),
                ),
            )
            row = conn.execute("SELECT * FROM clients WHERE id=?", (cur.lastrowid,)).fetchone()
    return dict(row)


def list_projects(db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC, id DESC").fetchall()
    result = []
    for r in rows:
        payload = json.loads(r["payload_json"])
        payload["id"] = r["id"]
        result.append({"id": r["id"], "name": r["name"], "updated_at": r["updated_at"], "payload": payload})
    return result


def get_project(project_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if not row:
        return None
    payload = json.loads(row["payload_json"])
    payload["id"] = row["id"]
    return payload


def save_project(payload: dict[str, Any], db_path: Path | None = None) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    pid = payload.get("id")
    raw_json = json.dumps(payload, ensure_ascii=False)
    with get_conn(db_path) as conn:
        if pid:
            conn.execute(
                """
                UPDATE projects SET name=?, company_code=?, author_id=?, payload_json=?, updated_at=?
                WHERE id=?
                """,
                (
                    payload.get("name", "Проект ТЗ"),
                    payload.get("company_code", "UNIVERSE_SOFT"),
                    payload.get("author_id"),
                    raw_json,
                    now,
                    pid,
                ),
            )
        else:
            cur = conn.execute(
                """
                INSERT INTO projects (name, company_code, author_id, payload_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    payload.get("name", "Проект ТЗ"),
                    payload.get("company_code", "UNIVERSE_SOFT"),
                    payload.get("author_id"),
                    raw_json,
                    now,
                ),
            )
            pid = cur.lastrowid
    saved = dict(payload)
    saved["id"] = pid
    return saved


def delete_project(project_id: int, db_path: Path | None = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM projects WHERE id=?", (project_id,))
    return cur.rowcount > 0
