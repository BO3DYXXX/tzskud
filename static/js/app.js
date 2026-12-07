// Main TZ Studio SPA controller
import { api } from "./api.js";
import { initCatalogUi } from "./catalog_ui.js";
import { initDwgOverlay } from "./dwg_overlay.js";
import { initEditor2d } from "./editor2d.js";

const toastEl = document.getElementById("toast");
function notify(msg, isError = false) {
  toastEl.textContent = msg;
  toastEl.style.background = isError ? "#dc2626" : "#0f172a";
  toastEl.classList.add("show");
  setTimeout(() => toastEl.classList.remove("show"), 3200);
}

const state = {
  id: null,
  name: "ТЗ СКУД — ООО СК АЛГА",
  company_code: "UNIVERSE_SOFT",
  author_id: null,
  include_it_section: true,
  use_cad_overlay_in_pdf: false,
  client: {
    company_name: 'ООО СК "АЛГА"',
    inn: "",
    kpp: "",
    object_name: "Фитнес-клуб (входная группа)",
    object_address: "г. Казань",
    contract_number: "Договор-Счет 408/Т",
    contract_date: "04.09.2026",
    contact_person: "",
  },
  opening: {
    opening_width_mm: 3722,
    wall_depth_mm: 1800,
    show_cabling: true,
    cable_tag_style: "ru",
    psu_location_note: "в нише под стойкой ресепшн (или месте, согласованном с Заказчиком)",
    items: [
      {
        instance_id: "t1",
        item_kind: "equipment",
        catalog_code: "HF_TR04",
        lanes: 1,
        gap_before_mm: 60,
        swing_hinge: "left",
        swing_dir: "out",
        entry_devices: ["RA08_TABLET"],
        exit_devices: ["QR_RFID_EMBED"],
        common_devices: ["REMOTE_WIRELESS"],
      },
      {
        instance_id: "t2",
        item_kind: "equipment",
        catalog_code: "HF_TR04",
        lanes: 1,
        gap_before_mm: 40,
        swing_hinge: "left",
        swing_dir: "out",
        entry_devices: ["RA08_TABLET"],
        exit_devices: ["QR_RFID_EMBED"],
        common_devices: ["REMOTE_WIRELESS"],
      },
      {
        instance_id: "k1",
        item_kind: "equipment",
        catalog_code: "CARDDEX_XTA04",
        lanes: 1,
        gap_before_mm: 40,
        swing_hinge: "left",
        swing_dir: "out",
        entry_devices: [],
        exit_devices: [],
        common_devices: [],
      },
    ],
    cad_overlay: null,
  },
  equipment: [],
  devices: [],
  companies: [],
  authors: [],
};

function syncRequisitesFromDom() {
  state.name = document.getElementById("projName").value;
  state.company_code = document.getElementById("selectCompany").value;
  state.author_id = Number(document.getElementById("selectAuthor").value || 0) || null;
  state.include_it_section = document.getElementById("chkIncludeIt").checked;
  state.client = {
    company_name: document.getElementById("clientCompany").value,
    inn: document.getElementById("clientInn").value,
    kpp: document.getElementById("clientKpp").value,
    object_name: document.getElementById("clientObject").value,
    object_address: document.getElementById("clientAddress").value,
    contract_number: document.getElementById("clientContract").value,
    contract_date: document.getElementById("clientContractDate").value,
    contact_person: "",
  };
}

function syncRequisitesToDom() {
  document.getElementById("projName").value = state.name || "";
  document.getElementById("selectCompany").value = state.company_code || "UNIVERSE_SOFT";
  if (state.author_id) document.getElementById("selectAuthor").value = String(state.author_id);
  document.getElementById("chkIncludeIt").checked = state.include_it_section !== false;
  document.getElementById("clientCompany").value = state.client.company_name || "";
  document.getElementById("clientInn").value = state.client.inn || "";
  document.getElementById("clientKpp").value = state.client.kpp || "";
  document.getElementById("clientObject").value = state.client.object_name || "";
  document.getElementById("clientAddress").value = state.client.object_address || "";
  document.getElementById("clientContract").value = state.client.contract_number || "";
  document.getElementById("clientContractDate").value = state.client.contract_date || "";
  document.getElementById("activeProjectBadge").textContent = state.name || "Новый проект";
  updateCompanySummary();
}

function updateCompanySummary() {
  const comp = state.companies.find((c) => c.code === document.getElementById("selectCompany").value);
  const box = document.getElementById("companySummaryBox");
  if (!comp) return;
  box.innerHTML = `<b>${comp.legal_name}</b><br/>Тел: ${comp.phone} · ${comp.support_email} · ${comp.website}`;
}

function buildPayload() {
  syncRequisitesFromDom();
  return {
    id: state.id,
    name: state.name,
    company_code: state.company_code,
    author_id: state.author_id,
    client: state.client,
    opening: state.opening,
    include_it_section: state.include_it_section,
    use_cad_overlay_in_pdf: state.use_cad_overlay_in_pdf,
  };
}

let editorCtrl;
let catalogCtrl;

async function loadAllReferenceData() {
  const [eq, dev, comp, auth] = await Promise.all([
    api.listEquipment(),
    api.listDevices(),
    api.listCompanies(),
    api.listAuthors(),
  ]);
  state.equipment = eq;
  state.devices = dev;
  state.companies = comp;
  state.authors = auth;

  const selComp = document.getElementById("selectCompany");
  selComp.innerHTML = comp.map((c) => `<option value="${c.code}">${c.brand_title} (${c.legal_name})</option>`).join("");
  selComp.value = state.company_code;

  const selAuth = document.getElementById("selectAuthor");
  selAuth.innerHTML = auth.map((a) => `<option value="${a.id}">${a.full_name} (${a.email})</option>`).join("");
  if (!state.author_id && auth.length) state.author_id = auth[0].id;
  if (state.author_id) selAuth.value = String(state.author_id);

  updateCompanySummary();
  editorCtrl.populateSelectors();
  catalogCtrl.renderAll();
}

async function refreshSavedProjects() {
  const list = await api.listProjects();
  const wrap = document.getElementById("savedProjectsList");
  if (!list.length) {
    wrap.innerHTML = '<div class="info-box">Сохранённых проектов пока нет — нажмите «Сохранить проект» в верхней панели.</div>';
    return;
  }
  wrap.innerHTML = "";
  list.forEach((p) => {
    const card = document.createElement("div");
    card.className = "project-card";
    card.innerHTML = `
      <div><b>${p.name}</b><br/><small style="color:#64748b">${p.updated_at}</small></div>
      <div style="display:flex; gap:6px;">
        <button class="btn btn-sm btn-primary" data-load="${p.id}">Открыть</button>
        <button class="btn btn-sm btn-danger" data-del="${p.id}">✕</button>
      </div>
    `;
    card.querySelector("[data-load]").onclick = () => {
      Object.assign(state, p.payload);
      syncRequisitesToDom();
      editorCtrl.syncFromState();
      notify(`Проект «${p.name}» загружен`);
    };
    card.querySelector("[data-del]").onclick = async () => {
      await api.deleteProject(p.id);
      refreshSavedProjects();
      notify("Проект удалён");
    };
    wrap.appendChild(card);
  });
}

async function refreshPdfPreview() {
  try {
    const blob = await api.exportBlob("/api/export/pdf", buildPayload());
    const url = URL.createObjectURL(blob);
    document.getElementById("pdfPreviewFrame").src = url;
  } catch (err) {
    notify(err.message, true);
  }
}

async function triggerDownload(endpoint, filename) {
  try {
    const blob = await api.exportBlob(endpoint, buildPayload());
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  } catch (err) {
    notify(err.message, true);
  }
}

function switchTab(tabId) {
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabId));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabId}`));
  if (tabId === "export") {
    refreshPdfPreview();
  }
}

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.onclick = () => switchTab(btn.dataset.tab);
});

document.getElementById("selectCompany").onchange = updateCompanySummary;
document.getElementById("btnSaveProject").onclick = async () => {
  const saved = await api.saveProject(buildPayload());
  state.id = saved.id;
  document.getElementById("activeProjectBadge").textContent = saved.name;
  await refreshSavedProjects();
  notify("Проект сохранён");
};
document.getElementById("btnNewProject").onclick = () => {
  state.id = null;
  state.name = "Новый проект ТЗ СКУД";
  syncRequisitesToDom();
  notify("Создан новый проект");
};
document.getElementById("btnGoExport").onclick = () => switchTab("export");
document.getElementById("btnRefreshPdf").onclick = refreshPdfPreview;
document.getElementById("btnDownloadPdf").onclick = () => triggerDownload("/api/export/pdf", "Техническое_задание_СКУД.pdf");
document.getElementById("btnDownloadDxf").onclick = () => triggerDownload("/api/export/dxf", "Входная_группа_расстановка.dxf");
document.getElementById("btnDownloadZip").onclick = () => triggerDownload("/api/export/zip", "ТЗ_СКУД_комплект.zip");
document.getElementById("btnDownloadZip2").onclick = () => triggerDownload("/api/export/zip", "ТЗ_СКУД_комплект.zip");

editorCtrl = initEditor2d(state, notify);
catalogCtrl = initCatalogUi(state, notify, loadAllReferenceData);
initDwgOverlay(state, notify, (detectedWidth) => {
  state.opening.opening_width_mm = detectedWidth;
  document.getElementById("openingWidthMm").value = detectedWidth;
  editorCtrl.refreshPreview();
});

await loadAllReferenceData();
syncRequisitesToDom();
editorCtrl.syncFromState();
await refreshSavedProjects();
