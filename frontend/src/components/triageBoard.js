// Role-aware First-30-Minutes triage queue with handshake transitions.

import { getLanguage, t, translateEnum, translateZoneName } from "../pages/i18n.js";

const TIER_GLYPHS = {
  critical: "[!]",
  high: "[▲]",
  moderate: "[•]",
  resolved: "[✓]",
};

const NEXT_ACTION = {
  reported: { status: "acknowledged", labelKey: "action_acknowledge" },
  acknowledged: { status: "assigned", labelKey: "action_assign" },
  assigned: { status: "en_route", labelKey: "action_en_route" },
  en_route: { status: "resolved", labelKey: "action_resolve" },
};

const ROLE_ACTOR_LABEL = {
  affected: "Affected Reporter",
  volunteer: "Volunteer Team (Demo)",
  rescue_team: "Rescue Squad (Demo)",
  resource_provider: "Resource Provider (Demo)",
};

function appendSrContext(btn, refCode) {
  const sr = document.createElement("span");
  sr.className = "visually-hidden";
  sr.textContent = ` ${t("forItemContext", { name: refCode })}`;
  btn.appendChild(sr);
}

export function renderTriageBoard(container, state, { onAdvanceStatus, onShowMatches }) {
  container.replaceChildren();
  const zoneNames = new Map(state.zones.map((z) => [z.id, z.name]));
  const isTamil = getLanguage() === "ta";

  const filtered = state.selectedZone
    ? state.requests.filter((r) => r.zone_id === state.selectedZone)
    : state.requests;

  if (filtered.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = t("emptyBeacons");
    container.appendChild(empty);
    return;
  }

  const list = document.createElement("ul");
  list.className = "triage-list";
  list.setAttribute("role", "list");

  for (const req of filtered) {
    const li = document.createElement("li");
    const card = document.createElement("article");
    const tier = req.triage?.tier || "moderate";
    card.className = `triage-card tier-${tier}`;

    // Top row
    const top = document.createElement("div");
    top.className = "triage-top";

    const badges = document.createElement("div");
    badges.className = "badge-row";

    const tierBadge = document.createElement("span");
    tierBadge.className = `badge badge-${tier}`;
    tierBadge.textContent = `${TIER_GLYPHS[tier] || "[•]"} ${translateEnum("tier", tier)} · ${req.triage.score}`;
    badges.appendChild(tierBadge);

    const statusBadge = document.createElement("span");
    statusBadge.className = "badge badge-neutral";
    statusBadge.textContent = translateEnum("status", req.status);
    badges.appendChild(statusBadge);

    const codeBadge = document.createElement("span");
    codeBadge.className = "meta-text";
    codeBadge.lang = "en";
    codeBadge.textContent = req.ref_code;
    badges.appendChild(codeBadge);

    if ((req.triage?.surge_count || 1) >= 2 && req.status !== "resolved") {
      const surgeBadge = document.createElement("span");
      surgeBadge.className = "badge badge-high";
      surgeBadge.textContent = `[⚡] ${t("surgeBadge", { count: req.triage.surge_count })}`;
      badges.appendChild(surgeBadge);
    }

    top.appendChild(badges);
    card.appendChild(top);

    // Summary (seeded sample descriptions are English)
    const summary = document.createElement("p");
    summary.className = "triage-summary";
    if (isTamil) summary.lang = "en";
    summary.textContent = req.summary;
    card.appendChild(summary);

    if (req.triage?.surge_peers?.length && req.status !== "resolved") {
      const surgeInfo = document.createElement("p");
      surgeInfo.className = "surge-note";
      surgeInfo.textContent = t("surgeNote", { peers: req.triage.surge_peers.join(", ") });
      card.appendChild(surgeInfo);
    }

    // Meta line
    const meta = document.createElement("div");
    meta.className = "triage-meta";
    const zoneText = translateZoneName(req.zone_id, zoneNames.get(req.zone_id) || req.zone_id);
    const suggestedRole = req.triage.suggested_role
      ? translateEnum("role", req.triage.suggested_role)
      : "";

    const zoneSpan = document.createElement("span");
    zoneSpan.textContent = `${t("metaZone")}: ${zoneText}`;
    const landmarkSpan = document.createElement("span");
    const lVal = document.createElement("span");
    if (isTamil) lVal.lang = "en";
    lVal.textContent = req.landmark;
    landmarkSpan.append(document.createTextNode(`${t("metaLandmark")}: `), lVal);
    const peopleSpan = document.createElement("span");
    peopleSpan.textContent = `${t("metaPeople")}: ${req.people_count}`;
    const roleSpan = document.createElement("span");
    roleSpan.textContent = `${t("metaSuggested")}: ${suggestedRole}`;
    meta.append(zoneSpan, landmarkSpan, peopleSpan, roleSpan);
    card.appendChild(meta);

    // Triage reason chips
    if (req.triage?.reasons?.length) {
      const reasons = document.createElement("div");
      reasons.className = "reason-list";
      if (isTamil) reasons.lang = "en";
      for (const r of req.triage.reasons) {
        const chip = document.createElement("span");
        chip.className = "reason-chip";
        chip.textContent = r;
        reasons.appendChild(chip);
      }
      card.appendChild(reasons);
    }

    // First-30-minutes escalation meter (for active requests)
    if (req.status !== "resolved") {
      const slaWrap = document.createElement("div");
      slaWrap.className = "sla-bar-wrap";
      const labelRow = document.createElement("div");
      labelRow.className = "sla-label";
      const elapsed = req.triage.elapsed_minutes;
      const left = req.triage.remaining_30m_window;
      const l1 = document.createElement("span");
      l1.textContent = t("elapsedMin", { min: elapsed });
      const l2 = document.createElement("span");
      l2.textContent = req.triage.sla_breached
        ? t("slaExceeded")
        : t("slaLeft", { min: left });
      labelRow.append(l1, l2);

      const meter = document.createElement("progress");
      meter.className = `sla-meter${left <= 10 ? " is-urgent" : ""}`;
      meter.max = 30;
      meter.value = Math.min(30, elapsed);
      meter.setAttribute("aria-label", t("slaProgressLabel", { elapsed }));
      slaWrap.append(labelRow, meter);
      card.appendChild(slaWrap);
    }

    // Actions with disambiguated accessible names (WCAG 2.5.3 Label in Name preserved)
    const actions = document.createElement("div");
    actions.className = "card-actions";

    const matchBtn = document.createElement("button");
    matchBtn.type = "button";
    matchBtn.className = "btn btn-secondary btn-sm";
    matchBtn.textContent = t("findMatches");
    appendSrContext(matchBtn, req.ref_code);
    matchBtn.addEventListener("click", () => onShowMatches(req));
    actions.appendChild(matchBtn);

    const next = NEXT_ACTION[req.status];
    if (next && state.role !== "affected") {
      const stepBtn = document.createElement("button");
      stepBtn.type = "button";
      stepBtn.className = "btn btn-primary btn-sm";
      stepBtn.textContent = t(next.labelKey);
      appendSrContext(stepBtn, req.ref_code);
      stepBtn.addEventListener("click", async () => {
        stepBtn.disabled = true;
        try {
          await onAdvanceStatus(req.id, {
            status: next.status,
            actor: ROLE_ACTOR_LABEL[state.role] || "Responder (Demo)",
            assigned_role: state.role,
            note: `${t(next.labelKey)} (${state.role.replace("_", " ")} view).`,
          });
        } finally {
          stepBtn.disabled = false;
        }
      });
      actions.appendChild(stepBtn);
    }
    card.appendChild(actions);

    // Handshake timeline
    if (req.timeline?.length) {
      const details = document.createElement("details");
      details.className = "timeline-details";
      const sum = document.createElement("summary");
      sum.textContent = t("timelineSummary", { count: req.timeline.length });
      details.appendChild(sum);

      const tList = document.createElement("ol");
      tList.className = "timeline-list";
      tList.setAttribute("role", "list");
      for (const evt of req.timeline) {
        const tLi = document.createElement("li");
        const timeStr = evt.at ? new Date(evt.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "";
        const noteSpan = document.createElement("span");
        if (isTamil) noteSpan.lang = "en";
        noteSpan.textContent = evt.note;
        tLi.append(
          document.createTextNode(`${timeStr} — ${translateEnum("status", evt.status)} (${evt.actor}): `),
          noteSpan
        );
        tList.appendChild(tLi);
      }
      details.appendChild(tList);
      card.appendChild(details);
    }

    li.appendChild(card);
    list.appendChild(li);
  }

  container.appendChild(list);
}
