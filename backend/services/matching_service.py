"""Zone-graph reachability matcher for shelters and emergency supplies."""

from __future__ import annotations

from collections import deque
from typing import Any

from backend.models.domain import NEED_TO_SUPPLY_CATEGORIES


def _build_hazard_index(hazards: list[dict[str, Any]]) -> tuple[set[tuple[str, str]], dict[str, list[dict[str, Any]]]]:
    blocked_edges: set[tuple[str, str]] = set()
    zone_warnings: dict[str, list[dict[str, Any]]] = {}

    for hazard in hazards:
        if not hazard.get("active", True):
            continue
        z1 = hazard.get("zone_id")
        z2 = hazard.get("to_zone_id")
        if z1:
            zone_warnings.setdefault(z1, []).append(hazard)
        if z2:
            zone_warnings.setdefault(z2, []).append(hazard)
            if hazard.get("severity") == "high" and z1:
                blocked_edges.add((z1, z2))
                blocked_edges.add((z2, z1))
    return blocked_edges, zone_warnings


def compute_zone_distances(
    start_zone: str,
    zones: list[dict[str, Any]],
    hazards: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Run hazard-aware BFS from start_zone across the Coimbatore corridor graph."""
    graph: dict[str, list[str]] = {
        z["id"]: list(z.get("neighbors", [])) for z in zones
    }
    blocked_edges, zone_warnings = _build_hazard_index(hazards)

    if start_zone not in graph:
        return {}, zone_warnings

    # Track hops and whether the path crosses a high-severity hazard edge
    best: dict[str, dict[str, Any]] = {
        start_zone: {"hops": 0, "path": [start_zone], "hazard_detour": False}
    }
    queue: deque[tuple[str, int, list[str], bool]] = deque(
        [(start_zone, 0, [start_zone], False)]
    )

    while queue:
        current, hops, path, used_hazard = queue.popleft()
        for neighbor in graph.get(current, []):
            edge_hazard = (current, neighbor) in blocked_edges
            next_hops = hops + 1
            next_hazard = used_hazard or edge_hazard
            # Prefer fewer hazards first, then fewer hops
            existing = best.get(neighbor)
            candidate_rank = (1 if next_hazard else 0, next_hops)
            existing_rank = (
                (1 if existing["hazard_detour"] else 0, existing["hops"])
                if existing
                else None
            )
            if existing_rank is None or candidate_rank < existing_rank:
                best[neighbor] = {
                    "hops": next_hops,
                    "path": [*path, neighbor],
                    "hazard_detour": next_hazard,
                }
                queue.append((neighbor, next_hops, [*path, neighbor], next_hazard))

    return best, zone_warnings


def match_shelters_and_resources(
    request_doc: dict[str, Any],
    zones: list[dict[str, Any]],
    shelters: list[dict[str, Any]],
    resources: list[dict[str, Any]],
    hazards: list[dict[str, Any]],
) -> dict[str, Any]:
    """Rank reachable open shelters and best-matching supply depots for a request."""
    origin_zone = str(request_doc.get("zone_id", ""))
    need_type = str(request_doc.get("need_type", "water"))
    people = max(1, int(request_doc.get("people_count", 1)))
    vulns = set(request_doc.get("vulnerabilities", []))
    needs_wheelchair = "mobility" in vulns or "elderly" in vulns
    needs_medical = need_type == "medical" or "injured" in vulns or "chronic_illness" in vulns

    distances, zone_warnings = compute_zone_distances(origin_zone, zones, hazards)
    zone_names = {z["id"]: z["name"] for z in zones}

    ranked_shelters: list[dict[str, Any]] = []
    for shelter in shelters:
        status = shelter.get("status", "blocked")
        if status in ("blocked", "full"):
            continue
        zone_id = shelter.get("zone_id", "")
        route = distances.get(zone_id)
        if not route:
            continue

        free_beds = max(0, int(shelter.get("capacity", 0)) - int(shelter.get("occupied", 0)))
        access_flags = set(shelter.get("accessibility", []))

        score = 100
        score -= route["hops"] * 18
        if route["hazard_detour"]:
            score -= 22
        if status == "limited":
            score -= 12
        if free_beds >= people:
            score += 12
        else:
            score -= 15

        match_notes: list[str] = []
        if route["hops"] == 0:
            match_notes.append("Same zone")
        else:
            match_notes.append(f"{route['hops']} zone{'s' if route['hops'] > 1 else ''} away")
        if route["hazard_detour"]:
            match_notes.append("Route caution: active high-severity hazard")
        if needs_wheelchair and "wheelchair_ramp" in access_flags:
            score += 15
            match_notes.append("Wheelchair ramp")
        if needs_medical and "medical_desk" in access_flags:
            score += 14
            match_notes.append("Medical desk")
        if need_type == "power" and "backup_power" in access_flags:
            score += 12
            match_notes.append("Backup power")

        ranked_shelters.append(
            {
                "id": shelter["id"],
                "name": shelter["name"],
                "zone_id": zone_id,
                "zone_name": zone_names.get(zone_id, zone_id),
                "status": status,
                "free_beds": free_beds,
                "capacity": int(shelter.get("capacity", 0)),
                "accessibility": list(shelter.get("accessibility", [])),
                "hops": route["hops"],
                "path": [zone_names.get(z, z) for z in route["path"]],
                "hazard_detour": route["hazard_detour"],
                "match_score": max(0, score),
                "match_notes": match_notes,
            }
        )

    ranked_shelters.sort(key=lambda s: (-s["match_score"], s["hops"], -s["free_beds"]))

    preferred_categories = NEED_TO_SUPPLY_CATEGORIES.get(need_type, ("water", "food"))
    ranked_resources: list[dict[str, Any]] = []
    for item in resources:
        category = item.get("category", "")
        if category not in preferred_categories:
            continue
        zone_id = item.get("zone_id", "")
        route = distances.get(zone_id)
        if not route:
            continue
        status = item.get("status", "low")
        qty = int(item.get("quantity", 0))
        score = 90 - route["hops"] * 16
        if route["hazard_detour"]:
            score -= 20
        if category == preferred_categories[0]:
            score += 20
        if status == "available":
            score += 10
        elif status == "critical":
            score -= 12

        ranked_resources.append(
            {
                "id": item["id"],
                "name": item["name"],
                "category": category,
                "item_label": item["item_label"],
                "quantity": qty,
                "unit": item["unit"],
                "status": status,
                "zone_id": zone_id,
                "zone_name": zone_names.get(zone_id, zone_id),
                "hops": route["hops"],
                "hazard_detour": route["hazard_detour"],
                "contact_channel": item.get("contact_channel", ""),
                "match_score": max(0, score),
            }
        )

    ranked_resources.sort(key=lambda r: (-r["match_score"], r["hops"], -r["quantity"]))

    local_hazards = [
        {
            "id": h["id"],
            "hazard_type": h["hazard_type"],
            "severity": h["severity"],
            "description": h["description"],
        }
        for h in zone_warnings.get(origin_zone, [])
    ]

    return {
        "request_id": request_doc.get("id"),
        "origin_zone": zone_names.get(origin_zone, origin_zone),
        "shelters": ranked_shelters[:3],
        "resources": ranked_resources[:4],
        "active_hazards_in_zone": local_hazards,
    }
