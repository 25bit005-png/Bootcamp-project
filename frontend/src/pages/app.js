// Main page controller for Sahayam: Disaster Help Network.

import {
  createHazard,
  fetchMatches,
  fetchSnapshot,
  lookupBeaconByCode,
  markBeaconSafe,
  submitBeacon,
  updateBeaconStatus,
  updateResource,
  updateShelter,
} from "./api.js";
import { getLanguage, setLanguage, t, translateEnum, translateZoneName } from "./i18n.js";
import {
  clearOutbox,
  enqueueBeacon,
  getOutbox,
  loadSnapshotCache,
  removeQueuedBeacon,
  saveSnapshotCache,
} from "./offlineStore.js";
import { renderResourcesPanel } from "../components/resourcesPanel.js";
import { renderSosForm } from "../components/sosForm.js";
import { renderTriageBoard } from "../components/triageBoard.js";
import { renderZoneMap } from "../components/zoneMap.js";

const state = {
  role: "affected",
  selectedZone: null,
  storageMode: "sample",
  lastUpdatedStamp: "",
  isOfflineSnapshot: false,
  zones: [],
  shelters: [],
  resources: [],
  hazards: [],
  requests: [],
  metrics: {},
  lastReceipt: null,
  trackedBeacon: null,
};

const statusNotice = document.getElementById("status-message");
const alertAnnouncer = document.getElementById("alert-announcer");
const langSwitch = document.getElementById("lang-switch");
const langButtons = Array.from(document.querySelectorAll(".lang-btn"));
const roleNav = document.getElementById("role-nav");
const metricsStrip = document.getElementById("metrics-strip");
const slaSummaryBar = document.getElementById("sla-summary-bar");
const workspaceSide = document.getElementById("workspace-side");
const trackSection = document.getElementById("track-section");
const trackForm = document.getElementById("track-form");
const trackCodeInput = document.getElementById("track-code-input");
const trackError = document.getElementById("track-error");
const trackResult = document.getElementById("track-result");
const connectivityBadge = document.getElementById("connectivity-badge");
const storageBadge = document.getElementById("storage-badge");
const lastUpdated = document.getElementById("last-updated");
const installBtn = document.getElementById("install-btn");
const refreshBtn = document.getElementById("refresh-btn");
const outboxPanel = document.getElementById("outbox-panel");
const outboxCount = document.getElementById("outbox-count");
const outboxList = document.getElementById("outbox-list");
const syncOutboxBtn = document.getElementById("sync-outbox-btn");
const clearOutboxBtn = document.getElementById("clear-outbox-btn");
const roleTabs = Array.from(document.querySelectorAll(".role-tab"));

let deferredInstallPrompt = null;
let isSyncingOutbox = false;
const roleHeading = document.getElementById("role-heading");
const roleDescription = document.getElementById("role-description");
const zoneFilterLabel = document.getElementById("zone-filter-label");
const clearZoneBtn = document.getElementById("clear-zone-btn");
const sosSection = document.getElementById("sos-section");
const sosRoot = document.getElementById("sos-root");
const triageRoot = document.getElementById("triage-root");
const mapRoot = document.getElementById("map-root");
const resourcesRoot = document.getElementById("resources-root");
const matchDialog = document.getElementById("match-dialog");
const matchDialogBody = document.getElementById("match-dialog-body");
const openHazardBtn = document.getElementById("open-hazard-btn");
const hazardDialog = document.getElementById("hazard-dialog");
const hazardForm = document.getElementById("hazard-form");
const hazardZoneSelect = document.getElementById("hazard-zone");
const hazardToZoneSelect = document.getElementById("hazard-to-zone");
const hazardError = document.getElementById("hazard-error");

function showNotice(message, isError = false) {
  statusNotice.textContent = message;
  statusNotice.classList.toggle("is-error", isError);
  statusNotice.hidden = false;
  if (isError && alertAnnouncer) {
    alertAnnouncer.textContent = "";
    setTimeout(() => {
      alertAnnouncer.textContent = message;
    }, 30);
  }
}

function applyStaticTranslations() {
  document.documentElement.lang = getLanguage();
  document.title = t("pageTitle");
  langSwitch.setAttribute("aria-label", t("langGroupLabel"));
  roleNav.setAttribute("aria-label", t("roleNavLabel"));
  outboxPanel.setAttribute("aria-label", t("outboxAriaLabel"));
  metricsStrip?.setAttribute("aria-label", t("metricsAriaLabel"));
  slaSummaryBar?.setAttribute("aria-label", t("slaSummaryLabel"));
  workspaceSide?.setAttribute("aria-label", t("sideAriaLabel"));

  for (const el of document.querySelectorAll("[data-i18n]")) {
    el.textContent = t(el.dataset.i18n);
  }
  const hazardDesc = document.getElementById("hazard-description");
  if (hazardDesc) {
    hazardDesc.placeholder = t("hazardDescPlaceholder");
  }
  if (trackCodeInput) {
    trackCodeInput.placeholder = t("trackPlaceholder");
  }
  trackCodeInput.addEventListener("input", () => {
  trackCodeInput.removeAttribute("aria-invalid");
  trackError.hidden = true;
});

trackForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  trackError.hidden = true;
  trackCodeInput.removeAttribute("aria-invalid");
  const code = trackCodeInput.value.trim().toUpperCase().replace(/\s+/g, "");
  if (!/^SHY-\d{4,5}$/.test(code)) {
    trackCodeInput.setAttribute("aria-invalid", "true");
    trackError.textContent = t("trackErrFormat");
    trackError.hidden = false;
    trackCodeInput.focus();
    return;
  }
  try {
    const res = await lookupBeaconByCode(code);
    state.trackedBeacon = res.beacon;
    renderTrackedBeacon(res.beacon);
  } catch (err) {
    state.trackedBeacon = null;
    trackResult.replaceChildren();
    trackError.textContent = err.message || t("trackErrFormat");
    trackError.hidden = false;
    trackCodeInput.focus();
  }
});

for (const btn of langButtons) {
    btn.setAttribute("aria-pressed", String(btn.dataset.lang === getLanguage()));
  }
}

function updateMetrics() {
  document.getElementById("metric-active").textContent = String(state.metrics.active_requests ?? "--");
  document.getElementById("metric-unack").textContent = t("metricUnack", {
    count: state.metrics.unacknowledged_requests ?? "--",
  });
  document.getElementById("metric-critical").textContent = String(state.metrics.critical_requests ?? "--");
  document.getElementById("metric-shelters").textContent = String(state.metrics.open_shelters ?? "--");
  document.getElementById("metric-beds").textContent = t("metricBeds", {
    count: state.metrics.total_free_beds ?? "--",
  });
  document.getElementById("metric-hazards").textContent = String(state.metrics.active_hazards ?? "--");
  document.getElementById("metric-low-supplies").textContent = t("metricLowSupplies", {
    count: state.metrics.low_supply_depots ?? "--",
  });

  const avgAck = state.metrics.avg_ack_minutes;
  document.getElementById("sla-avg-ack").textContent =
    avgAck !== null && avgAck !== undefined ? t("slaMinutesUnit", { min: avgAck }) : "--";
  document.getElementById("sla-responded-note").textContent =
    (state.metrics.responded_count ?? 0) > 0
      ? t("slaRespondedCount", { count: state.metrics.responded_count })
      : t("slaNoResponses");

  const pct30 = state.metrics.pct_within_30m;
  document.getElementById("sla-within-30").textContent =
    pct30 !== null && pct30 !== undefined ? t("slaPercentUnit", { pct: pct30 }) : "--";

  document.getElementById("sla-people-safe").textContent = String(state.metrics.people_safe ?? 0);
  document.getElementById("sla-safe-checkins").textContent = t("slaSelfCheckins", {
    count: state.metrics.safe_checkins ?? 0,
  });
}

function renderTrackedBeacon(beacon) {
  trackResult.replaceChildren();
  if (!beacon) return;

  const isTamil = getLanguage() === "ta";
  const card = document.createElement("div");
  const isResolved = beacon.status === "resolved";
  card.className = `track-result-card${isResolved ? " is-safe" : ""}`;

  const top = document.createElement("div");
  top.className = "badge-row";
  const code = document.createElement("strong");
  code.lang = "en";
  code.textContent = beacon.ref_code;
  const statusBadge = document.createElement("span");
  statusBadge.className = `badge ${isResolved ? "badge-open" : "badge-moderate"}`;
  statusBadge.textContent = translateEnum("status", beacon.status);
  const needBadge = document.createElement("span");
  needBadge.className = "badge badge-neutral";
  needBadge.textContent = translateEnum("preset", beacon.need_type);
  top.append(code, statusBadge, needBadge);
  card.appendChild(top);

  const meta = document.createElement("p");
  meta.className = "panel-subtitle";
  const zName = translateZoneName(beacon.zone_id, beacon.zone_name);
  const lm = document.createElement("span");
  if (isTamil) lm.lang = "en";
  lm.textContent = beacon.landmark;
  meta.append(
    document.createTextNode(`${t("metaZone")}: ${zName} · ${t("metaPeople")}: ${beacon.people_count} · ${t("metaLandmark")}: `),
    lm
  );
  card.appendChild(meta);

  if (!isResolved && beacon.triage) {
    const slaWrap = document.createElement("div");
    slaWrap.className = "sla-bar-wrap";
    const row = document.createElement("div");
    row.className = "sla-label";
    const l1 = document.createElement("span");
    l1.textContent = t("elapsedMin", { min: beacon.triage.elapsed_minutes });
    const l2 = document.createElement("span");
    l2.textContent = beacon.triage.sla_breached
      ? t("slaExceeded")
      : t("slaLeft", { min: beacon.triage.remaining_30m_window });
    row.append(l1, l2);
    const meter = document.createElement("progress");
    meter.className = `sla-meter${beacon.triage.remaining_30m_window <= 10 ? " is-urgent" : ""}`;
    meter.max = 30;
    meter.value = Math.min(30, beacon.triage.elapsed_minutes);
    meter.setAttribute("aria-label", t("slaProgressLabel", { elapsed: beacon.triage.elapsed_minutes }));
    slaWrap.append(row, meter);
    card.appendChild(slaWrap);
  }

  if (beacon.top_shelter && !isResolved) {
    const sh = beacon.top_shelter;
    const shP = document.createElement("p");
    shP.className = "triage-summary";
    if (isTamil) shP.lang = "en";
    shP.textContent = t("nearestShelter", {
      name: sh.name,
      beds: sh.free_beds,
      notes: (sh.match_notes || []).join(" · "),
    });
    card.appendChild(shP);
  }

  if (beacon.timeline?.length) {
    const ol = document.createElement("ol");
    ol.className = "timeline-list";
    ol.setAttribute("role", "list");
    for (const evt of beacon.timeline) {
      const li = document.createElement("li");
      const timeStr = evt.at ? new Date(evt.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "";
      const noteSpan = document.createElement("span");
      if (isTamil) noteSpan.lang = "en";
      noteSpan.textContent = evt.note;
      li.append(
        document.createTextNode(`${timeStr} — ${translateEnum("status", evt.status)}: `),
        noteSpan
      );
      ol.appendChild(li);
    }
    card.appendChild(ol);
  }

  if (isResolved) {
    const doneNote = document.createElement("p");
    doneNote.className = "triage-summary";
    doneNote.textContent = beacon.safe_confirmed
      ? t("trackSafeConfirmed")
      : t("trackAlreadyResolved");
    card.appendChild(doneNote);
  } else {
    const safeBtn = document.createElement("button");
    safeBtn.type = "button";
    safeBtn.className = "btn btn-primary btn-sm";
    safeBtn.textContent = t("trackMarkSafe");
    safeBtn.addEventListener("click", async () => {
      safeBtn.disabled = true;
      try {
        const res = await markBeaconSafe(beacon.ref_code);
        state.trackedBeacon = res.beacon;
        showNotice(
          res.already_resolved
            ? t("noticeSafeAlready", { code: beacon.ref_code })
            : t("noticeSafeConfirmed", { code: beacon.ref_code })
        );
        await loadSnapshot();
      } catch (err) {
        showNotice(err.message || "Could not update beacon.", true);
        safeBtn.disabled = false;
      }
    });
    card.appendChild(safeBtn);
  }

  trackResult.appendChild(card);
}

function populateHazardZones() {
  hazardZoneSelect.replaceChildren();
  hazardToZoneSelect.replaceChildren();

  const noneOpt = document.createElement("option");
  noneOpt.value = "";
  noneOpt.textContent = t("hazardZoneWide");
  hazardToZoneSelect.appendChild(noneOpt);

  for (const zone of state.zones) {
    const label = translateZoneName(zone.id, zone.name);
    const o1 = document.createElement("option");
    o1.value = zone.id;
    o1.textContent = label;
    hazardZoneSelect.appendChild(o1);

    const o2 = document.createElement("option");
    o2.value = zone.id;
    o2.textContent = label;
    hazardToZoneSelect.appendChild(o2);
  }
}

function updateConnectivityBadge(isOfflineSnapshot = false) {
  state.isOfflineSnapshot = isOfflineSnapshot;
  const online = navigator.onLine && !isOfflineSnapshot;
  connectivityBadge.textContent = online ? t("online") : t("offlineMode");
  connectivityBadge.classList.toggle("chip-online", online);
  connectivityBadge.classList.toggle("chip-offline", !online);
}

function renderOutbox() {
  const queue = getOutbox();
  outboxCount.textContent = t("outboxPending", { count: queue.length });
  outboxPanel.hidden = queue.length === 0;
  outboxList.replaceChildren();

  for (const item of queue) {
    const li = document.createElement("li");
    const card = document.createElement("div");
    card.className = "resource-card";

    const head = document.createElement("div");
    head.className = "resource-head";
    const title = document.createElement("strong");
    title.className = "resource-title";
    title.textContent = `${item.local_ref} — ${translateEnum("preset", item.payload.need_type)} (${translateZoneName(item.payload.zone_id)})`;
    const stamp = document.createElement("span");
    stamp.className = "meta-text";
    stamp.textContent = new Date(item.queued_at).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });
    head.append(title, stamp);

    const sms = document.createElement("div");
    sms.className = "sms-box";
    sms.lang = "en";
    sms.textContent = item.sms_compact;

    card.append(head, sms);
    li.appendChild(card);
    outboxList.appendChild(li);
  }
}

async function flushOutbox() {
  if (isSyncingOutbox || !navigator.onLine) {
    return;
  }
  const queue = getOutbox();
  if (queue.length === 0) {
    renderOutbox();
    return;
  }

  isSyncingOutbox = true;
  syncOutboxBtn.disabled = true;
  let synced = 0;

  try {
    for (const item of [...queue].reverse()) {
      try {
        const result = await submitBeacon(item.payload);
        removeQueuedBeacon(item.local_id);
        state.lastReceipt = result;
        synced += 1;
      } catch {
        break;
      }
    }
    renderOutbox();
    if (synced > 0) {
      showNotice(t("noticeSynced", { count: synced }));
      await loadSnapshot();
    }
  } finally {
    isSyncingOutbox = false;
    syncOutboxBtn.disabled = false;
  }
}

function renderAll() {
  applyStaticTranslations();
  roleHeading.textContent = t(`roleHeading_${state.role}`);
  roleDescription.textContent = t(`roleDesc_${state.role}`);
  for (const btn of roleTabs) {
    btn.setAttribute("aria-pressed", String(btn.dataset.role === state.role));
  }

  storageBadge.textContent =
    state.storageMode === "firestore" ? t("storageFirestore") : t("storageSample");

  updateConnectivityBadge(state.isOfflineSnapshot);
  if (state.lastUpdatedStamp) {
    lastUpdated.textContent = state.isOfflineSnapshot
      ? t("cachedAt", { time: state.lastUpdatedStamp })
      : t("updatedAt", { time: state.lastUpdatedStamp });
  } else {
    lastUpdated.textContent = t("syncing");
  }

  sosSection.hidden = state.role !== "affected";
  trackSection.hidden = state.role !== "affected";
  if (state.role === "affected") {
    renderTrackedBeacon(state.trackedBeacon);
  }

  if (state.selectedZone) {
    const zone = state.zones.find((z) => z.id === state.selectedZone);
    zoneFilterLabel.textContent = t("filteredZone", {
      zone: translateZoneName(state.selectedZone, zone?.name || state.selectedZone),
    });
    clearZoneBtn.hidden = false;
  } else {
    zoneFilterLabel.textContent = t("showingAllZones");
    clearZoneBtn.hidden = true;
  }

  updateMetrics();
  renderOutbox();

  if (state.role === "affected") {
    renderSosForm(sosRoot, state, {
      lastReceipt: state.lastReceipt,
      onSubmitBeacon: async (payload) => {
        if (!navigator.onLine) {
          const queued = enqueueBeacon(payload);
          state.lastReceipt = {
            queuedOffline: true,
            request: { ref_code: queued.local_ref, sms_compact: queued.sms_compact },
            matches: null,
          };
          renderOutbox();
          showNotice(t("noticeQueuedOffline", { code: queued.local_ref }));
          renderAll();
          return;
        }
        try {
          const result = await submitBeacon(payload);
          state.lastReceipt = result;
          trackCodeInput.value = result.request.ref_code;
          showNotice(
            t("noticeBeaconLogged", {
              code: result.request.ref_code,
              score: result.request.triage.score,
            })
          );
          await loadSnapshot();
        } catch (err) {
          const isNetworkFailure = err instanceof TypeError;
          if (!isNetworkFailure) {
            throw err;
          }
          const queued = enqueueBeacon(payload);
          state.lastReceipt = {
            queuedOffline: true,
            request: { ref_code: queued.local_ref, sms_compact: queued.sms_compact },
            matches: null,
          };
          updateConnectivityBadge(true);
          renderOutbox();
          showNotice(t("noticeDroppedOffline", { code: queued.local_ref }));
          renderAll();
        }
      },
    });
  }

  renderTriageBoard(triageRoot, state, {
    onAdvanceStatus: async (reqId, payload) => {
      try {
        await updateBeaconStatus(reqId, payload);
        showNotice(t("noticeStatusUpdated", { status: translateEnum("status", payload.status) }));
        await loadSnapshot();
      } catch (err) {
        showNotice(err.message || "Could not update status.", true);
      }
    },
    onShowMatches: async (req) => {
      matchDialogBody.replaceChildren();
      const loading = document.createElement("p");
      loading.textContent = t("calculatingMatches");
      matchDialogBody.appendChild(loading);
      matchDialog.showModal();

      try {
        const data = await fetchMatches(req.id);
        renderMatchResults(matchDialogBody, req, data);
      } catch (err) {
        matchDialogBody.replaceChildren();
        const errP = document.createElement("p");
        errP.className = "field-error";
        errP.textContent = err.message || "Could not load matches.";
        matchDialogBody.appendChild(errP);
      }
    },
  });

  renderZoneMap(mapRoot, state, {
    onSelectZone: (zoneId) => {
      state.selectedZone = zoneId;
      renderAll();
    },
  });

  renderResourcesPanel(resourcesRoot, state, {
    onUpdateShelter: async (shelterId, payload) => {
      try {
        await updateShelter(shelterId, payload);
        showNotice(t("noticeShelterUpdated"));
        await loadSnapshot();
      } catch (err) {
        showNotice(err.message || "Shelter update failed.", true);
      }
    },
    onUpdateResource: async (resourceId, payload) => {
      try {
        await updateResource(resourceId, payload);
        showNotice(t("noticeResourceUpdated"));
        await loadSnapshot();
      } catch (err) {
        showNotice(err.message || "Resource update failed.", true);
      }
    },
  });
}

function renderMatchResults(container, req, data) {
  container.replaceChildren();

  const intro = document.createElement("p");
  intro.className = "panel-subtitle";
  intro.textContent = t("matchIntro", {
    code: req.ref_code,
    zone: translateZoneName(req.zone_id, data.origin_zone),
    need: translateEnum("preset", req.need_type),
    people: req.people_count,
  });
  container.appendChild(intro);

  const shelterHeading = document.createElement("h3");
  shelterHeading.className = "match-group-title";
  shelterHeading.textContent = t("rankedShelters");
  container.appendChild(shelterHeading);

  if (data.shelters.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = t("noSheltersMatch");
    container.appendChild(empty);
  } else {
    const ul = document.createElement("ul");
    ul.className = "sub-list";
    ul.setAttribute("role", "list");
    for (const sh of data.shelters) {
      const li = document.createElement("li");
      const card = document.createElement("div");
      card.className = "resource-card";
      const title = document.createElement("strong");
      if (getLanguage() === "ta") title.lang = "en";
      title.textContent = `${sh.name} — ${t("openSpacesLabel", { count: sh.free_beds })}`;
      const route = document.createElement("p");
      route.className = "panel-subtitle";
      if (getLanguage() === "ta") route.lang = "en";
      route.textContent = `${t("routeLabel")}: ${sh.path.join(" → ")} · ${sh.match_notes.join(" · ")}`;
      card.append(title, route);
      li.appendChild(card);
      ul.appendChild(li);
    }
    container.appendChild(ul);
  }

  const resHeading = document.createElement("h3");
  resHeading.className = "match-group-title";
  resHeading.textContent = t("matchingSupplies");
  container.appendChild(resHeading);

  if (data.resources.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = t("noSuppliesMatch");
    container.appendChild(empty);
  } else {
    const ul = document.createElement("ul");
    ul.className = "sub-list";
    ul.setAttribute("role", "list");
    for (const res of data.resources) {
      const li = document.createElement("li");
      const card = document.createElement("div");
      card.className = "resource-card";
      const title = document.createElement("strong");
      if (getLanguage() === "ta") title.lang = "en";
      title.textContent = `${res.name} (${res.quantity} ${res.unit} — ${translateEnum("resourceStatus", res.status)})`;
      const desc = document.createElement("p");
      desc.className = "panel-subtitle";
      if (getLanguage() === "ta") desc.lang = "en";
      const caution = res.hazard_detour ? ` · ${t("routeCaution")}` : "";
      desc.textContent = `${res.item_label} · ${translateZoneName(res.zone_id, res.zone_name)} · ${res.contact_channel}${caution}`;
      card.append(title, desc);
      li.appendChild(card);
      ul.appendChild(li);
    }
    container.appendChild(ul);
  }
}

function applySnapshot(data, stamp, isOfflineSnapshot = false) {
  state.storageMode = data.storage_mode;
  state.zones = data.zones;
  state.shelters = data.shelters;
  state.resources = data.resources;
  state.hazards = data.hazards;
  state.requests = data.requests;
  state.metrics = data.metrics;
  state.lastUpdatedStamp = stamp;
  state.isOfflineSnapshot = isOfflineSnapshot;
  populateHazardZones();
  renderAll();
}

async function loadSnapshot() {
  try {
    const data = await fetchSnapshot();
    saveSnapshotCache(data);
    const stamp = new Date(data.generated_at).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
    applySnapshot(data, stamp, false);
  } catch (err) {
    const cached = loadSnapshotCache();
    if (cached?.data) {
      const savedStamp = new Date(cached.saved_at).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      });
      applySnapshot(cached.data, savedStamp, true);
      showNotice(t("noticeOfflineView", { time: savedStamp }));
      return;
    }
    updateConnectivityBadge(true);
    renderOutbox();
    showNotice(t("noticeNoCache", { error: err.message }), true);
  }
}

function registerServiceWorker() {
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {
        // Keep app functional even if service worker registration is blocked (e.g., private mode)
      });
    });
  }
}

// Event wiring
trackCodeInput.addEventListener("input", () => {
  trackCodeInput.removeAttribute("aria-invalid");
  trackError.hidden = true;
});

trackForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  trackError.hidden = true;
  trackCodeInput.removeAttribute("aria-invalid");
  const code = trackCodeInput.value.trim().toUpperCase().replace(/\s+/g, "");
  if (!/^SHY-\d{4,5}$/.test(code)) {
    trackCodeInput.setAttribute("aria-invalid", "true");
    trackError.textContent = t("trackErrFormat");
    trackError.hidden = false;
    trackCodeInput.focus();
    return;
  }
  try {
    const res = await lookupBeaconByCode(code);
    state.trackedBeacon = res.beacon;
    renderTrackedBeacon(res.beacon);
  } catch (err) {
    state.trackedBeacon = null;
    trackResult.replaceChildren();
    trackError.textContent = err.message || t("trackErrFormat");
    trackError.hidden = false;
    trackCodeInput.focus();
  }
});

for (const btn of langButtons) {
  btn.addEventListener("click", () => {
    setLanguage(btn.dataset.lang);
    populateHazardZones();
    renderAll();
  });
}

for (const btn of roleTabs) {
  btn.addEventListener("click", () => {
    state.role = btn.dataset.role;
    renderAll();
  });
}

refreshBtn.addEventListener("click", () => {
  loadSnapshot();
  flushOutbox();
});

syncOutboxBtn.addEventListener("click", () => {
  flushOutbox();
});

clearOutboxBtn.addEventListener("click", () => {
  clearOutbox();
  renderOutbox();
  showNotice(t("noticeOutboxCleared"));
});

window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  deferredInstallPrompt = event;
  installBtn.hidden = false;
});

installBtn.addEventListener("click", async () => {
  if (!deferredInstallPrompt) return;
  deferredInstallPrompt.prompt();
  await deferredInstallPrompt.userChoice;
  deferredInstallPrompt = null;
  installBtn.hidden = true;
});

window.addEventListener("appinstalled", () => {
  deferredInstallPrompt = null;
  installBtn.hidden = true;
  showNotice(t("noticeInstalled"));
});

window.addEventListener("online", () => {
  updateConnectivityBadge(false);
  flushOutbox();
  loadSnapshot();
});

window.addEventListener("offline", () => {
  updateConnectivityBadge(true);
  showNotice(t("noticeOfflineEvent"));
});

clearZoneBtn.addEventListener("click", () => {
  state.selectedZone = null;
  renderAll();
});

openHazardBtn.addEventListener("click", () => {
  hazardError.hidden = true;
  hazardForm.reset();
  hazardDialog.showModal();
});

const hazardDescInput = document.getElementById("hazard-description");
hazardDescInput.addEventListener("input", () => {
  hazardDescInput.removeAttribute("aria-invalid");
  hazardError.hidden = true;
});

hazardForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  hazardError.hidden = true;
  hazardDescInput.removeAttribute("aria-invalid");

  const descVal = hazardDescInput.value.trim();
  if (descVal.length < 5) {
    hazardDescInput.setAttribute("aria-invalid", "true");
    hazardError.textContent = t("errHazardDesc");
    hazardError.hidden = false;
    hazardDescInput.focus();
    return;
  }

  const payload = {
    zone_id: hazardZoneSelect.value,
    to_zone_id: hazardToZoneSelect.value || null,
    hazard_type: document.getElementById("hazard-type").value,
    severity: document.getElementById("hazard-severity").value,
    description: descVal,
  };

  try {
    await createHazard(payload);
    hazardDialog.close();
    showNotice(t("noticeHazardPublished"));
    await loadSnapshot();
  } catch (err) {
    hazardError.textContent = err.message || "Could not publish hazard warning.";
    hazardError.hidden = false;
    hazardDescInput.focus();
  }
});

registerServiceWorker();
applyStaticTranslations();
updateConnectivityBadge(false);
renderOutbox();
loadSnapshot().then(() => flushOutbox());
