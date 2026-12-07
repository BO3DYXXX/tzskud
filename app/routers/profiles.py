"""Our company profiles, authors, and client requisites endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.database import list_authors, list_clients, list_companies, save_client, upsert_author, upsert_company
from app.models import AuthorProfile, ClientInfo, CompanyProfile

router = APIRouter(prefix="/api/profiles", tags=["profiles"])


@router.get("/companies")
def api_list_companies() -> list[dict[str, Any]]:
    return list_companies()


@router.post("/companies")
def api_upsert_company(item: CompanyProfile) -> dict[str, Any]:
    return upsert_company(item.model_dump())


@router.get("/authors")
def api_list_authors() -> list[dict[str, Any]]:
    return list_authors()


@router.post("/authors")
def api_upsert_author(item: AuthorProfile) -> dict[str, Any]:
    return upsert_author(item.model_dump())


@router.get("/clients")
def api_list_clients() -> list[dict[str, Any]]:
    return list_clients()


@router.post("/clients")
def api_save_client(item: ClientInfo) -> dict[str, Any]:
    return save_client(item.model_dump())
