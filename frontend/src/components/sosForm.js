// One-tap emergency preset beacon form with compact SMS fallback receipt.

import { getLanguage, t, translateEnum, translateZoneName } from "../pages/i18n.js";

const PRESET_IDS = ["rescue", "medical", "water", "shelter", "power", "road_blocked"];
const VULN_IDS = ["trapped", "injured", "elderly", "infant", "mobility", "chronic_illness"];

let selectedPreset = "rescue";

function makeRequiredLabel(htmlFor, text) {
  const label = document.createElement("label");
  label.htmlFor = htmlFor;
  const star = document.createElement("span");
  star.className = "required-mark";
  star.setAttribute("aria-hidden", "true");
  star.textContent = " *";
  label.append(document.createTextNode(text), star);
  return label;
}

export function renderSosForm(container, state, { onSubmitBeacon, lastReceipt }) {
  container.replaceChildren();

  const form = document.createElement("form");
  form.className = "form-stack";
  form.noValidate = true;

  // Quick presets
  const presetFieldset = document.createElement("fieldset");
  presetFieldset.className = "preset-fieldset";
  const presetLegend = document.createElement("legend");
  presetLegend.textContent = t("presetStep");
  presetFieldset.appendChild(presetLegend);

  const presetGrid = document.createElement("div");
  presetGrid.className = "preset-grid";
  const summaryInput = document.createElement("textarea");

  const presetButtons = PRESET_IDS.map((presetId) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "preset-btn";
    btn.textContent = t(`preset_${presetId}`);
    btn.setAttribute("aria-pressed", String(selectedPreset === presetId));
    btn.addEventListener("click", () => {
      selectedPreset = presetId;
      for (const b of presetButtons) {
        b.setAttribute("aria-pressed", String(b === btn));
      }
      if (!summaryInput.value.trim()) {
        summaryInput.value = t(`defaultSummary_${presetId}`);
      }
    });
    presetGrid.appendChild(btn);
    return btn;
  });
  presetFieldset.appendChild(presetGrid);
  form.appendChild(presetFieldset);

  // Zone & people count
  const row1 = document.createElement("div");
  row1.className = "form-row";

  const zoneField = document.createElement("div");
  zoneField.className = "field";
  const zoneLabel = makeRequiredLabel("sos-zone", t("sosZoneLabel"));
  const zoneSelect = document.createElement("select");
  zoneSelect.id = "sos-zone";
  zoneSelect.name = "zone_id";
  zoneSelect.required = true;
  for (const zone of state.zones) {
    const opt = document.createElement("option");
    opt.value = zone.id;
    opt.textContent = `${translateZoneName(zone.id, zone.name)} — ${zone.landmark}`;
    if (state.selectedZone === zone.id) opt.selected = true;
    zoneSelect.appendChild(opt);
  }
  zoneField.append(zoneLabel, zoneSelect);

  const countField = document.createElement("div");
  countField.className = "field";
  const countLabel = makeRequiredLabel("sos-people", t("sosPeopleLabel"));
  const countInput = document.createElement("input");
  countInput.type = "number";
  countInput.id = "sos-people";
  countInput.name = "people_count";
  countInput.inputMode = "numeric";
  countInput.min = "1";
  countInput.max = "500";
  countInput.value = "2";
  countInput.required = true;
  const countErr = document.createElement("span");
  countErr.id = "sos-people-err";
  countErr.className = "field-hint";
  countErr.hidden = true;
  countField.append(countLabel, countInput, countErr);
  row1.append(zoneField, countField);
  form.appendChild(row1);

  // Landmark
  const landmarkField = document.createElement("div");
  landmarkField.className = "field";
  const landmarkLabel = makeRequiredLabel("sos-landmark", t("sosLandmarkLabel"));
  const landmarkInput = document.createElement("input");
  landmarkInput.type = "text";
  landmarkInput.id = "sos-landmark";
  landmarkInput.name = "landmark";
  landmarkInput.maxLength = 120;
  landmarkInput.required = true;
  landmarkInput.placeholder = t("sosLandmarkPlaceholder");
  const landmarkErr = document.createElement("span");
  landmarkErr.id = "sos-landmark-err";
  landmarkErr.className = "field-hint";
  landmarkErr.hidden = true;
  landmarkField.append(landmarkLabel, landmarkInput, landmarkErr);
  form.appendChild(landmarkField);

  // Situation summary
  const summaryField = document.createElement("div");
  summaryField.className = "field";
  const summaryLabel = makeRequiredLabel("sos-summary", t("sosSummaryLabel"));
  summaryInput.id = "sos-summary";
  summaryInput.name = "summary";
  summaryInput.rows = 2;
  summaryInput.maxLength = 280;
  summaryInput.required = true;
  summaryInput.placeholder = t("sosSummaryPlaceholder");
  const summaryErr = document.createElement("span");
  summaryErr.id = "sos-summary-err";
  summaryErr.className = "field-hint";
  summaryErr.hidden = true;
  summaryField.append(summaryLabel, summaryInput, summaryErr);
  form.appendChild(summaryField);

  // Clear inline validation states as the user edits
  const clearFieldError = (input, errEl) => {
    input.removeAttribute("aria-invalid");
    input.removeAttribute("aria-describedby");
    errEl.textContent = "";
    errEl.hidden = true;
  };
  countInput.addEventListener("input", () => clearFieldError(countInput, countErr));
  landmarkInput.addEventListener("input", () => clearFieldError(landmarkInput, landmarkErr));
  summaryInput.addEventListener("input", () => clearFieldError(summaryInput, summaryErr));

  // Vulnerability checkboxes
  const vulnFieldset = document.createElement("fieldset");
  vulnFieldset.className = "vuln-fieldset";
  const vulnLegend = document.createElement("legend");
  vulnLegend.textContent = t("sosVulnLegend");
  vulnFieldset.appendChild(vulnLegend);
  const vulnGrid = document.createElement("div");
  vulnGrid.className = "vuln-grid";
  for (const id of VULN_IDS) {
    const label = document.createElement("label");
    label.className = "check-label";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.name = "vulnerabilities";
    checkbox.value = id;
    label.append(checkbox, document.createTextNode(t(`vuln_${id}`)));
    vulnGrid.appendChild(label);
  }
  vulnFieldset.appendChild(vulnGrid);
  form.appendChild(vulnFieldset);

  // Optional demo contact
  const contactField = document.createElement("div");
  contactField.className = "field";
  const contactLabel = document.createElement("label");
  contactLabel.htmlFor = "sos-contact";
  contactLabel.textContent = t("sosContactLabel");
  const contactInput = document.createElement("input");
  contactInput.type = "text";
  contactInput.id = "sos-contact";
  contactInput.name = "reporter_contact";
  contactInput.maxLength = 80;
  contactInput.placeholder = t("sosContactPlaceholder");
  contactField.append(contactLabel, contactInput);
  form.appendChild(contactField);

  const errorBox = document.createElement("div");
  errorBox.className = "field-error";
  errorBox.setAttribute("role", "alert");
  errorBox.hidden = true;
  form.appendChild(errorBox);

  const actions = document.createElement("div");
  actions.className = "form-actions";
  const submitBtn = document.createElement("button");
  submitBtn.type = "submit";
  submitBtn.className = "btn btn-urgent";
  submitBtn.textContent = t("sosSubmit");
  actions.appendChild(submitBtn);
  form.appendChild(actions);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    errorBox.hidden = true;
    errorBox.textContent = "";
    clearFieldError(countInput, countErr);
    clearFieldError(landmarkInput, landmarkErr);
    clearFieldError(summaryInput, summaryErr);

    const people = Number(countInput.value);
    const landmarkVal = landmarkInput.value.trim();
    const summaryVal = summaryInput.value.trim();
    let firstInvalid = null;

    if (!Number.isInteger(people) || people < 1 || people > 500) {
      countInput.setAttribute("aria-invalid", "true");
      countInput.setAttribute("aria-describedby", countErr.id);
      countErr.textContent = t("errPeople");
      countErr.hidden = false;
      firstInvalid = firstInvalid || countInput;
    }
    if (landmarkVal.length < 3) {
      landmarkInput.setAttribute("aria-invalid", "true");
      landmarkInput.setAttribute("aria-describedby", landmarkErr.id);
      landmarkErr.textContent = t("errLandmark");
      landmarkErr.hidden = false;
      firstInvalid = firstInvalid || landmarkInput;
    }
    if (summaryVal.length < 5) {
      summaryInput.setAttribute("aria-invalid", "true");
      summaryInput.setAttribute("aria-describedby", summaryErr.id);
      summaryErr.textContent = t("errSummary");
      summaryErr.hidden = false;
      firstInvalid = firstInvalid || summaryInput;
    }

    if (firstInvalid) {
      firstInvalid.focus();
      return;
    }

    const vulns = Array.from(form.querySelectorAll('input[name="vulnerabilities"]:checked')).map(
      (el) => el.value
    );
    const payload = {
      need_type: selectedPreset,
      zone_id: zoneSelect.value,
      people_count: people,
      landmark: landmarkVal,
      summary: summaryVal,
      vulnerabilities: vulns,
      reporter_contact: contactInput.value.trim(),
    };

    submitBtn.disabled = true;
    submitBtn.textContent = t("sosSending");
    try {
      await onSubmitBeacon(payload);
    } catch (err) {
      errorBox.textContent = err.message || "Could not send beacon.";
      errorBox.hidden = false;
      submitBtn.disabled = false;
      submitBtn.textContent = t("sosSubmit");
    }
  });

  container.appendChild(form);

  if (lastReceipt) {
    container.appendChild(buildReceiptCard(lastReceipt));
  }
}

function buildReceiptCard(receipt) {
  const { request, matches, queuedOffline } = receipt;
  const card = document.createElement("div");
  card.className = `receipt-card${queuedOffline ? " is-queued" : ""}`;

  const title = document.createElement("strong");
  if (queuedOffline) {
    title.textContent = t("receiptQueued", { code: request.ref_code });
  } else {
    title.textContent = t("receiptLogged", {
      code: request.ref_code,
      tier: translateEnum("tier", request.triage.tier),
      score: request.triage.score,
    });
  }
  card.appendChild(title);

  const note = document.createElement("p");
  note.id = "sms-fallback-hint";
  note.className = "field-hint";
  note.textContent = t("smsHint");
  card.appendChild(note);

  const smsBox = document.createElement("div");
  smsBox.className = "sms-box";
  smsBox.lang = "en";
  smsBox.setAttribute("aria-describedby", "sms-fallback-hint");
  smsBox.textContent = request.sms_compact;
  card.appendChild(smsBox);

  const copyBtn = document.createElement("button");
  copyBtn.type = "button";
  copyBtn.className = "btn btn-secondary btn-sm";
  copyBtn.textContent = t("copySms");
  copyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(request.sms_compact);
      copyBtn.textContent = t("copied");
    } catch {
      copyBtn.textContent = t("copyManual");
    }
  });
  card.appendChild(copyBtn);

  const topShelter = matches?.shelters?.[0];
  if (topShelter) {
    const shelterInfo = document.createElement("p");
    shelterInfo.className = "triage-summary";
    if (getLanguage() === "ta") shelterInfo.lang = "en";
    shelterInfo.textContent = t("nearestShelter", {
      name: topShelter.name,
      beds: topShelter.free_beds,
      notes: topShelter.match_notes.join(" · "),
    });
    card.appendChild(shelterInfo);
  }

  return card;
}
