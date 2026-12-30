// Shelters and Emergency Supply Depot operational panel.

import { getLanguage, t, translateEnum, translateZoneName } from "../pages/i18n.js";

let activeTab = "shelters";

function appendSrContext(btn, label) {
  const sr = document.createElement("span");
  sr.className = "visually-hidden";
  sr.textContent = ` ${t("forItemContext", { name: label })}`;
  btn.appendChild(sr);
}

export function renderResourcesPanel(container, state, { onUpdateShelter, onUpdateResource }) {
  container.replaceChildren();
  const zoneNames = new Map(state.zones.map((z) => [z.id, z.name]));
  const isTamil = getLanguage() === "ta";

  const tabs = document.createElement("div");
  tabs.className = "sub-tabs";

  const shelterTab = document.createElement("button");
  shelterTab.type = "button";
  shelterTab.className = "zone-chip";
  shelterTab.textContent = t("tabShelters", { count: state.shelters.length });
  shelterTab.setAttribute("aria-pressed", String(activeTab === "shelters"));
  shelterTab.addEventListener("click", () => {
    activeTab = "shelters";
    renderResourcesPanel(container, state, { onUpdateShelter, onUpdateResource });
  });

  const supplyTab = document.createElement("button");
  supplyTab.type = "button";
  supplyTab.className = "zone-chip";
  supplyTab.textContent = t("tabSupplies", { count: state.resources.length });
  supplyTab.setAttribute("aria-pressed", String(activeTab === "supplies"));
  supplyTab.addEventListener("click", () => {
    activeTab = "supplies";
    renderResourcesPanel(container, state, { onUpdateShelter, onUpdateResource });
  });

  tabs.append(shelterTab, supplyTab);
  container.appendChild(tabs);

  const canEdit = state.role !== "affected";

  if (activeTab === "shelters") {
    const items = state.selectedZone
      ? state.shelters.filter((s) => s.zone_id === state.selectedZone)
      : state.shelters;
    const list = document.createElement("ul");
    list.className = "sub-list";
    list.setAttribute("role", "list");

    for (const shelter of items) {
      const li = document.createElement("li");
      const card = document.createElement("div");
      card.className = "resource-card";

      const head = document.createElement("div");
      head.className = "resource-head";
      const name = document.createElement("span");
      name.className = "resource-title";
      if (isTamil) name.lang = "en";
      name.textContent = shelter.name;
      const badge = document.createElement("span");
      badge.className = `badge ${
        shelter.status === "open"
          ? "badge-open"
          : shelter.status === "limited"
          ? "badge-high"
          : "badge-critical"
      }`;
      badge.textContent = translateEnum("shelterStatus", shelter.status).toUpperCase();
      head.append(name, badge);
      card.appendChild(head);

      const meta = document.createElement("p");
      meta.className = "panel-subtitle";
      const free = Math.max(0, shelter.capacity - shelter.occupied);
      const zName = translateZoneName(shelter.zone_id, zoneNames.get(shelter.zone_id) || shelter.zone_id);
      const lm = document.createElement("span");
      if (isTamil) lm.lang = "en";
      lm.textContent = shelter.landmark;
      meta.append(
        document.createTextNode(`${zName} · ${t("openOfCapacity", { free, capacity: shelter.capacity })} · `),
        lm
      );
      card.appendChild(meta);

      const access = document.createElement("div");
      access.className = "reason-list";
      for (const flag of shelter.accessibility || []) {
        const chip = document.createElement("span");
        chip.className = "reason-chip";
        chip.textContent = translateEnum("access", flag);
        access.appendChild(chip);
      }
      card.appendChild(access);

      if (canEdit) {
        const form = document.createElement("form");
        form.className = "quick-update";
        const sel = document.createElement("select");
        sel.setAttribute("aria-label", t("shelterStatusAria", { name: shelter.name }));
        for (const optVal of ["open", "limited", "full", "blocked"]) {
          const opt = document.createElement("option");
          opt.value = optVal;
          opt.textContent = translateEnum("shelterStatus", optVal);
          if (shelter.status === optVal) opt.selected = true;
          sel.appendChild(opt);
        }
        const occ = document.createElement("input");
        occ.type = "number";
        occ.inputMode = "numeric";
        occ.min = "0";
        occ.max = String(shelter.capacity);
        occ.value = String(shelter.occupied);
        occ.setAttribute("aria-label", t("shelterOccupiedAria", { name: shelter.name }));

        const saveBtn = document.createElement("button");
        saveBtn.type = "submit";
        saveBtn.className = "btn btn-secondary btn-sm";
        saveBtn.textContent = t("updateBtn");
        appendSrContext(saveBtn, shelter.name);

        form.append(sel, occ, saveBtn);
        form.addEventListener("submit", async (e) => {
          e.preventDefault();
          saveBtn.disabled = true;
          try {
            await onUpdateShelter(shelter.id, {
              status: sel.value,
              occupied: Number(occ.value),
            });
          } finally {
            saveBtn.disabled = false;
          }
        });
        card.appendChild(form);
      }

      li.appendChild(card);
      list.appendChild(li);
    }

    if (items.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = t("emptyShelters");
      container.appendChild(empty);
    } else {
      container.appendChild(list);
    }
    return;
  }

  // Supplies tab
  const items = state.selectedZone
    ? state.resources.filter((r) => r.zone_id === state.selectedZone)
    : state.resources;
  const list = document.createElement("ul");
  list.className = "sub-list";
  list.setAttribute("role", "list");

  for (const res of items) {
    const li = document.createElement("li");
    const card = document.createElement("div");
    card.className = "resource-card";

    const head = document.createElement("div");
    head.className = "resource-head";
    const name = document.createElement("span");
    name.className = "resource-title";
    if (isTamil) name.lang = "en";
    name.textContent = `${res.name}`;
    const badge = document.createElement("span");
    badge.className = `badge ${
      res.status === "available"
        ? "badge-open"
        : res.status === "low"
        ? "badge-high"
        : "badge-critical"
    }`;
    badge.textContent = `${translateEnum("resourceStatus", res.status).toUpperCase()} (${res.quantity} ${res.unit})`;
    head.append(name, badge);
    card.appendChild(head);

    const meta = document.createElement("p");
    meta.className = "panel-subtitle";
    const zName = translateZoneName(res.zone_id, zoneNames.get(res.zone_id) || res.zone_id);
    const labelSpan = document.createElement("span");
    if (isTamil) labelSpan.lang = "en";
    labelSpan.textContent = `${res.item_label}`;
    const chSpan = document.createElement("span");
    if (isTamil) chSpan.lang = "en";
    chSpan.textContent = `${res.contact_channel}`;
    meta.append(labelSpan, document.createTextNode(` · ${zName} · `), chSpan);
    card.appendChild(meta);

    if (canEdit) {
      const form = document.createElement("form");
      form.className = "quick-update";
      const qty = document.createElement("input");
      qty.type = "number";
      qty.inputMode = "numeric";
      qty.min = "0";
      qty.max = "100000";
      qty.value = String(res.quantity);
      qty.setAttribute("aria-label", t("resourceQtyAria", { name: res.name }));

      const sel = document.createElement("select");
      sel.setAttribute("aria-label", t("resourceStatusAria", { name: res.name }));
      for (const optVal of ["available", "low", "critical"]) {
        const opt = document.createElement("option");
        opt.value = optVal;
        opt.textContent = translateEnum("resourceStatus", optVal);
        if (res.status === optVal) opt.selected = true;
        sel.appendChild(opt);
      }

      const saveBtn = document.createElement("button");
      saveBtn.type = "submit";
      saveBtn.className = "btn btn-secondary btn-sm";
      saveBtn.textContent = t("updateBtn");
      appendSrContext(saveBtn, res.name);

      form.append(qty, sel, saveBtn);
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        saveBtn.disabled = true;
        try {
          await onUpdateResource(res.id, {
            quantity: Number(qty.value),
            status: sel.value,
          });
        } finally {
          saveBtn.disabled = false;
        }
      });
      card.appendChild(form);
    }

    li.appendChild(card);
    list.appendChild(li);
  }

  if (items.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = t("emptySupplies");
    container.appendChild(empty);
  } else {
    container.appendChild(list);
  }
}
