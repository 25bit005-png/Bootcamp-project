"""Domain constants, validation helpers, and low-bandwidth SMS formatting."""

from __future__ import annotations

import random
import re
from datetime import datetime, timezone
from typing import Any

NEED_TYPES = ("rescue", "medical", "water", "shelter", "power", "road_blocked")
REQUEST_STATUSES = ("reported", "acknowledged", "assigned", "en_route", "resolved")
ALLOWED_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "reported": ("acknowledged", "assigned", "resolved"),
    "acknowledged": ("assigned", "en_route", "resolved"),
    "assigned": ("en_route", "resolved", "acknowledged"),
    "en_route": ("resolved", "assigned"),
    "resolved": (),
}

VULNERABILITY_FLAGS = (
    "trapped",
    "injured",
    "elderly",
    "infant",
    "mobility",
    "chronic_illness",
)
RESPONDER_ROLES = ("volunteer", "rescue_team", "resource_provider")
SHELTER_STATUSES = ("open", "limited", "full", "blocked")
RESOURCE_STATUSES = ("available", "low", "critical")
RESOURCE_CATEGORIES = ("water", "food", "medical", "blankets", "power", "rescue_boat")
HAZARD_TYPES = ("flooded_road", "fallen_tree", "power_line", "fire_smoke")
HAZARD_SEVERITIES = ("high", "moderate")

NEED_SMS_CODES = {
    "rescue": "SAR",
    "medical": "MED",
    "water": "H2O",
    "shelter": "SHL",
    "power": "PWR",
    "road_blocked": "RDX",
}

NEED_TO_SUPPLY_CATEGORIES: dict[str, tuple[str, ...]] = {
    "rescue": ("rescue_boat", "medical", "power"),
    "medical": ("medical", "water", "power"),
    "water": ("water", "food"),
    "shelter": ("blankets", "water", "food"),
    "power": ("power", "medical"),
    "road_blocked": ("power", "rescue_boat"),
}


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso_utc(value: str | None) -> datetime:
    """Parse an ISO-8601 timestamp string safely into aware UTC datetime."""
    if not value:
        return datetime.now(timezone.utc)
    cleaned = value.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return datetime.now(timezone.utc)


def generate_ref_code(existing_codes: set[str]) -> str:
    """Generate a short human-readable beacon code like SHY-4821."""
    for _ in range(50):
        code = f"SHY-{random.randint(1000, 9999)}"
        if code not in existing_codes:
            return code
    return f"SHY-{random.randint(10000, 99999)}"


def _clean_text(value: Any, max_len: int) -> str:
    if value is None:
        return ""
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text[:max_len]


def build_sms_compact(
    ref_code: str,
    need_type: str,
    zone_id: str,
    people_count: int,
    vulnerabilities: list[str],
    landmark: str,
) -> str:
    """Format a compact pipe-delimited beacon message suitable for SMS fallback."""
    code = NEED_SMS_CODES.get(need_type, "GEN")
    zone_short = re.sub(r"[^A-Z]", "", zone_id.upper())[:4] or "ZONE"
    vuln_tag = ",".join(v[:3].upper() for v in vulnerabilities[:3]) or "NONE"
    short_landmark = re.sub(r"[|\r\n]+", " ", landmark).strip()[:42]
    return f"{ref_code}|{code}|{zone_short}|P{people_count}|{vuln_tag}|{short_landmark}"


def validate_request_payload(payload: Any, valid_zone_ids: set[str]) -> tuple[dict[str, Any] | None, str | None]:
    """Validate and normalize an incoming emergency beacon payload."""
    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object."

    zone_id = _clean_text(payload.get("zone_id"), 48).lower()
    if zone_id not in valid_zone_ids:
        return None, "Select a valid Coimbatore demo zone."

    need_type = _clean_text(payload.get("need_type"), 32).lower()
    if need_type not in NEED_TYPES:
        return None, f"need_type must be one of: {', '.join(NEED_TYPES)}."

    landmark = _clean_text(payload.get("landmark"), 120)
    if len(landmark) < 3:
        return None, "Provide a short landmark (at least 3 characters) so responders can locate you."

    summary = _clean_text(payload.get("summary"), 280)
    if len(summary) < 5:
        return None, "Provide a brief description of the need (at least 5 characters)."

    raw_people = payload.get("people_count", 1)
    try:
        people_count = int(raw_people)
    except (TypeError, ValueError):
        return None, "people_count must be a whole number."
    if people_count < 1 or people_count > 500:
        return None, "people_count must be between 1 and 500."

    raw_vulns = payload.get("vulnerabilities", [])
    if not isinstance(raw_vulns, list):
        return None, "vulnerabilities must be a list."
    vulnerabilities = sorted(
        {str(item).strip().lower() for item in raw_vulns if str(item).strip().lower() in VULNERABILITY_FLAGS}
    )

    reporter_contact = _clean_text(payload.get("reporter_contact"), 80)

    return {
        "zone_id": zone_id,
        "need_type": need_type,
        "landmark": landmark,
        "summary": summary,
        "people_count": people_count,
        "vulnerabilities": vulnerabilities,
        "reporter_contact": reporter_contact,
    }, None


def validate_status_transition(current_status: str, payload: Any) -> tuple[dict[str, Any] | None, str | None]:
    """Validate a lifecycle handshake update for an existing request."""
    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object."

    new_status = _clean_text(payload.get("status"), 24).lower()
    if new_status not in REQUEST_STATUSES:
        return None, f"status must be one of: {', '.join(REQUEST_STATUSES)}."

    allowed_next = ALLOWED_TRANSITIONS.get(current_status, ())
    if new_status != current_status and new_status not in allowed_next:
        return None, f"Cannot transition request from '{current_status}' to '{new_status}'."

    actor = _clean_text(payload.get("actor"), 48) or "Responder (Demo)"
    note = _clean_text(payload.get("note"), 200)
    raw_role = _clean_text(payload.get("assigned_role"), 32).lower()
    assigned_role = raw_role if raw_role in RESPONDER_ROLES else None

    return {
        "status": new_status,
        "actor": actor,
        "note": note,
        "assigned_role": assigned_role,
    }, None


def validate_shelter_update(payload: Any) -> tuple[dict[str, Any] | None, str | None]:
    """Validate status/occupancy updates for a shelter check-in."""
    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object."

    updates: dict[str, Any] = {}
    if "status" in payload:
        status = _clean_text(payload.get("status"), 24).lower()
        if status not in SHELTER_STATUSES:
            return None, f"status must be one of: {', '.join(SHELTER_STATUSES)}."
        updates["status"] = status

    if "occupied" in payload:
        try:
            occupied = int(payload.get("occupied"))
        except (TypeError, ValueError):
            return None, "occupied must be a whole number."
        if occupied < 0 or occupied > 5000:
            return None, "occupied must be between 0 and 5000."
        updates["occupied"] = occupied

    if "landmark" in payload:
        updates["landmark"] = _clean_text(payload.get("landmark"), 140)

    if not updates:
        return None, "Provide at least one field to update (status, occupied, or landmark)."

    return updates, None


def validate_resource_update(payload: Any) -> tuple[dict[str, Any] | None, str | None]:
    """Validate stock updates submitted by an emergency resource provider."""
    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object."

    updates: dict[str, Any] = {}
    if "quantity" in payload:
        try:
            quantity = int(payload.get("quantity"))
        except (TypeError, ValueError):
            return None, "quantity must be a whole number."
        if quantity < 0 or quantity > 100000:
            return None, "quantity must be between 0 and 100000."
        updates["quantity"] = quantity

    if "status" in payload:
        status = _clean_text(payload.get("status"), 24).lower()
        if status not in RESOURCE_STATUSES:
            return None, f"status must be one of: {', '.join(RESOURCE_STATUSES)}."
        updates["status"] = status

    if not updates:
        return None, "Provide quantity and/or status to update."

    return updates, None


def validate_hazard_payload(payload: Any, valid_zone_ids: set[str]) -> tuple[dict[str, Any] | None, str | None]:
    """Validate a new route hazard report."""
    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object."

    zone_id = _clean_text(payload.get("zone_id"), 48).lower()
    if zone_id not in valid_zone_ids:
        return None, "Select a valid Coimbatore demo zone."

    raw_to_zone = _clean_text(payload.get("to_zone_id"), 48).lower()
    to_zone_id = raw_to_zone if raw_to_zone else None
    if to_zone_id is not None and (to_zone_id not in valid_zone_ids or to_zone_id == zone_id):
        return None, "to_zone_id must be a different valid zone or omitted."

    hazard_type = _clean_text(payload.get("hazard_type"), 32).lower()
    if hazard_type not in HAZARD_TYPES:
        return None, f"hazard_type must be one of: {', '.join(HAZARD_TYPES)}."

    severity = _clean_text(payload.get("severity"), 24).lower() or "moderate"
    if severity not in HAZARD_SEVERITIES:
        return None, f"severity must be one of: {', '.join(HAZARD_SEVERITIES)}."

    description = _clean_text(payload.get("description"), 200)
    if len(description) < 5:
        return None, "Provide a short description of the road or corridor hazard."

    return {
        "zone_id": zone_id,
        "to_zone_id": to_zone_id,
        "hazard_type": hazard_type,
        "severity": severity,
        "description": description,
    }, None
