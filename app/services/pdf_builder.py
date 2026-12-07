"""Typst multi-page PDF compiler and ZIP package builder for TZ Studio."""

from __future__ import annotations

import json
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import typst

from app.config import ILLUSTRATIONS_DIR, LOGOS_DIR, get_font_dirs
from app.services.cabling import CablingPlan
from app.services.cad_converter import convert_dxf_to_dwg
from app.services.cad_service import export_scene_to_dxf
from app.services.geometry import PlanScene, build_equipment_detail_svg
from app.services.svg_renderer import render_cables_schematic_svg, render_plan_svg

MAIN_TYP_TEMPLATE = r"""#let doc = json("payload.json")

#set page(
  paper: "a4",
  margin: (top: 38mm, bottom: 22mm, left: 18mm, right: 18mm),
  header-ascent: 6mm,
  footer-descent: 6mm,
  header: align(top)[
    #v(8mm)
    #set text(size: 8pt, font: ("Arial", "Liberation Sans", "DejaVu Sans", "Times New Roman"))
    #set par(leading: 0.42em, justify: false)
    #grid(
      columns: (64mm, 1fr),
      gutter: 5mm,
      align(left + top)[#image("logo.svg", width: 62mm)],
      align(left + top)[
        #text(weight: "bold")[#doc.company.legal_name]\
        #if doc.company.phone != "" [Телефон #doc.company.phone\ ]
        #if doc.company.sales_email != "" [Отдел продаж: #underline[#doc.company.sales_email]\ ]
        #if doc.company.support_email != "" [Отдел сопровождения СКУД: #underline[#doc.company.support_email]\ ]
        #if doc.company.website != "" [Сайт: #underline[#doc.company.website]]
      ]
    )
  ],
  footer: [
    #set text(size: 8.5pt, font: ("Arial", "Liberation Sans", "DejaVu Sans", "Times New Roman"))
    #line(length: 100%, stroke: 0.4pt + luma(180))
    #v(1mm)
    #grid(
      columns: (1fr, auto, auto),
      gutter: 4mm,
      align(left)[С содержимым ознакомлен(а): #box(width: 42mm, line(length: 100%, stroke: 0.5pt))],
      align(center)[#doc.contract_footer],
      align(right)[#context counter(page).display("1 из 1", both: true)]
    )
  ]
)

#set text(
  font: ("Times New Roman", "Liberation Serif", "DejaVu Serif", "Arial"),
  size: 11pt,
  lang: "ru",
)
#set par(justify: true, leading: 0.65em)
#show heading.where(level: 1): it => {
  v(2mm)
  align(center)[#text(size: 15pt, weight: "bold", font: ("Arial", "Liberation Sans", "DejaVu Sans"))[#it.body]]
  v(3mm)
}
#show heading.where(level: 2): it => {
  v(2mm)
  align(center)[#text(size: 12.5pt, weight: "bold", style: "italic", font: ("Arial", "Liberation Sans", "DejaVu Sans"))[#it.body]]
  v(1.5mm)
}

// --- PAGE 1: TITLE PAGE ---
#v(24mm)
#align(center)[#image("logo.svg", width: 120mm)]
#v(18mm)
#align(center)[
  #text(size: 20pt, weight: "bold")[
    Техническое задание\
    для подготовки объекта к монтажу СКУД.
  ]
]
#v(18mm)
#text(size: 13pt)[
  *Заказчик:* #doc.client.company_name\
  #if doc.client.inn != "" [*ИНН / КПП:* #doc.client.inn #if doc.client.kpp != "" [ \/ #doc.client.kpp]\ ]
  #if doc.client.object_name != "" [*Объект:* #doc.client.object_name\ ]
  #if doc.client.object_address != "" [*Адрес:* #doc.client.object_address\ ]
  #if doc.client.contract_number != "" [*Основание:* #doc.client.contract_number #if doc.client.contract_date != "" [ от #doc.client.contract_date]\ ]
]
#pagebreak()

// --- PAGE 2: TABLE OF CONTENTS ---
#outline(title: [Оглавление], indent: 1.2em, depth: 2)
#pagebreak()

// --- PAGE 3: EQUIPMENT LIST (BOM) ---
= Перечень оборудования

#if doc.bom.len() > 0 [
  #table(
    columns: (12mm, 1fr, 22mm, 22mm),
    inset: 6pt,
    align: (center, left, center, right),
    stroke: (x, y) => if y == 0 { (bottom: 0.8pt + black) } else { (bottom: 0.3pt + luma(210)) },
    [*№*], [*Наименование*], [*Ед. изм.*], [*Кол-во*],
    ..doc.bom.map(row => (
      [#row.index.],
      [#row.name],
      [#row.unit],
      [#row.qty],
    )).flatten()
  )
] else [
  Оборудование в проекте пока не выбрано.
]

#v(10mm)
#text(weight: "bold")[
  #underline[Перечень оборудования соответствует конечному списку оборудования, необходимому для реализации проекта на объекте и может отличаться от списка, перечисленного в счете.]
]
#pagebreak()

// --- PAGE 4: IT REQUIREMENTS ---
#if doc.include_it_section [
  = Техническое задание для ИТ-специалиста для обеспечения настройки и дальнейшей пуско-наладки

  #set enum(spacing: 0.7em)
  + Необходимо предоставить список (или диапазон) IP адресов и сетевые параметры (маска, шлюз, DNS) для устройств #doc.company.brand_title:
    - терминалы доступа на турникетах и дверях;
    - сервер службы #doc.company.brand_title.
  + Все оборудование использует статические IP адреса. Эту информацию в свободной форме нужно передать на почту #doc.company.support_email.
  + С сервера или компьютера, на котором будет установлена сервисная служба, необходимо открыть порты 443, 80, 7000 и пробросить их до внешнего статического IP организации. #text(fill: rgb("#DC2626"), weight: "bold")[Пуско-наладка объекта начинается только после выполнения этого пункта.]
  + Для осуществления сервисной поддержки сервер должен быть доступен для удаленного подключения 24/7 (AnyDesk, RDP или иной согласованный способ).
  + Все оборудование СКУД и компьютер с сервисом должны быть доступны друг другу в локальной сети и иметь доступ в интернет.
  + На сервере не должен быть ограничен доступ в интернет и должен работать удаленный доступ, а внутри подсети должны быть открыты необходимые порты.
  + Предоставить контакты ИТ-специалиста для решения технических вопросов, а также контакты сотрудника на объекте для проверки работы системы на этапе пуско-наладки.

  #v(6mm)
  #align(center)[
    #text(weight: "bold")[
      Любые вопросы можно задать на #doc.company.support_email или по телефону #doc.company.phone
    ]
  ]
  #pagebreak()
]

// --- CABLING REQUIREMENTS ---
= Техническое задание на прокладку кабелей для СКУД

== Общие требования к прокладке кабелей
#for (idx, req_line) in doc.tz_sections.general_requirements.enumerate() [
  #if idx >= 2 and idx <= 5 [
    #text(fill: rgb("#DC2626"), weight: "bold")[#req_line]\
  ] else [
    #req_line\
  ]
  #v(1.2mm)
]

== Конфигурация
#doc.tz_sections.configuration

#for sec in doc.tz_sections.per_model_sections [
  == #sec.model_name
  #if sec.power.len() > 0 [
    *Питание:*\
    #for line in sec.power [
      #line\
    ]
    #v(1mm)
  ]
  #if sec.aps.len() > 0 [
    *АПС — автоматическая пожарная сигнализация:*\
    #for line in sec.aps [
      #line\
    ]
    #v(1mm)
  ]
  #if sec.scs.len() > 0 [
    *СКС и линии управления:*\
    #for line in sec.scs [
      #line\
    ]
    #v(1mm)
  ]
  #if sec.mounting != "" [
    *Монтажные особенности:* #sec.mounting\
  ]
]

== Общие рекомендации к монтажу оборудования
#for rec in doc.tz_sections.mounting_recommendations [
  #rec\
  #v(1mm)
]

#if doc.cables_table.len() > 0 [
  == Ведомость кабельных линий
  #table(
    columns: (22mm, 1fr, 44mm, 44mm),
    inset: 4.5pt,
    align: (center, left, left, left),
    stroke: 0.4pt + luma(190),
    [*Марка*], [*Тип кабеля*], [*Откуда*], [*Куда*],
    ..doc.cables_table.map(c => (
      [*#c.tag*],
      [#c.cable_type],
      [#c.source_node],
      [#c.target_pedestal_label],
    )).flatten()
  )
]
#pagebreak()

// --- CABLE SCHEMATIC PAGE ---
= Кабельные линии
#align(center)[#image("cables.svg", width: 100%)]
#align(center)[#text(style: "italic", size: 10pt)[Рис. 1 — Схема кабельных линий]]
#pagebreak()

// --- ILLUSTRATIONS ---
= Дополнительные иллюстрации

== Пример крепления на хим. анкер с использованием сантехнической шпильки
#align(center)[#image("chem_anchor.svg", width: 96%)]
#align(center)[#text(style: "italic", size: 9.5pt)[Рис. 2 — Этапы установки химического анкера]]
#v(3mm)
#align(center)[#image("sanitary_stud.svg", width: 88%)]
#align(center)[#text(style: "italic", size: 9.5pt)[Рис. 3 — Сантехническая шпилька ГОСТ 22032-76]]
#v(4mm)
== Пример установочного стакана (подрозетника) для ввода кабелей
#align(center)[#image("podrozetnik_cup.svg", width: 88%)]
#align(center)[#text(style: "italic", size: 9.5pt)[Рис. 4 — Разрез установочного стакана Ø72 мм]]

#if doc.model_details.len() > 0 [
  #pagebreak()
  == Габаритные чертежи и точки ввода кабелей оборудования
  #for md in doc.model_details [
    #block(breakable: false)[
      #text(weight: "bold")[#md.name]\
      #align(center)[#image(md.file, width: 78%)]
      #align(center)[#text(style: "italic", size: 9.5pt)[#md.caption]]
      #v(3mm)
    ]
  ]
]
#pagebreak()

// --- FLOORPLAN LAYOUT PAGE ---
= Входная группа на плане
#align(center)[#image("plan.svg", width: 100%)]
#align(center)[#text(style: "italic", size: 10pt)[План расстановки оборудования (ширина проема #doc.opening_width_label мм)]]
#pagebreak()

// --- ATTACHMENTS & SIGNATURES ---
= Список приложенных файлов и подписи

*Комплект файлов проекта:*
#for fname in doc.attached_files [
  - #fname
]

#v(4mm)
*Получить комплект в случае утери или недоступности можно по запросу:*
#for c in doc.support_channels [
  - #c
]

#v(8mm)
== Подписи ознакомленных лиц
*Составил:* #doc.author.full_name\
#if doc.author.phone != "" [Тел.: #doc.author.phone #if doc.author.ext != "" [доб. #doc.author.ext]] #if doc.author.email != "" [, #doc.author.email]

#v(10mm)
#grid(
  columns: (38mm, 1fr),
  row-gutter: 6mm,
  [Ознакомлен ФИО:], [#line(length: 100%, stroke: 0.6pt)],
  [Подпись:], [#line(length: 100%, stroke: 0.6pt)],
  [Контакты:], [#line(length: 100%, stroke: 0.6pt)],
  [Печать организации:], [],
)
#v(14mm)
#line(length: 100%, stroke: 0.8pt)
#align(right)[#text(size: 9pt, style: "italic")[\*Просьба выслать скан подписанного ТЗ на #doc.company.support_email]]
"""


SINGLE_DRAWING_TYP = r"""#let doc = json("drawing.json")
#set page(paper: "a4", flipped: true, margin: 14mm)
#set text(font: ("Arial", "Liberation Sans", "DejaVu Sans"), size: 10pt)
#grid(
  columns: (48mm, 1fr),
  gutter: 6mm,
  align(left + horizon)[#image("logo.svg", width: 46mm)],
  align(right + horizon)[
    #text(size: 13pt, weight: "bold")[#doc.title]\
    #text(size: 9.5pt)[#doc.subtitle]
  ]
)
#v(4mm)
#align(center)[#image("drawing.svg", width: 100%, height: 155mm, fit: "contain")]
"""


def _resolve_logo_path(logo_filename: str) -> Path:
    cand = LOGOS_DIR / (logo_filename or "universe_soft.svg")
    if cand.exists():
        return cand
    return LOGOS_DIR / "universe_soft.svg"


def compile_tz_pdf(
    company: dict[str, Any],
    author: dict[str, Any],
    client: dict[str, Any],
    scene: PlanScene,
    cabling: CablingPlan,
    out_pdf_path: Path,
    include_it_section: bool = True,
    plan_svg_override: str | None = None,
    attached_files: list[str] | None = None,
) -> Path:
    """Compile the complete multi-page TZ PDF using Typst."""
    out_pdf_path.parent.mkdir(parents=True, exist_ok=True)
    font_dirs = get_font_dirs()

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        shutil.copy2(_resolve_logo_path(company.get("logo_svg", "")), tmp / "logo.svg")
        for ill in ("chem_anchor.svg", "sanitary_stud.svg", "podrozetnik_cup.svg"):
            src_ill = ILLUSTRATIONS_DIR / ill
            if src_ill.exists():
                shutil.copy2(src_ill, tmp / ill)

        plan_svg = plan_svg_override or render_plan_svg(scene, theme="print")
        cables_svg = render_cables_schematic_svg(scene, cabling)
        (tmp / "plan.svg").write_text(plan_svg, encoding="utf-8")
        (tmp / "cables.svg").write_text(cables_svg, encoding="utf-8")

        model_details: list[dict[str, str]] = []
        fig_num = 5
        for idx, eq in enumerate(cabling.used_models):
            if eq.get("category") == "railing":
                continue
            fname = f"model_detail_{idx}.svg"
            (tmp / fname).write_text(build_equipment_detail_svg(eq), encoding="utf-8")
            model_details.append({
                "name": eq["name"],
                "file": fname,
                "caption": f"Рис. {fig_num} — {eq['name']} (габариты и ввод кабелей)",
            })
            fig_num += 1

        contract_footer = client.get("contract_number", "") or ""
        if client.get("contract_date"):
            contract_footer = f"{contract_footer} от {client['contract_date']}".strip()

        support_channels = []
        if company.get("support_email"):
            support_channels.append(company["support_email"])
        support_channels.extend(company.get("extra_contacts", []))

        payload = {
            "company": {
                "brand_title": company.get("brand_title", "UNIVERSE SOFT"),
                "legal_name": company.get("legal_name", ""),
                "phone": company.get("phone", ""),
                "sales_email": company.get("sales_email", ""),
                "support_email": company.get("support_email", ""),
                "website": company.get("website", ""),
            },
            "author": {
                "full_name": author.get("full_name", ""),
                "phone": author.get("phone", ""),
                "ext": author.get("ext", ""),
                "email": author.get("email", ""),
            },
            "client": {
                "company_name": client.get("company_name", ""),
                "inn": client.get("inn", ""),
                "kpp": client.get("kpp", ""),
                "object_name": client.get("object_name", ""),
                "object_address": client.get("object_address", ""),
                "contract_number": client.get("contract_number", ""),
                "contract_date": client.get("contract_date", ""),
            },
            "contract_footer": contract_footer,
            "include_it_section": include_it_section,
            "bom": cabling.equipment_list,
            "tz_sections": cabling.tz_sections,
            "cables_table": [
                {
                    "tag": c.tag,
                    "cable_type": c.cable_type,
                    "source_node": c.source_node,
                    "target_pedestal_label": c.target_pedestal_label,
                }
                for c in cabling.cables
            ],
            "model_details": model_details,
            "opening_width_label": f"{scene.opening_width_mm:.0f}",
            "attached_files": attached_files or [
                "Техническое задание СКУД.pdf",
                "Входная группа - расстановка.pdf",
                "Кабельные линии.pdf",
                "Входная группа - расстановка.dxf",
            ],
            "support_channels": support_channels,
        }

        (tmp / "payload.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        typ_file = tmp / "main.typ"
        typ_file.write_text(MAIN_TYP_TEMPLATE, encoding="utf-8")

        typst.compile(str(typ_file), output=str(out_pdf_path), font_paths=font_dirs)

    return out_pdf_path


def compile_single_drawing_pdf(
    svg_str: str,
    title: str,
    subtitle: str,
    logo_filename: str,
    out_pdf_path: Path,
) -> Path:
    """Compile a standalone landscape vector drawing PDF."""
    out_pdf_path.parent.mkdir(parents=True, exist_ok=True)
    font_dirs = get_font_dirs()
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        shutil.copy2(_resolve_logo_path(logo_filename), tmp / "logo.svg")
        (tmp / "drawing.svg").write_text(svg_str, encoding="utf-8")
        (tmp / "drawing.json").write_text(
            json.dumps({"title": title, "subtitle": subtitle}, ensure_ascii=False),
            encoding="utf-8",
        )
        typ_file = tmp / "single.typ"
        typ_file.write_text(SINGLE_DRAWING_TYP, encoding="utf-8")
        typst.compile(str(typ_file), output=str(out_pdf_path), font_paths=font_dirs)
    return out_pdf_path


def build_project_zip(
    company: dict[str, Any],
    author: dict[str, Any],
    client: dict[str, Any],
    scene: PlanScene,
    cabling: CablingPlan,
    out_zip_path: Path,
    include_it_section: bool = True,
    plan_svg_override: str | None = None,
    overlaid_dxf_path: Path | None = None,
) -> Path:
    """Create a client-ready ZIP archive containing TZ PDF, drawing PDFs, DXF, and optional DWG."""
    out_zip_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        plan_svg = plan_svg_override or render_plan_svg(scene, theme="print")
        cables_svg = render_cables_schematic_svg(scene, cabling)

        dxf_path = tmp / "Входная_группа_расстановка.dxf"
        if overlaid_dxf_path and overlaid_dxf_path.exists():
            shutil.copy2(overlaid_dxf_path, dxf_path)
        else:
            export_scene_to_dxf(scene, cabling, dxf_path)

        dwg_path = convert_dxf_to_dwg(dxf_path, tmp)
        plan_pdf = compile_single_drawing_pdf(
            plan_svg,
            "Входная группа — план расстановки",
            f"{client.get('company_name', '')} {client.get('contract_number', '')}".strip(),
            company.get("logo_svg", ""),
            tmp / "Входная_группа_расстановка.pdf",
        )
        cables_pdf = compile_single_drawing_pdf(
            cables_svg,
            "Кабельные линии (Рис. 1)",
            f"{client.get('company_name', '')} {client.get('contract_number', '')}".strip(),
            company.get("logo_svg", ""),
            tmp / "Кабельные_линии.pdf",
        )

        attached = [
            "Техническое_задание_СКУД.pdf",
            "Чертежи/Входная_группа_расстановка.pdf",
            "Чертежи/Кабельные_линии.pdf",
            "Чертежи/Входная_группа_расстановка.dxf",
        ]
        if dwg_path and dwg_path.exists():
            attached.append("Чертежи/Входная_группа_расстановка.dwg")

        main_pdf = compile_tz_pdf(
            company=company,
            author=author,
            client=client,
            scene=scene,
            cabling=cabling,
            out_pdf_path=tmp / "Техническое_задание_СКУД.pdf",
            include_it_section=include_it_section,
            plan_svg_override=plan_svg,
            attached_files=attached,
        )

        with zipfile.ZipFile(out_zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(main_pdf, "Техническое_задание_СКУД.pdf")
            zf.write(plan_pdf, "Чертежи/Входная_группа_расстановка.pdf")
            zf.write(cables_pdf, "Чертежи/Кабельные_линии.pdf")
            zf.write(dxf_path, "Чертежи/Входная_группа_расстановка.dxf")
            if dwg_path and dwg_path.exists():
                zf.write(dwg_path, "Чертежи/Входная_группа_расстановка.dwg")

    return out_zip_path
