"""Pydantic models for TZ Studio equipment, layouts, CAD overlay, and projects."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class CableEntryPoint(BaseModel):
    id: str
    x_mm: float = 0.0
    y_mm: float = 0.0
    diameter_mm: float = 20.0
    max_cables: int = 4
    label: str = "Ввод кабеля"


class MountHole(BaseModel):
    x_mm: float
    y_mm: float
    diameter_mm: float = 14.0
    slot_length_mm: float = 0.0
    slot_dir: str = ""


class TurnstileGateModel(BaseModel):
    id: Optional[int] = None
    code: str
    name: str
    brand: str = "UNIVERSE"
    category: Literal["tripod", "speedgate", "swing_gate", "antipanic_barrier", "railing"]
    topology: Literal["standalone", "corridor_pedestals"] = "standalone"
    shape: Literal[
        "rect_chamfer",
        "oval",
        "round_column",
        "compact_post",
        "two_post_barrier",
        "railing_bar",
        "custom_cad",
    ] = "rect_chamfer"
    body_length_mm: float = 1200.0
    body_width_mm: float = 280.0
    passage_width_mm: float = 510.0
    total_width_mm: float = 790.0
    opening_radius_mm: float = 0.0
    min_wall_gap_mm: float = 60.0
    is_emergency_exit: bool = False
    emergency_clear_width_mm: float = 0.0
    power_type: Literal[
        "230v_internal",
        "12v_external",
        "24v_external",
        "12v_ups_nc",
        "none",
    ] = "230v_internal"
    psu_model_name: str = ""
    fire_alarm_contact: Literal["NO", "NC", "none"] = "NO"
    inter_pedestal_cable: str = ""
    extra_control_cables: list[dict[str, Any]] = Field(default_factory=list)
    outer_pedestal_name: str = ""
    center_pedestal_name: str = ""
    included_accessories: list[str] = Field(default_factory=list)
    cable_entries: list[CableEntryPoint] = Field(default_factory=list)
    mount_holes: list[MountHole] = Field(default_factory=list)
    custom_contour: Optional[dict[str, Any]] = None
    tz_power_notes: str = ""
    tz_mounting_notes: str = ""


class ControlDeviceModel(BaseModel):
    id: Optional[int] = None
    code: str
    name: str
    device_type: Literal[
        "face_tablet",
        "qr_rfid_reader",
        "wireless_remote",
        "wired_remote",
        "card_collector",
        "controller",
    ]
    mount_target: Literal["turnstile", "wall", "reception", "standalone_post"] = "turnstile"
    power_source: Literal["from_turnstile", "external_12v", "none"] = "from_turnstile"
    cables_per_unit: list[dict[str, Any]] = Field(default_factory=list)
    tz_notes: str = ""


class CompanyProfile(BaseModel):
    id: Optional[int] = None
    code: str
    brand_title: str
    legal_name: str
    inn: str = ""
    kpp: str = ""
    address: str = ""
    phone: str = ""
    sales_email: str = ""
    support_email: str = ""
    website: str = ""
    logo_svg: str = "universe_soft.svg"
    extra_contacts: list[str] = Field(default_factory=list)


class AuthorProfile(BaseModel):
    id: Optional[int] = None
    full_name: str
    phone: str = "+7 (495) 150-21-52"
    ext: str = ""
    email: str = ""
    position: str = "Инженер-проектировщик СКУД"


class ClientInfo(BaseModel):
    id: Optional[int] = None
    company_name: str = 'ООО "Заказчик"'
    inn: str = ""
    kpp: str = ""
    object_name: str = "Входная группа"
    object_address: str = ""
    contract_number: str = "Договор-Счет № б/н"
    contract_date: str = ""
    contact_person: str = ""


class PlacedItem(BaseModel):
    instance_id: str
    item_kind: Literal["equipment", "reception", "wall_step"] = "equipment"
    catalog_code: str = ""
    lanes: int = 1
    width_override_mm: Optional[float] = None
    depth_override_mm: Optional[float] = None
    has_psu_niche: bool = False
    gap_before_mm: float = 60.0
    swing_hinge: Literal["left", "right"] = "left"
    swing_dir: Literal["in", "out", "both"] = "out"
    entry_devices: list[str] = Field(default_factory=list)
    exit_devices: list[str] = Field(default_factory=list)
    common_devices: list[str] = Field(default_factory=list)
    offset_y_mm: float = 0.0


class CadOverlayConfig(BaseModel):
    session_id: str
    point_a: tuple[float, float]
    point_b: tuple[float, float]
    unit_scale_to_mm: float = 1.0
    flip_side: bool = False
    visible_layers: list[str] = Field(default_factory=list)
    crop_box: Optional[tuple[float, float, float, float]] = None


class OpeningConfig(BaseModel):
    opening_width_mm: float = 3722.0
    wall_depth_mm: float = 1800.0
    show_cabling: bool = True
    cable_tag_style: Literal["ru", "lat"] = "ru"
    psu_location_note: str = "в нише под стойкой ресепшн (или месте, согласованном с Заказчиком)"
    items: list[PlacedItem] = Field(default_factory=list)
    cad_overlay: Optional[CadOverlayConfig] = None


class SuggestRequest(BaseModel):
    opening_width_mm: float = Field(gt=300, le=30000)
    desired_passages: Optional[int] = None
    require_emergency_exit: bool = True
    has_reception: bool = False
    reception_width_mm: float = 1600.0
    reception_has_niche: bool = True
    preferred_category: Literal["any", "tripod", "speedgate"] = "any"
    preferred_brand: Optional[str] = None
    default_entry_device: str = "RA08_TABLET"
    default_exit_device: str = "QR_RFID_EMBED"
    default_remote_device: str = "REMOTE_WIRELESS"


class ProjectPayload(BaseModel):
    id: Optional[int] = None
    name: str = "Новый проект ТЗ СКУД"
    company_code: str = "UNIVERSE_SOFT"
    author_id: Optional[int] = None
    client: ClientInfo = Field(default_factory=ClientInfo)
    opening: OpeningConfig = Field(default_factory=OpeningConfig)
    include_it_section: bool = True
    use_cad_overlay_in_pdf: bool = False


class CadOverlayRequest(BaseModel):
    session_id: str
    point_a: tuple[float, float]
    point_b: tuple[float, float]
    unit_scale_to_mm: float = 1.0
    flip_side: bool = False
    visible_layers: list[str] = Field(default_factory=list)
    crop_box: Optional[tuple[float, float, float, float]] = None
    opening: OpeningConfig
