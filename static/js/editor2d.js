// 2D opening constructor and live SVG/BOM preview module
import { api } from "./api.js";

export function initEditor2d(state, notify) {
  const openingWidthInput = document.getElementById("openingWidthMm");
  const desiredPassagesInput = document.getElementById("desiredPassages");
  const preferredCategory = document.getElementById("preferredCategory");
  const defaultEntryDev = document.getElementById("defaultEntryDev");
  const defaultExitDev = document.getElementById("defaultExitDev");
  const reqEmergency = document.getElementById("reqEmergency");
  const hasReception = document.getElementById("hasReception");
  const receptionOptionsRow = document.getElementById("receptionOptionsRow");
  const receptionWidthMm = document.getElementById("receptionWidthMm");
  const receptionNiche = document.getElementById("receptionNiche");
  const suggestBtn = document.getElementById("btnSuggestLayouts");
  const variantsBox = document.getElementById("suggestVariantsList");
  const addCatSelect = document.getElementById("addCatalogSelect");
  const btnAddEq = document.getElementById("btnAddEquipment");
  const btnAddReception = document.getElementById("btnAddReception");
  const btnAddWallStep = document.getElementById("btnAddWallStep");
  const btnResetPreset = document.getElementById("btnResetPreset");
  const psuNoteInput = document.getElementById("psuLocationNote");
  const lineupContainer = document.getElementById("lineupItemsContainer");

  const chkShowCabling = document.getElementById("chkShowCabling");
  const selectTagStyle = document.getElementById("selectTagStyle");
  const warningsBox = document.getElementById("layoutWarningsBox");
  const metricsBar = document.getElementById("layoutMetricsBar");
  const planViewport = document.getElementById("planSvgViewport");
  const cablesViewport = document.getElementById("cablesSvgViewport");
  const specContent = document.getElementById("specPreviewContent");

  let previewTimer = null;

  function schedulePreview() {
    clearTimeout(previewTimer);
    previewTimer = setTimeout(refreshPreview, 120);
  }

  function populateSelectors() {
    addCatSelect.innerHTML = "";
    state.equipment.forEach((eq) => {
      const opt = document.createElement("option");
      opt.value = eq.code;
      opt.textContent = `${eq.name} (${eq.total_width_mm} мм)`;
      addCatSelect.appendChild(opt);
    });

    [defaultEntryDev, defaultExitDev].forEach((sel, idx) => {
      sel.innerHTML = '<option value="">— Без устройства —</option>';
      state.devices
        .filter((d) => ["face_tablet", "qr_rfid_reader", "card_collector"].includes(d.device_type))
        .forEach((d) => {
          const opt = document.createElement("option");
          opt.value = d.code;
          opt.textContent = d.name;
          sel.appendChild(opt);
        });
      sel.value = idx === 0 ? "RA08_TABLET" : "QR_RFID_EMBED";
    });
  }

  function renderLineupList() {
    lineupContainer.innerHTML = "";
    const eqMap = Object.fromEntries(state.equipment.map((e) => [e.code, e]));
    const devOpts = state.devices;

    state.opening.items.forEach((item, idx) => {
      const card = document.createElement("div");
      card.className = "lineup-item";

      let title = item.item_kind === "reception"
        ? "Стойка ресепшн"
        : item.item_kind === "wall_step"
          ? "Выступ стены"
          : (eqMap[item.catalog_code]?.name || item.catalog_code);

      const eq = eqMap[item.catalog_code];
      const head = document.createElement("div");
      head.className = "lineup-head";
      head.innerHTML = `
        <span>#${idx + 1} ${title}</span>
        <div style="display:flex; gap:4px;">
          <button class="btn btn-sm btn-secondary" data-act="up">↑</button>
          <button class="btn btn-sm btn-secondary" data-act="down">↓</button>
          <button class="btn btn-sm btn-danger" data-act="del">✕</button>
        </div>
      `;
      head.querySelector('[data-act="up"]').onclick = () => {
        if (idx === 0) return;
        const arr = state.opening.items;
        [arr[idx - 1], arr[idx]] = [arr[idx], arr[idx - 1]];
        renderLineupList();
        schedulePreview();
      };
      head.querySelector('[data-act="down"]').onclick = () => {
        const arr = state.opening.items;
        if (idx >= arr.length - 1) return;
        [arr[idx + 1], arr[idx]] = [arr[idx], arr[idx + 1]];
        renderLineupList();
        schedulePreview();
      };
      head.querySelector('[data-act="del"]').onclick = () => {
        state.opening.items.splice(idx, 1);
        renderLineupList();
        schedulePreview();
      };
      card.appendChild(head);

      const controls = document.createElement("div");
      controls.className = "lineup-controls";

      // Gap before item
      const gapWrap = document.createElement("label");
      gapWrap.innerHTML = `Отступ слева (мм): <input type="number" value="${item.gap_before_mm ?? 60}" min="0" step="10"/>`;
      gapWrap.querySelector("input").oninput = (e) => {
        item.gap_before_mm = Number(e.target.value || 0);
        schedulePreview();
      };
      controls.appendChild(gapWrap);

      if (item.item_kind === "reception" || item.item_kind === "wall_step" || eq?.category === "railing") {
        const wWrap = document.createElement("label");
        wWrap.innerHTML = `Ширина (мм): <input type="number" value="${item.width_override_mm || eq?.total_width_mm || 1200}" min="100" step="50"/>`;
        wWrap.querySelector("input").oninput = (e) => {
          item.width_override_mm = Number(e.target.value || 500);
          schedulePreview();
        };
        controls.appendChild(wWrap);
        if (item.item_kind === "reception") {
          const nicheWrap = document.createElement("label");
          nicheWrap.innerHTML = `<input type="checkbox" ${item.has_psu_niche ? "checked" : ""}/> Ниша БП`;
          nicheWrap.querySelector("input").onchange = (e) => {
            item.has_psu_niche = e.target.checked;
            schedulePreview();
          };
          controls.appendChild(nicheWrap);
        }
      } else if (eq) {
        if (eq.topology === "corridor_pedestals") {
          const lanesWrap = document.createElement("label");
          lanesWrap.innerHTML = `Кол-во проходов: <input type="number" value="${item.lanes || 1}" min="1" max="8"/>`;
          lanesWrap.querySelector("input").oninput = (e) => {
            item.lanes = Math.max(1, Number(e.target.value || 1));
            schedulePreview();
          };
          controls.appendChild(lanesWrap);
        } else {
          const hingeWrap = document.createElement("label");
          hingeWrap.innerHTML = `Стойка/петли: <select><option value="left">Слева</option><option value="right">Справа</option></select>`;
          const hSel = hingeWrap.querySelector("select");
          hSel.value = item.swing_hinge || "left";
          hSel.onchange = (e) => {
            item.swing_hinge = e.target.value;
            schedulePreview();
          };
          controls.appendChild(hingeWrap);
        }

        if (["swing_gate", "antipanic_barrier"].includes(eq.category)) {
          const dirWrap = document.createElement("label");
          dirWrap.innerHTML = `Открывание: <select><option value="out">Наружу (на выход)</option><option value="in">Внутрь</option><option value="both">Маятник (в обе)</option></select>`;
          const dSel = dirWrap.querySelector("select");
          dSel.value = item.swing_dir || "out";
          dSel.onchange = (e) => {
            item.swing_dir = e.target.value;
            schedulePreview();
          };
          controls.appendChild(dirWrap);
        }

        if (eq.category !== "railing") {
          const entrySel = document.createElement("label");
          entrySel.innerHTML = `На ВХОД: <select></select>`;
          const es = entrySel.querySelector("select");
          es.innerHTML = '<option value="">— Нет —</option>' + devOpts.map((d) => `<option value="${d.code}">${d.name}</option>`).join("");
          es.value = (item.entry_devices && item.entry_devices[0]) || "";
          es.onchange = (e) => {
            item.entry_devices = e.target.value ? [e.target.value] : [];
            schedulePreview();
          };
          controls.appendChild(entrySel);

          const exitSel = document.createElement("label");
          exitSel.innerHTML = `На ВЫХОД: <select></select>`;
          const xs = exitSel.querySelector("select");
          xs.innerHTML = '<option value="">— Нет —</option>' + devOpts.map((d) => `<option value="${d.code}">${d.name}</option>`).join("");
          xs.value = (item.exit_devices && item.exit_devices[0]) || "";
          xs.onchange = (e) => {
            item.exit_devices = e.target.value ? [e.target.value] : [];
            schedulePreview();
          };
          controls.appendChild(exitSel);

          const remSel = document.createElement("label");
          remSel.innerHTML = `Пульт / упр.: <select></select>`;
          const rs = remSel.querySelector("select");
          rs.innerHTML = '<option value="">— Нет —</option>' + devOpts.filter((d) => ["wireless_remote", "wired_remote", "controller"].includes(d.device_type)).map((d) => `<option value="${d.code}">${d.name}</option>`).join("");
          rs.value = (item.common_devices && item.common_devices[0]) || "";
          rs.onchange = (e) => {
            item.common_devices = e.target.value ? [e.target.value] : [];
            schedulePreview();
          };
          controls.appendChild(remSel);
        }
      }

      card.appendChild(controls);
      lineupContainer.appendChild(card);
    });
  }

  async function refreshPreview() {
    try {
      state.opening.opening_width_mm = Number(openingWidthInput.value || 3722);
      state.opening.show_cabling = chkShowCabling.checked;
      state.opening.cable_tag_style = selectTagStyle.value;
      state.opening.psu_location_note = psuNoteInput.value;

      const data = await api.previewLayout(state.opening);
      planViewport.innerHTML = data.plan_svg;
      cablesViewport.innerHTML = data.cables_svg;

      if (data.warnings && data.warnings.length > 0) {
        warningsBox.style.display = "block";
        warningsBox.innerHTML = data.warnings.map((w) => `⚠ ${w}`).join("<br/>");
      } else {
        warningsBox.style.display = "none";
      }

      const m = data.metrics || {};
      metricsBar.innerHTML = `
        <span class="metric-chip">Проем: <b>${m.opening_width_mm} мм</b></span>
        <span class="metric-chip">Занято: <b>${m.occupied_width_mm} мм</b></span>
        <span class="metric-chip">Зазор справа: <b>${m.right_gap_mm} мм</b></span>
        <span class="metric-chip">Проходов: <b>${m.total_passages}</b></span>
        <span class="metric-chip">Эвак. проход: <b>${m.emergency_clear_width_mm} мм</b></span>
      `;

      renderSpecPreview(data);
    } catch (err) {
      notify(err.message, true);
    }
  }

  function renderSpecPreview(data) {
    const bomRows = (data.bom || [])
      .map((r) => `<tr><td>${r.index}</td><td>${r.name}</td><td>${r.unit}</td><td><b>${r.qty}</b></td></tr>`)
      .join("");
    const cableRows = (data.cables || [])
      .map((c) => `<tr><td><b>${c.tag}</b></td><td>${c.cable_type}</td><td>${c.source_node}</td><td>${c.target_pedestal_label}</td></tr>`)
      .join("");
    const tz = data.tz_sections || {};
    const perModelHtml = (tz.per_model_sections || [])
      .map(
        (s) => `
          <h4>${s.model_name}</h4>
          <p>${(s.power || []).join(" ")}</p>
          <p>${(s.aps || []).join(" ")}</p>
          <p>${(s.scs || []).join(" ")}</p>
        `
      )
      .join("");

    specContent.innerHTML = `
      <h3>Спецификация оборудования</h3>
      <table class="data-table">
        <thead><tr><th>№</th><th>Наименование</th><th>Ед.</th><th>Кол-во</th></tr></thead>
        <tbody>${bomRows}</tbody>
      </table>
      <h3 style="margin-top:16px;">Ведомость кабельных линий</h3>
      <table class="data-table">
        <thead><tr><th>Марка</th><th>Кабель</th><th>Откуда</th><th>Куда</th></tr></thead>
        <tbody>${cableRows}</tbody>
      </table>
      <h3 style="margin-top:16px;">Сформированный текст ТЗ</h3>
      <p>${tz.configuration || ""}</p>
      ${perModelHtml}
    `;
  }

  async function runAutoSuggest() {
    try {
      const req = {
        opening_width_mm: Number(openingWidthInput.value || 3722),
        desired_passages: desiredPassagesInput.value ? Number(desiredPassagesInput.value) : null,
        require_emergency_exit: reqEmergency.checked,
        has_reception: hasReception.checked,
        reception_width_mm: Number(receptionWidthMm.value || 1600),
        reception_has_niche: receptionNiche.checked,
        preferred_category: preferredCategory.value,
        default_entry_device: defaultEntryDev.value,
        default_exit_device: defaultExitDev.value,
      };
      const res = await api.suggestLayouts(req);
      variantsBox.innerHTML = "";
      if (!res.variants || res.variants.length === 0) {
        variantsBox.innerHTML = '<div class="info-box">Подходящих вариантов для указанных условий не найдено. Попробуйте изменить ширину или снять ограничение.</div>';
        return;
      }
      res.variants.forEach((v) => {
        const div = document.createElement("div");
        div.className = "variant-card";
        div.innerHTML = `
          <div class="variant-title">${v.title}</div>
          <div class="variant-meta">Проходов: ${v.metrics.total_passages} | Эвак: ${v.metrics.emergency_clear_width_mm} мм | Зазор справа: ${v.metrics.right_gap_mm} мм</div>
        `;
        div.onclick = () => {
          state.opening.items = v.opening.items;
          state.opening.opening_width_mm = v.opening.opening_width_mm;
          renderLineupList();
          refreshPreview();
          notify("Вариант расстановки применён");
        };
        variantsBox.appendChild(div);
      });
    } catch (err) {
      notify(err.message, true);
    }
  }

  // Event bindings
  hasReception.onchange = () => {
    receptionOptionsRow.style.display = hasReception.checked ? "grid" : "none";
  };
  suggestBtn.onclick = runAutoSuggest;
  openingWidthInput.oninput = schedulePreview;
  psuNoteInput.oninput = schedulePreview;
  chkShowCabling.onchange = refreshPreview;
  selectTagStyle.onchange = refreshPreview;

  btnAddEq.onclick = () => {
    const code = addCatSelect.value;
    if (!code) return;
    const eq = state.equipment.find((e) => e.code === code);
    const isPassive = eq?.category === "railing";
    const isGate = ["swing_gate", "antipanic_barrier"].includes(eq?.category);
    state.opening.items.push({
      instance_id: `item_${Date.now()}`,
      item_kind: "equipment",
      catalog_code: code,
      lanes: 1,
      gap_before_mm: state.opening.items.length === 0 ? 60 : 40,
      swing_hinge: "left",
      swing_dir: "out",
      entry_devices: !isPassive && !isGate && defaultEntryDev.value ? [defaultEntryDev.value] : [],
      exit_devices: !isPassive && !isGate && defaultExitDev.value ? [defaultExitDev.value] : [],
      common_devices: !isPassive ? (isGate && eq?.brand === "Oxgard" ? ["REMOTE_UPU02"] : ["REMOTE_WIRELESS"]) : [],
    });
    renderLineupList();
    refreshPreview();
  };

  btnAddReception.onclick = () => {
    state.opening.items.push({
      instance_id: `rec_${Date.now()}`,
      item_kind: "reception",
      width_override_mm: 1600,
      depth_override_mm: 2000,
      has_psu_niche: true,
      gap_before_mm: 40,
    });
    renderLineupList();
    refreshPreview();
  };

  btnAddWallStep.onclick = () => {
    state.opening.items.push({
      instance_id: `wall_${Date.now()}`,
      item_kind: "wall_step",
      width_override_mm: 250,
      depth_override_mm: 600,
      gap_before_mm: 0,
    });
    renderLineupList();
    refreshPreview();
  };

  btnResetPreset.onclick = () => {
    openingWidthInput.value = 3722;
    state.opening.opening_width_mm = 3722;
    state.opening.items = [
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
    ];
    renderLineupList();
    refreshPreview();
  };

  document.querySelectorAll("[data-subtab]").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll("[data-subtab]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const target = btn.dataset.subtab;
      ["plan", "cables", "spec"].forEach((id) => {
        document.getElementById(`subtab-${id}`).style.display = id === target ? "block" : "none";
      });
    };
  });

  return {
    populateSelectors,
    renderLineupList,
    refreshPreview,
    syncFromState: () => {
      openingWidthInput.value = state.opening.opening_width_mm;
      chkShowCabling.checked = state.opening.show_cabling;
      selectTagStyle.value = state.opening.cable_tag_style || "ru";
      psuNoteInput.value = state.opening.psu_location_note || "";
      renderLineupList();
      refreshPreview();
    },
  };
}
