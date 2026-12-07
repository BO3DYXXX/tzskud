// Client DWG/DXF interactive viewer, layer toggle, endpoint snap, and 2-point angled overlay
import { api } from "./api.js";

export function initDwgOverlay(state, notify, onWidthDetected) {
  const statusBox = document.getElementById("cadConverterStatus");
  const odaInput = document.getElementById("odaPathInput");
  const btnSaveOda = document.getElementById("btnSaveOdaPath");
  const fileInput = document.getElementById("cadFileInput");
  const btnSampleStraight = document.getElementById("btnLoadSampleStraight");
  const btnSampleAngled = document.getElementById("btnLoadSampleAngled");
  const unitScaleSel = document.getElementById("cadUnitScale");
  const chkSnap = document.getElementById("chkCadSnap");
  const chkFlip = document.getElementById("chkCadFlipSide");
  const chkUseInPdf = document.getElementById("chkUseCadInPdf");
  const btnPick = document.getElementById("btnPickPoints");
  const btnOverlay = document.getElementById("btnApplyOverlay");
  const btnResetView = document.getElementById("btnResetCadView");
  const pickHint = document.getElementById("cadPickHint");
  const downloadsBox = document.getElementById("cadDownloads");
  const layersBox = document.getElementById("cadLayersList");
  const viewport = document.getElementById("cadSvgViewport");

  let session = null; // { session_id, layers, snap_points, bounds }
  let pickMode = false;
  let pickedA = null;
  let pickedB = null;
  let viewBox = null; // { x, y, w, h }
  let isPanning = false;
  let panStart = null;
  let snapCircle = null;

  async function refreshStatus() {
    try {
      const st = await api.getCadStatus();
      odaInput.value = st.oda_path || "";
      const dwgTxt = st.dwg_read_supported
        ? `Активен бэкенд: <b>${st.backend.toUpperCase()}</b> (чтение и запись .dwg доступны)`
        : `Формат <b>.dxf</b> работает из коробки. Для прямого <b>.dwg</b> укажите ODA File Converter или запустите в Docker с LibreDWG.`;
      statusBox.innerHTML = dwgTxt;
    } catch (_) {}
  }

  function applyLayerVisibility() {
    const svg = viewport.querySelector("svg");
    if (!svg) return;
    const checks = Array.from(layersBox.querySelectorAll("input[type=checkbox]"));
    const visible = new Set(checks.filter((c) => c.checked).map((c) => c.dataset.layer));
    svg.querySelectorAll("g[data-layer]").forEach((g) => {
      g.style.display = visible.has(g.dataset.layer) ? "" : "none";
    });
  }

  function getVisibleLayers() {
    return Array.from(layersBox.querySelectorAll("input[type=checkbox]"))
      .filter((c) => c.checked)
      .map((c) => c.dataset.layer);
  }

  function loadSessionResult(res) {
    session = res;
    pickedA = null;
    pickedB = null;
    downloadsBox.style.display = "none";
    unitScaleSel.value = String(res.suggested_unit_scale || 1);

    layersBox.innerHTML = "";
    res.layers.forEach((l) => {
      const row = document.createElement("label");
      row.className = "layer-item";
      row.innerHTML = `<span><input type="checkbox" checked data-layer="${l.name}"/> ${l.name}</span><span>${l.entity_count}</span>`;
      row.querySelector("input").onchange = applyLayerVisibility;
      layersBox.appendChild(row);
    });

    viewport.innerHTML = res.preview_svg;
    snapCircle = null;
    const svg = viewport.querySelector("svg");
    if (svg) {
      const vb = svg.getAttribute("viewBox").split(/\s+/).map(Number);
      viewBox = { x: vb[0], y: vb[1], w: vb[2], h: vb[3] };
      attachSvgHandlers(svg);
    }
    pickHint.innerHTML = `Файл <b>${res.filename}</b> загружен. Нажмите <b>«Указать Точку А и Б»</b> и кликните по краям проема.`;
  }

  function clientToCadPoint(svg, clientX, clientY) {
    const pt = svg.createSVGPoint();
    pt.x = clientX;
    pt.y = clientY;
    const ctm = svg.getScreenCTM().inverse();
    const svgPt = pt.matrixTransform(ctm);
    let cadX = svgPt.x;
    let cadY = -svgPt.y; // SVG Y is flipped relative to CAD Y

    if (chkSnap.checked && session && session.snap_points) {
      const thresh = (viewBox?.w || 2000) * 0.025;
      let bestDist = thresh;
      let best = null;
      for (const [sx, sy] of session.snap_points) {
        const d = Math.hypot(sx - cadX, sy - cadY);
        if (d < bestDist) {
          bestDist = d;
          best = [sx, sy];
        }
      }
      if (best) {
        cadX = best[0];
        cadY = best[1];
      }
    }
    return [cadX, cadY];
  }

  function updateMarker(svg, id, cadPt, color) {
    let el = svg.querySelector(`#${id}`);
    if (!el) {
      el = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      el.setAttribute("id", id);
      svg.appendChild(el);
    }
    el.setAttribute("cx", cadPt[0]);
    el.setAttribute("cy", -cadPt[1]);
    el.setAttribute("r", (viewBox?.w || 2000) * 0.012);
    el.setAttribute("fill", color);
    el.setAttribute("stroke", "#ffffff");
    el.setAttribute("stroke-width", (viewBox?.w || 2000) * 0.003);
  }

  function attachSvgHandlers(svg) {
    svg.onwheel = (e) => {
      e.preventDefault();
      if (!viewBox) return;
      const factor = e.deltaY > 0 ? 1.18 : 0.85;
      const [cx, cy] = clientToCadPoint(svg, e.clientX, e.clientY);
      const sy = -cy;
      const nx = cx - (cx - viewBox.x) * factor;
      const ny = sy - (sy - viewBox.y) * factor;
      viewBox = { x: nx, y: ny, w: viewBox.w * factor, h: viewBox.h * factor };
      svg.setAttribute("viewBox", `${viewBox.x} ${viewBox.y} ${viewBox.w} ${viewBox.h}`);
    };

    svg.onmousedown = (e) => {
      if (pickMode) {
        const pt = clientToCadPoint(svg, e.clientX, e.clientY);
        if (!pickedA) {
          pickedA = pt;
          updateMarker(svg, "tzMarkerA", pt, "#16a34a");
          pickHint.innerHTML = `Точка А выбрана (${pt[0].toFixed(1)}, ${pt[1].toFixed(1)}). Теперь кликните <b>Точку Б</b> (противоположный край проема).`;
        } else {
          pickedB = pt;
          updateMarker(svg, "tzMarkerB", pt, "#dc2626");
          pickMode = false;
          viewport.classList.remove("picking");
          const scale = Number(unitScaleSel.value || 1);
          const distMm = Math.hypot(pickedB[0] - pickedA[0], pickedB[1] - pickedA[1]) * scale;
          const angle = (Math.atan2(pickedB[1] - pickedA[1], pickedB[0] - pickedA[0]) * 180) / Math.PI;
          pickHint.innerHTML = `Проем задан: <b>${distMm.toFixed(0)} мм</b>, угол: <b>${angle.toFixed(1)}°</b>. Нажмите «Наложить СКУД».`;
          if (onWidthDetected && distMm > 400) {
            onWidthDetected(Math.round(distMm));
          }
          runOverlay();
        }
        return;
      }
      isPanning = true;
      panStart = { x: e.clientX, y: e.clientY, vb: { ...viewBox } };
    };

    svg.onmousemove = (e) => {
      if (pickMode && chkSnap.checked && session) {
        const pt = clientToCadPoint(svg, e.clientX, e.clientY);
        if (!snapCircle || snapCircle.ownerSVGElement !== svg) {
          snapCircle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
          snapCircle.setAttribute("fill", "none");
          snapCircle.setAttribute("stroke", "#f59e0b");
          svg.appendChild(snapCircle);
        }
        snapCircle.setAttribute("cx", pt[0]);
        snapCircle.setAttribute("cy", -pt[1]);
        snapCircle.setAttribute("r", (viewBox?.w || 2000) * 0.015);
        snapCircle.setAttribute("stroke-width", (viewBox?.w || 2000) * 0.004);
      }
      if (!isPanning || !panStart) return;
      const rect = svg.getBoundingClientRect();
      const dx = ((e.clientX - panStart.x) / rect.width) * panStart.vb.w;
      const dy = ((e.clientY - panStart.y) / rect.height) * panStart.vb.h;
      viewBox = { x: panStart.vb.x - dx, y: panStart.vb.y - dy, w: panStart.vb.w, h: panStart.vb.h };
      svg.setAttribute("viewBox", `${viewBox.x} ${viewBox.y} ${viewBox.w} ${viewBox.h}`);
    };
  }

  window.addEventListener("mouseup", () => {
    isPanning = false;
  });

  async function runOverlay() {
    if (!session || !pickedA || !pickedB) {
      notify("Сначала загрузите план и укажите Точку А и Точку Б", true);
      return;
    }
    try {
      const cadOverlayCfg = {
        session_id: session.session_id,
        point_a: pickedA,
        point_b: pickedB,
        unit_scale_to_mm: Number(unitScaleSel.value || 1),
        flip_side: chkFlip.checked,
        visible_layers: getVisibleLayers(),
        crop_box: null,
      };
      state.opening.cad_overlay = cadOverlayCfg;
      state.use_cad_overlay_in_pdf = chkUseInPdf.checked;

      const res = await api.overlayCad({
        ...cadOverlayCfg,
        opening: state.opening,
      });

      viewport.innerHTML = res.overlay_svg;
      snapCircle = null;
      const svg = viewport.querySelector("svg");
      if (svg) {
        const vb = svg.getAttribute("viewBox").split(/\s+/).map(Number);
        viewBox = { x: vb[0], y: vb[1], w: vb[2], h: vb[3] };
        attachSvgHandlers(svg);
      }
      downloadsBox.style.display = "flex";
      downloadsBox.innerHTML = `<a class="btn btn-sm btn-primary" href="${res.download_dxf_url}" download>Скачать .DXF с СКУД</a>`;
      if (res.download_dwg_url) {
        downloadsBox.innerHTML += `<a class="btn btn-sm btn-accent" href="${res.download_dwg_url}" download>Скачать .DWG с СКУД</a>`;
      }
      notify(`Оборудование вписано в чертёж (${res.detected_width_mm} мм, угол ${res.angle_deg}°)`);
    } catch (err) {
      notify(err.message, true);
    }
  }

  btnSaveOda.onclick = async () => {
    await api.setOdaPath(odaInput.value);
    await refreshStatus();
    notify("Путь к ODA File Converter сохранён");
  };

  fileInput.onchange = async () => {
    const file = fileInput.files[0];
    if (!file) return;
    try {
      const res = await api.uploadCad(file);
      loadSessionResult(res);
      notify("Чертёж клиента загружен");
    } catch (err) {
      notify(err.message, true);
    }
  };

  btnSampleStraight.onclick = async () => {
    const res = await api.loadSampleCad("demo_vestibule_3722mm");
    loadSessionResult(res);
  };
  btnSampleAngled.onclick = async () => {
    const res = await api.loadSampleCad("demo_angled_fitness_2773mm");
    loadSessionResult(res);
  };

  btnPick.onclick = () => {
    if (!session) {
      notify("Сначала загрузите файл или выберите демо-план", true);
      return;
    }
    pickedA = null;
    pickedB = null;
    pickMode = true;
    viewport.classList.add("picking");
    pickHint.innerHTML = "Кликните <b>Точку А</b> (левый край проема) на чертеже.";
  };

  btnOverlay.onclick = runOverlay;
  chkFlip.onchange = () => { if (pickedA && pickedB) runOverlay(); };
  chkUseInPdf.onchange = () => { state.use_cad_overlay_in_pdf = chkUseInPdf.checked; };
  btnResetView.onclick = () => {
    if (session) loadSessionResult(session);
  };

  refreshStatus();
  return { refreshStatus };
}
