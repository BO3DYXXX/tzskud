// Equipment, control devices, companies, authors CRUD & CAD block importer UI
import { api } from "./api.js";

export function initCatalogUi(state, notify, onCatalogChanged) {
  const eqWrap = document.getElementById("equipmentTableWrap");
  const devWrap = document.getElementById("devicesTableWrap");
  const compWrap = document.getElementById("companiesListWrap");
  const authWrap = document.getElementById("authorsListWrap");
  const detailSvgBox = document.getElementById("eqDetailSvgPreview");

  const eqForm = document.getElementById("eqForm");
  const devForm = document.getElementById("devForm");
  const compForm = document.getElementById("compForm");
  const authorForm = document.getElementById("authorForm");

  const importModal = document.getElementById("importCadModal");
  const btnOpenImport = document.getElementById("btnOpenImportCadModal");
  const btnCloseImport = document.getElementById("btnCloseImportModal");
  const btnImportInputLib = document.getElementById("btnImportInputLib");
  const importFile = document.getElementById("importLibFileInput");
  const importResults = document.getElementById("importLibResults");
  let editingEq = null;

  function renderEquipmentTable() {
    const rows = state.equipment
      .map(
        (eq) => `
      <tr>
        <td><b>${eq.name}</b><br/><small style="color:#64748b">${eq.code} · ${eq.brand}</small></td>
        <td>${eq.body_length_mm}×${eq.body_width_mm} / ${eq.total_width_mm} мм</td>
        <td>${eq.power_type}</td>
        <td>
          <button class="btn btn-sm btn-secondary" data-edit="${eq.code}">Ред.</button>
          <button class="btn btn-sm btn-danger" data-del="${eq.code}">✕</button>
        </td>
      </tr>`
      )
      .join("");
    eqWrap.innerHTML = `<table class="data-table"><thead><tr><th>Модель</th><th>Габариты</th><th>Питание</th><th></th></tr></thead><tbody>${rows}</tbody></table>`;

    eqWrap.querySelectorAll("[data-edit]").forEach((btn) => {
      btn.onclick = async () => {
        const eq = state.equipment.find((e) => e.code === btn.dataset.edit);
        if (!eq) return;
        editingEq = eq;
        document.getElementById("eqCode").value = eq.code;
        document.getElementById("eqBrand").value = eq.brand;
        document.getElementById("eqName").value = eq.name;
        document.getElementById("eqCategory").value = eq.category;
        document.getElementById("eqTopology").value = eq.topology;
        document.getElementById("eqBodyLen").value = eq.body_length_mm;
        document.getElementById("eqBodyWid").value = eq.body_width_mm;
        document.getElementById("eqPassWid").value = eq.passage_width_mm;
        document.getElementById("eqTotWid").value = eq.total_width_mm;
        document.getElementById("eqPowerType").value = eq.power_type;
        document.getElementById("eqPsuName").value = eq.psu_model_name || "";
        document.getElementById("eqEntriesJson").value = JSON.stringify(eq.cable_entries || []);
        document.getElementById("eqTzNotes").value = eq.tz_power_notes || "";
        detailSvgBox.innerHTML = await api.getEquipmentSvg(eq.code);
      };
    });

    eqWrap.querySelectorAll("[data-del]").forEach((btn) => {
      btn.onclick = async () => {
        await api.deleteEquipment(btn.dataset.del);
        await onCatalogChanged();
        notify("Модель удалена");
      };
    });
  }

  function renderDevicesTable() {
    const rows = state.devices
      .map(
        (d) => `
      <tr>
        <td><b>${d.name}</b><br/><small style="color:#64748b">${d.code}</small></td>
        <td>${d.device_type}</td>
        <td>${(d.cables_per_unit || []).map((c) => c.cable_type).join(", ") || "Без кабеля"}</td>
        <td><button class="btn btn-sm btn-danger" data-deldev="${d.code}">✕</button></td>
      </tr>`
      )
      .join("");
    devWrap.innerHTML = `<table class="data-table"><thead><tr><th>Устройство</th><th>Тип</th><th>Линии</th><th></th></tr></thead><tbody>${rows}</tbody></table>`;

    devWrap.querySelectorAll("[data-deldev]").forEach((btn) => {
      btn.onclick = async () => {
        await api.deleteDevice(btn.dataset.deldev);
        await onCatalogChanged();
        notify("Устройство удалено");
      };
    });
  }

  function renderCompaniesAndAuthors() {
    compWrap.innerHTML = state.companies
      .map((c) => `<div class="info-box"><b>${c.brand_title}</b> — ${c.legal_name}<br/>Тел: ${c.phone} | ${c.support_email}</div>`)
      .join("");
    authWrap.innerHTML = state.authors
      .map((a) => `<div class="info-box"><b>${a.full_name}</b><br/>Тел: ${a.phone} доб. ${a.ext} | ${a.email}</div>`)
      .join("");
  }

  eqForm.onsubmit = async (e) => {
    e.preventDefault();
    try {
      const entries = JSON.parse(document.getElementById("eqEntriesJson").value || "[]");
      const code = document.getElementById("eqCode").value.trim().toUpperCase();
      const base = editingEq && editingEq.code === code ? editingEq : {};
      await api.saveEquipment({
        ...base,
        code,
        brand: document.getElementById("eqBrand").value.trim(),
        name: document.getElementById("eqName").value.trim(),
        category: document.getElementById("eqCategory").value,
        topology: document.getElementById("eqTopology").value,
        shape: base.shape || "rect_chamfer",
        body_length_mm: Number(document.getElementById("eqBodyLen").value),
        body_width_mm: Number(document.getElementById("eqBodyWid").value),
        passage_width_mm: Number(document.getElementById("eqPassWid").value),
        total_width_mm: Number(document.getElementById("eqTotWid").value),
        power_type: document.getElementById("eqPowerType").value,
        psu_model_name: document.getElementById("eqPsuName").value.trim(),
        cable_entries: entries,
        tz_power_notes: document.getElementById("eqTzNotes").value.trim(),
      });
      editingEq = null;
      await onCatalogChanged();
      notify("Оборудование сохранено в БД");
    } catch (err) {
      notify(err.message, true);
    }
  };

  devForm.onsubmit = async (e) => {
    e.preventDefault();
    try {
      const cableType = document.getElementById("devCableType").value.trim();
      await api.saveDevice({
        code: document.getElementById("devCode").value.trim().toUpperCase(),
        name: document.getElementById("devName").value.trim(),
        device_type: document.getElementById("devType").value,
        cables_per_unit: cableType
          ? [{ system: "SCS", cable_type: cableType, prefix_ru: "СР", prefix_lat: "S", target_node: "Сетевое оборудование" }]
          : [],
        tz_notes: document.getElementById("devNotes").value.trim(),
      });
      await onCatalogChanged();
      notify("Устройство сохранено");
    } catch (err) {
      notify(err.message, true);
    }
  };

  compForm.onsubmit = async (e) => {
    e.preventDefault();
    await api.saveCompany({
      code: document.getElementById("compCode").value.trim().toUpperCase(),
      brand_title: document.getElementById("compBrand").value.trim(),
      legal_name: document.getElementById("compLegal").value.trim(),
      phone: document.getElementById("compPhone").value.trim(),
      support_email: document.getElementById("compEmail").value.trim(),
    });
    await onCatalogChanged();
    notify("Юридическое лицо сохранено");
  };

  authorForm.onsubmit = async (e) => {
    e.preventDefault();
    await api.saveAuthor({
      full_name: document.getElementById("authName").value.trim(),
      phone: document.getElementById("authPhone").value.trim(),
      ext: document.getElementById("authExt").value.trim(),
      email: document.getElementById("authEmail").value.trim(),
    });
    await onCatalogChanged();
    notify("Составитель добавлен");
  };

  function showImportedBlocks(blocks) {
    importResults.innerHTML = "";
    if (!blocks || blocks.length === 0) {
      importResults.innerHTML = '<div class="info-box">Подходящих именованных блоков оборудования не найдено.</div>';
      return;
    }
    blocks.forEach((b) => {
      const card = document.createElement("div");
      card.className = "variant-card";
      card.innerHTML = `
        <div class="variant-title">${b.block_name} (${b.width_mm} × ${b.length_mm} мм)</div>
        <div class="variant-meta">Категория: ${b.category} | Вводов кабеля: ${b.cable_entries.length} | Крепежных отв.: ${b.mount_holes.length}</div>
        <button class="btn btn-sm btn-primary" style="margin-top:6px;">Добавить в БД как ${b.suggested_code}</button>
      `;
      card.querySelector("button").onclick = async () => {
        await api.saveEquipment({
          code: b.suggested_code,
          name: b.name,
          brand: "CAD Import",
          category: b.category,
          topology: "standalone",
          shape: "custom_cad",
          body_length_mm: b.length_mm,
          body_width_mm: b.width_mm,
          passage_width_mm: 500,
          total_width_mm: b.width_mm,
          cable_entries: b.cable_entries,
          mount_holes: b.mount_holes,
          custom_contour: b.custom_contour,
        });
        await onCatalogChanged();
        notify(`Блок ${b.block_name} импортирован в базу!`);
      };
      importResults.appendChild(card);
    });
  }

  btnOpenImport.onclick = () => { importModal.style.display = "flex"; };
  btnCloseImport.onclick = () => { importModal.style.display = "none"; };
  importFile.onchange = async () => {
    const f = importFile.files[0];
    if (!f) return;
    try {
      const res = await api.importCadBlocks(f, false);
      showImportedBlocks(res.blocks);
    } catch (err) {
      notify(err.message, true);
    }
  };
  btnImportInputLib.onclick = async () => {
    try {
      const res = await api.importInputLibrary();
      importModal.style.display = "flex";
      showImportedBlocks(res.blocks);
    } catch (err) {
      notify(err.message, true);
    }
  };

  document.querySelectorAll("[data-cattab]").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll("[data-cattab]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const target = btn.dataset.cattab;
      ["equipment", "devices", "companies"].forEach((id) => {
        document.getElementById(`cattab-${id}`).style.display = id === target ? "block" : "none";
      });
    };
  });

  return {
    renderAll: () => {
      renderEquipmentTable();
      renderDevicesTable();
      renderCompaniesAndAuthors();
    },
  };
}
