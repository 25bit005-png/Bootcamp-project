"""API controllers coordinating validation, triage scoring, matching, and persistence."""

from __future__ import annotations

from typing import Any

from backend.config import AppConfig
from backend.models.domain import (
    utc_now_iso,
    validate_hazard_payload,
    validate_request_payload,
    validate_resource_update,
    validate_shelter_update,
    validate_status_transition,
)
from backend.services.firebase_store import SahayamStore
from backend.services.matching_service import match_shelters_and_resources
from backend.services.triage_service import compute_triage, enrich_and_sort_requests


def _build_metrics(
    requests: list[dict[str, Any]],
    shelters: list[dict[str, Any]],
    resources: list[dict[str, Any]],
    hazards: list[dict[str, Any]],
) -> dict[str, int]:
    active_requests = [r for r in requests if r.get("status") != "resolved"]
    critical_active = [r for r in active_requests if r["triage"]["tier"] == "critical"]
    unacknowledged = [r for r in active_requests if r.get("status") == "reported"]
    open_shelters = [s for s in shelters if s.get("status") in ("open", "limited")]
    total_free_beds = sum(
        max(0, int(s.get("capacity", 0)) - int(s.get("occupied", 0)))
        for s in open_shelters
    )
    low_supplies = [r for r in resources if r.get("status") in ("low", "critical")]
    active_hazards = [h for h in hazards if h.get("active", True)]
    surge_keys = {
        (r.get("zone_id"), r.get("need_type"))
        for r in active_requests
        if r.get("triage", {}).get("surge_count", 1) >= 2
    }

    return {
        "active_requests": len(active_requests),
        "critical_requests": len(critical_active),
        "unacknowledged_requests": len(unacknowledged),
        "open_shelters": len(open_shelters),
        "total_free_beds": total_free_beds,
        "low_supply_depots": len(low_supplies),
        "active_hazards": len(active_hazards),
        "surge_clusters": len(surge_keys),
    }


def get_health(store: SahayamStore, config: AppConfig) -> dict[str, Any]:
    """Return safe operational health metadata (no secrets or file paths)."""
    return {
        "status": "ok",
        "service": "sahayam-api",
        "storage_mode": store.storage_mode,
        "firebase_configured": config.firebase_configured,
        "sample_data": True,
        "real_emergency_services_connected": False,
        "timestamp": utc_now_iso(),
    }


def get_snapshot(store: SahayamStore) -> dict[str, Any]:
    """Return the complete First-30-Minutes operational view."""
    zones = store.list_collection("zones")
    shelters = store.list_collection("shelters")
    resources = store.list_collection("resources")
    hazards = [h for h in store.list_collection("hazards") if h.get("active", True)]
    requests = enrich_and_sort_requests(store.list_collection("requests"))

    return {
        "storage_mode": store.storage_mode,
        "sample_data": True,
        "generated_at": utc_now_iso(),
        "metrics": _build_metrics(requests, shelters, resources, hazards),
        "zones": zones,
        "shelters": shelters,
        "resources": resources,
        "hazards": hazards,
        "requests": requests,
    }


def list_requests(
    store: SahayamStore,
    zone_id: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """Return triage-ranked emergency beacons filtered optionally by zone or status."""
    ranked = enrich_and_sort_requests(store.list_collection("requests"))
    if zone_id:
        ranked = [r for r in ranked if r.get("zone_id") == zone_id]
    if status:
        ranked = [r for r in ranked if r.get("status") == status]
    return ranked


def create_beacon(store: SahayamStore, payload: Any) -> tuple[dict[str, Any], int]:
    """Validate, score, persist, and immediately match an emergency beacon."""
    zones = store.list_collection("zones")
    valid_zone_ids = {z["id"] for z in zones}
    cleaned, error = validate_request_payload(payload, valid_zone_ids)
    if error or cleaned is None:
        return {"error": error or "Invalid request payload."}, 400

    record = store.create_request(cleaned)
    record["triage"] = compute_triage(record)

    shelters = store.list_collection("shelters")
    resources = store.list_collection("resources")
    hazards = store.list_collection("hazards")
    matches = match_shelters_and_resources(record, zones, shelters, resources, hazards)

    return {"request": record, "matches": matches}, 201


def get_request_matches(store: SahayamStore, req_id: str) -> tuple[dict[str, Any], int]:
    """Compute ranked reachable shelters and nearby resource depots for a request."""
    req = store.get_document("requests", req_id)
    if req is None:
        return {"error": "Emergency beacon not found."}, 404

    zones = store.list_collection("zones")
    shelters = store.list_collection("shelters")
    resources = store.list_collection("resources")
    hazards = store.list_collection("hazards")
    return match_shelters_and_resources(req, zones, shelters, resources, hazards), 200


def advance_request_status(
    store: SahayamStore, req_id: str, payload: Any
) -> tuple[dict[str, Any], int]:
    """Advance the responder handshake state and append a timestamped timeline event."""
    existing = store.get_document("requests", req_id)
    if existing is None:
        return {"error": "Emergency beacon not found."}, 404

    cleaned, error = validate_status_transition(existing.get("status", "reported"), payload)
    if error or cleaned is None:
        return {"error": error or "Invalid status update."}, 400

    now_iso = utc_now_iso()
    timeline = list(existing.get("timeline", []))
    default_note = f"Status updated to {cleaned['status'].replace('_', ' ')}."
    timeline.append(
        {
            "status": cleaned["status"],
            "actor": cleaned["actor"],
            "note": cleaned["note"] or default_note,
            "at": now_iso,
        }
    )

    updates: dict[str, Any] = {
        "status": cleaned["status"],
        "updated_at": now_iso,
        "timeline": timeline,
    }
    if cleaned["assigned_role"]:
        updates["assigned_role"] = cleaned["assigned_role"]

    updated = store.update_request(req_id, updates)
    if updated is None:
        return {"error": "Emergency beacon not found."}, 404
    updated["triage"] = compute_triage(updated)
    return {"request": updated}, 200


def patch_shelter(
    store: SahayamStore, shelter_id: str, payload: Any
) -> tuple[dict[str, Any], int]:
    """Update shelter availability status or occupancy."""
    existing = store.get_document("shelters", shelter_id)
    if existing is None:
        return {"error": "Shelter not found."}, 404

    updates, error = validate_shelter_update(payload)
    if error or updates is None:
        return {"error": error or "Invalid shelter update."}, 400

    if "occupied" in updates:
        capacity = int(existing.get("capacity", 0))
        if updates["occupied"] > capacity:
            return {"error": f"occupied cannot exceed shelter capacity ({capacity})."}, 400

    updated = store.update_shelter(shelter_id, updates)
    return {"shelter": updated}, 200


def patch_resource(
    store: SahayamStore, resource_id: str, payload: Any
) -> tuple[dict[str, Any], int]:
    """Update emergency supply quantity or stock readiness status."""
    existing = store.get_document("resources", resource_id)
    if existing is None:
        return {"error": "Resource depot not found."}, 404

    updates, error = validate_resource_update(payload)
    if error or updates is None:
        return {"error": error or "Invalid resource update."}, 400

    updated = store.update_resource(resource_id, updates)
    return {"resource": updated}, 200


def report_hazard(store: SahayamStore, payload: Any) -> tuple[dict[str, Any], int]:
    """Report a road or corridor hazard so routing warns responders immediately."""
    zones = store.list_collection("zones")
    valid_zone_ids = {z["id"] for z in zones}
    cleaned, error = validate_hazard_payload(payload, valid_zone_ids)
    if error or cleaned is None:
        return {"error": error or "Invalid hazard report."}, 400

    record = store.create_hazard(cleaned)
    return {"hazard": record}, 201
