// Offline-safe schematic SVG zone map for Coimbatore (sample demo data).

import { getLanguage, t, translateEnum, translateZoneName } from "../pages/i18n.js";

const SVG_NS = "http://www.w3.org/2000/svg";

function svgEl(tag, attrs = {}, textContent = null) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    node.setAttribute(k, String(v));
  }
  if (textContent !== null) {
    node.textContent = textContent;
  }
  return node;
}

export function renderZoneMap(container, state, { onSelectZone }) {
  container.replaceChildren();
  const wrapper = document.createElement("div");
  wrapper.className = "zone-map-wrap";

  const { zones, shelters, requests, hazards, selectedZone } = state;
  const zoneById = new Map(zones.map((z) => [z.id, z]));

  const svg = svgEl("svg", {
    viewBox: "0 0 640 420",
    class: "zone-map-svg",
    role: "group",
    "aria-label": t("mapAriaLabel"),
  });

  // Decorative background grid hidden from assistive technologies
  const gridLayer = svgEl("g", { "aria-hidden": "true" });
  gridLayer.appendChild(svgEl("rect", { width: 640, height: 420, fill: "#edf2ee" }));
  for (let x = 80; x < 640; x += 80) {
    gridLayer.appendChild(svgEl("line", { x1: x, y1: 0, x2: x, y2: 420, stroke: "#dde5de", "stroke-width": 1 }));
  }
  for (let y = 70; y < 420; y += 70) {
    gridLayer.appendChild(svgEl("line", { x1: 0, y1: y, x2: 640, y2: y, stroke: "#dde5de", "stroke-width": 1 }));
  }
  svg.appendChild(gridLayer);

  // Corridor edges between adjacent zones (decorative geometry; text alerts below convey details)
  const edgesLayer = svgEl("g", { "aria-hidden": "true" });
  const highHazardEdges = new Set();
  const modHazardEdges = new Set();
  for (const h of hazards) {
    if (!h.to_zone_id) continue;
    const key = [h.zone_id, h.to_zone_id].sort().join("::");
    if (h.severity === "high") highHazardEdges.add(key);
    else modHazardEdges.add(key);
  }

  const drawnEdges = new Set();
  for (const zone of zones) {
    for (const neighborId of zone.neighbors || []) {
      const target = zoneById.get(neighborId);
      if (!target) continue;
      const edgeKey = [zone.id, neighborId].sort().join("::");
      if (drawnEdges.has(edgeKey)) continue;
      drawnEdges.add(edgeKey);

      const isHighHazard = highHazardEdges.has(edgeKey);
      const isModHazard = modHazardEdges.has(edgeKey);
      const stroke = isHighHazard ? "#a31c2c" : isModHazard ? "#92400e" : "#8aa0a3";
      const dash = isHighHazard ? "8 5" : isModHazard ? "4 4" : "none";

      edgesLayer.appendChild(
        svgEl("line", {
          x1: zone.map_x,
          y1: zone.map_y,
          x2: target.map_x,
          y2: target.map_y,
          stroke,
          "stroke-width": isHighHazard ? 4 : 3,
          "stroke-dasharray": dash,
        })
      );

      if (isHighHazard || isModHazard) {
        const mx = (zone.map_x + target.map_x) / 2;
        const my = (zone.map_y + target.map_y) / 2;
        edgesLayer.appendChild(
          svgEl("polygon", {
            points: `${mx},${my - 10} ${mx + 10},${my + 8} ${mx - 10},${my + 8}`,
            fill: isHighHazard ? "#a31c2c" : "#92400e",
            stroke: "#ffffff",
            "stroke-width": 1.5,
          })
        );
        edgesLayer.appendChild(
          svgEl(
            "text",
            {
              x: mx,
              y: my + 5,
              "text-anchor": "middle",
              fill: "#ffffff",
              "font-size": 11,
              "font-weight": 700,
            },
            "!"
          )
        );
      }
    }
  }
  svg.appendChild(edgesLayer);

  // Active beacon counts per zone
  const activeCounts = new Map();
  const criticalZones = new Set();
  for (const req of requests) {
    if (req.status === "resolved") continue;
    activeCounts.set(req.zone_id, (activeCounts.get(req.zone_id) || 0) + 1);
    if (req.triage?.tier === "critical") criticalZones.add(req.zone_id);
  }

  // Shelter pins (decorative squares; full shelter list appears in Shelters & Supplies panel)
  const shelterLayer = svgEl("g", { "aria-hidden": "true" });
  for (const shelter of shelters) {
    const color =
      shelter.status === "open"
        ? "#166534"
        : shelter.status === "limited"
        ? "#92400e"
        : "#a31c2c";
    shelterLayer.appendChild(
      svgEl("rect", {
        x: shelter.map_x - 6,
        y: shelter.map_y - 6,
        width: 12,
        height: 12,
        rx: 2,
        fill: color,
        stroke: "#ffffff",
        "stroke-width": 1.5,
      })
    );
  }
  svg.appendChild(shelterLayer);

  // Keyboard-operable zone hub buttons
  for (const zone of zones) {
    const isSelected = selectedZone === zone.id;
    const count = activeCounts.get(zone.id) || 0;
    const hasCrit = criticalZones.has(zone.id);
    const zoneLabel = translateZoneName(zone.id, zone.name);

    const group = svgEl("g", {
      class: "zone-node",
      role: "button",
      tabindex: "0",
      "aria-pressed": String(isSelected),
      "aria-label": t("zoneNodeAria", { zone: zoneLabel, count }),
    });
    if (isSelected) {
      group.appendChild(
        svgEl("circle", {
          cx: zone.map_x,
          cy: zone.map_y,
          r: 29,
          fill: "none",
          stroke: "#0c5f68",
          "stroke-width": 3,
          "aria-hidden": "true",
        })
      );
    }
    group.appendChild(
      svgEl("circle", {
        cx: zone.map_x,
        cy: zone.map_y,
        r: 21,
        fill: hasCrit ? "#fbecef" : "#ffffff",
        stroke: hasCrit ? "#a31c2c" : "#0c5f68",
        "stroke-width": 2.5,
        "aria-hidden": "true",
      })
    );
    group.appendChild(
      svgEl(
        "text",
        {
          x: zone.map_x,
          y: zone.map_y + 5,
          "text-anchor": "middle",
          fill: hasCrit ? "#a31c2c" : "#13222e",
          "font-size": 14,
          "font-weight": 700,
          "aria-hidden": "true",
        },
        String(count)
      )
    );
    group.appendChild(
      svgEl(
        "text",
        {
          x: zone.map_x,
          y: zone.map_y + 38,
          "text-anchor": "middle",
          fill: "#13222e",
          "font-size": 12.5,
          "font-weight": 700,
          "aria-hidden": "true",
        },
        zoneLabel
      )
    );

    const toggleZone = () => onSelectZone(selectedZone === zone.id ? null : zone.id);
    group.addEventListener("click", toggleZone);
    group.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        toggleZone();
      } else if (event.key === " ") {
        event.preventDefault();
      }
    });
    group.addEventListener("keyup", (event) => {
      if (event.key === " ") {
        toggleZone();
      }
    });
    group.style.cursor = "pointer";
    svg.appendChild(group);
  }

  wrapper.appendChild(svg);

  // Legend
  const legend = document.createElement("div");
  legend.className = "map-legend";
  const items = [
    [t("legendCircle"), t("legendCircleDesc")],
    [t("legendGreen"), t("legendGreenDesc")],
    [t("legendAmber"), t("legendAmberDesc")],
    [t("legendRed"), t("legendRedDesc")],
  ];
  for (const [symbol, desc] of items) {
    const span = document.createElement("span");
    span.className = "legend-item";
    const strong = document.createElement("strong");
    strong.textContent = symbol + ":";
    span.append(strong, document.createTextNode(" " + desc));
    legend.appendChild(span);
  }
  wrapper.appendChild(legend);

  // Keyboard-friendly zone filter buttons
  const chipGrid = document.createElement("div");
  chipGrid.className = "zone-chip-grid";
  for (const zone of zones) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "zone-chip";
    btn.setAttribute("aria-pressed", String(selectedZone === zone.id));
    const count = activeCounts.get(zone.id) || 0;
    btn.textContent = `${translateZoneName(zone.id, zone.name)} (${count})`;
    btn.addEventListener("click", () => {
      onSelectZone(selectedZone === zone.id ? null : zone.id);
    });
    chipGrid.appendChild(btn);
  }
  wrapper.appendChild(chipGrid);

  // Active road hazard notices
  if (hazards.length > 0) {
    const strip = document.createElement("div");
    strip.className = "hazard-strip";
    const heading = document.createElement("strong");
    heading.textContent = t("activeRouteCautions", { count: hazards.length });
    strip.appendChild(heading);

    const list = document.createElement("ul");
    list.setAttribute("role", "list");
    for (const h of hazards.slice(0, 4)) {
      const li = document.createElement("li");
      const fromName = translateZoneName(h.zone_id, zoneById.get(h.zone_id)?.name || h.zone_id);
      const toName = h.to_zone_id
        ? ` ${t("routeTo")} ${translateZoneName(h.to_zone_id, zoneById.get(h.to_zone_id)?.name || h.to_zone_id)}`
        : "";
      const sevLabel = translateEnum("tier", h.severity);
      const descSpan = document.createElement("span");
      if (getLanguage() === "ta") descSpan.lang = "en";
      descSpan.textContent = h.description;
      li.append(document.createTextNode(`[${sevLabel}] ${fromName}${toName}: `), descSpan);
      list.appendChild(li);
    }
    strip.appendChild(list);
    wrapper.appendChild(strip);
  }

  container.appendChild(wrapper);
}
