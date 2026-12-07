// REST API helper module for TZ Studio

async function requestJson(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    let msg = `Ошибка ${res.status}`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch (_) {}
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  // Catalog
  listEquipment: () => requestJson("/api/catalog/equipment"),
  saveEquipment: (item) => requestJson("/api/catalog/equipment", { method: "POST", body: JSON.stringify(item) }),
  deleteEquipment: (code) => requestJson(`/api/catalog/equipment/${encodeURIComponent(code)}`, { method: "DELETE" }),
  getEquipmentSvg: async (code) => {
    const res = await fetch(`/api/catalog/equipment/${encodeURIComponent(code)}/svg`);
    return res.text();
  },
  listDevices: () => requestJson("/api/catalog/devices"),
  saveDevice: (item) => requestJson("/api/catalog/devices", { method: "POST", body: JSON.stringify(item) }),
  deleteDevice: (code) => requestJson(`/api/catalog/devices/${encodeURIComponent(code)}`, { method: "DELETE" }),
  importCadBlocks: async (file, autoSave = false) => {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch(`/api/catalog/import-cad?auto_save=${autoSave ? "true" : "false"}`, { method: "POST", body: fd });
    if (!res.ok) throw new Error((await res.json()).detail || "Ошибка импорта");
    return res.json();
  },
  importInputLibrary: () => requestJson("/api/catalog/import-input-library", { method: "POST" }),

  // Profiles
  listCompanies: () => requestJson("/api/profiles/companies"),
  saveCompany: (item) => requestJson("/api/profiles/companies", { method: "POST", body: JSON.stringify(item) }),
  listAuthors: () => requestJson("/api/profiles/authors"),
  saveAuthor: (item) => requestJson("/api/profiles/authors", { method: "POST", body: JSON.stringify(item) }),

  // Layout
  suggestLayouts: (req) => requestJson("/api/layout/suggest", { method: "POST", body: JSON.stringify(req) }),
  previewLayout: (opening) => requestJson("/api/layout/preview", { method: "POST", body: JSON.stringify(opening) }),

  // CAD Overlay
  getCadStatus: () => requestJson("/api/cad/status"),
  setOdaPath: (path) => requestJson("/api/cad/converter-config", { method: "POST", body: JSON.stringify({ oda_converter_path: path }) }),
  loadSampleCad: (id) => requestJson(`/api/cad/load-sample/${encodeURIComponent(id)}`, { method: "POST" }),
  uploadCad: async (file) => {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch("/api/cad/upload", { method: "POST", body: fd });
    if (!res.ok) throw new Error((await res.json()).detail || "Ошибка загрузки CAD");
    return res.json();
  },
  overlayCad: (req) => requestJson("/api/cad/overlay", { method: "POST", body: JSON.stringify(req) }),

  // Projects & Exports
  listProjects: () => requestJson("/api/projects"),
  saveProject: (payload) => requestJson("/api/projects", { method: "POST", body: JSON.stringify(payload) }),
  deleteProject: (id) => requestJson(`/api/projects/${id}`, { method: "DELETE" }),
  exportBlob: async (endpoint, payload) => {
    const res = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`Ошибка экспорта (${res.status})`);
    return res.blob();
  },
};
