// Local snapshot cache and offline SOS beacon outbox (no external libraries).

const SNAPSHOT_KEY = "sahayam.snapshot.v1";
const OUTBOX_KEY = "sahayam.outbox.v1";

const NEED_SMS_CODES = {
  rescue: "SAR",
  medical: "MED",
  water: "H2O",
  shelter: "SHL",
  power: "PWR",
  road_blocked: "RDX",
};

function safeReadJson(key, fallback) {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

function safeWriteJson(key, value) {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}

export function saveSnapshotCache(snapshot) {
  return safeWriteJson(SNAPSHOT_KEY, {
    saved_at: new Date().toISOString(),
    data: snapshot,
  });
}

export function loadSnapshotCache() {
  const entry = safeReadJson(SNAPSHOT_KEY, null);
  if (!entry || !entry.data) {
    return null;
  }
  return entry;
}

export function buildLocalSmsFallback(refCode, payload) {
  const code = NEED_SMS_CODES[payload.need_type] || "GEN";
  const zoneShort = String(payload.zone_id || "ZONE")
    .toUpperCase()
    .replace(/[^A-Z]/g, "")
    .slice(0, 4) || "ZONE";
  const vulns = (payload.vulnerabilities || [])
    .slice(0, 3)
    .map((v) => String(v).slice(0, 3).toUpperCase())
    .join(",") || "NONE";
  const landmark = String(payload.landmark || "")
    .replace(/[|\r\n]+/g, " ")
    .trim()
    .slice(0, 42);
  return `${refCode}|${code}|${zoneShort}|P${payload.people_count || 1}|${vulns}|${landmark}`;
}

export function getOutbox() {
  const items = safeReadJson(OUTBOX_KEY, []);
  return Array.isArray(items) ? items : [];
}

export function enqueueBeacon(payload) {
  const items = getOutbox();
  const shortNum = String(Math.floor(100 + Math.random() * 900));
  const localRef = `SHY-Q${shortNum}`;
  const entry = {
    local_id: `q-${Date.now()}-${shortNum}`,
    local_ref: localRef,
    queued_at: new Date().toISOString(),
    sms_compact: buildLocalSmsFallback(localRef, payload),
    payload,
  };
  items.unshift(entry);
  safeWriteJson(OUTBOX_KEY, items);
  return entry;
}

export function removeQueuedBeacon(localId) {
  const next = getOutbox().filter((item) => item.local_id !== localId);
  safeWriteJson(OUTBOX_KEY, next);
  return next;
}

export function clearOutbox() {
  safeWriteJson(OUTBOX_KEY, []);
}
