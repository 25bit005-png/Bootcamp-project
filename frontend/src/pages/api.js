// Thin API wrapper for Sahayam backend endpoints.

const API_BASE = "/api/v1";

async function requestJson(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data;
}

export function fetchSnapshot() {
  return requestJson("/snapshot");
}

export function submitBeacon(payload) {
  return requestJson("/requests", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchMatches(requestId) {
  return requestJson(`/requests/${encodeURIComponent(requestId)}/matches`);
}

export function lookupBeaconByCode(refCode) {
  return requestJson(`/requests/by-code/${encodeURIComponent(refCode.trim())}`);
}

export function markBeaconSafe(refCode, note = "") {
  return requestJson(`/requests/by-code/${encodeURIComponent(refCode.trim())}/safe`, {
    method: "POST",
    body: JSON.stringify({ note }),
  });
}

export function updateBeaconStatus(requestId, payload) {
  return requestJson(`/requests/${encodeURIComponent(requestId)}/status`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function updateShelter(shelterId, payload) {
  return requestJson(`/shelters/${encodeURIComponent(shelterId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function updateResource(resourceId, payload) {
  return requestJson(`/resources/${encodeURIComponent(resourceId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function createHazard(payload) {
  return requestJson("/hazards", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
