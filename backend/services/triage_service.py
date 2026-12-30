"""First-30-Minutes triage priority scoring engine."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.models.domain import parse_iso_utc

NEED_BASE_WEIGHTS = {
    "rescue": 42,
    "medical": 38,
    "power": 24,
    "shelter": 22,
    "water": 18,
    "road_blocked": 15,
}

VULNERABILITY_WEIGHTS = {
    "trapped": 24,
    "injured": 18,
    "chronic_illness": 14,
    "infant": 12,
    "elderly": 10,
    "mobility": 10,
}

SUGGESTED_ROLE_BY_NEED = {
    "rescue": "rescue_team",
    "medical": "rescue_team",
    "water": "resource_provider",
    "shelter": "volunteer",
    "power": "resource_provider",
    "road_blocked": "volunteer",
}


def compute_triage(request_doc: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """Compute a transparent 0-100 triage score and First-30-Minutes SLA status."""
    current = now or datetime.now(timezone.utc)
    need_type = str(request_doc.get("need_type", "water"))
    status = str(request_doc.get("status", "reported"))
    people = max(1, int(request_doc.get("people_count", 1)))
    vulns = [str(v) for v in request_doc.get("vulnerabilities", [])]
    created_dt = parse_iso_utc(request_doc.get("created_at"))
    elapsed_minutes = max(0, int((current - created_dt).total_seconds() // 60))

    reasons: list[str] = []

    base_score = NEED_BASE_WEIGHTS.get(need_type, 15)
    score = base_score
    reasons.append(f"{need_type.replace('_', ' ').title()} priority (+{base_score})")

    vuln_points = 0
    for flag in vulns:
        weight = VULNERABILITY_WEIGHTS.get(flag, 0)
        if weight:
            vuln_points += weight
            reasons.append(f"{flag.replace('_', ' ').title()} (+{weight})")
    score += min(36, vuln_points)

    if people >= 15:
        group_bonus = 12
    elif people >= 5:
        group_bonus = 8
    elif people >= 2:
        group_bonus = 4
    else:
        group_bonus = 0
    if group_bonus:
        score += group_bonus
        reasons.append(f"{people} people affected (+{group_bonus})")

    # Escalation pressure inside the critical 30-minute window when unacknowledged
    waiting_bonus = 0
    if status == "reported":
        waiting_bonus = min(18, (elapsed_minutes // 5) * 4)
        if waiting_bonus:
            reasons.append(f"Unacknowledged {elapsed_minutes}m (+{waiting_bonus})")
    elif status == "acknowledged":
        waiting_bonus = min(10, (elapsed_minutes // 10) * 3)

    score += waiting_bonus
    final_score = 0 if status == "resolved" else min(100, score)

    if status == "resolved":
        tier = "resolved"
    elif final_score >= 70:
        tier = "critical"
    elif final_score >= 42:
        tier = "high"
    else:
        tier = "moderate"

    remaining_sla_minutes = max(0, 30 - elapsed_minutes)
    sla_breached = status == "reported" and elapsed_minutes >= 30

    suggested_role = request_doc.get("assigned_role") or SUGGESTED_ROLE_BY_NEED.get(
        need_type, "volunteer"
    )
    if "trapped" in vulns or "injured" in vulns:
        suggested_role = "rescue_team"

    return {
        "score": final_score,
        "tier": tier,
        "elapsed_minutes": elapsed_minutes,
        "remaining_30m_window": remaining_sla_minutes,
        "sla_breached": sla_breached,
        "suggested_role": suggested_role,
        "reasons": reasons,
    }


def detect_surge_clusters(
    requests: list[dict[str, Any]],
    window_minutes: int = 30,
) -> dict[tuple[str, str], list[str]]:
    """Group active beacons sharing (zone_id, need_type) inside the First-30-Minutes window."""
    groups: dict[tuple[str, str], list[str]] = {}
    for req in requests:
        if req.get("status") == "resolved":
            continue
        elapsed = int(req.get("triage", {}).get("elapsed_minutes", 0))
        if elapsed > window_minutes:
            continue
        key = (str(req.get("zone_id", "")), str(req.get("need_type", "")))
        code = str(req.get("ref_code") or req.get("id") or "")
        if key[0] and key[1] and code:
            groups.setdefault(key, []).append(code)

    return {k: codes for k, codes in groups.items() if len(codes) >= 2}


def enrich_and_sort_requests(
    requests: list[dict[str, Any]], now: datetime | None = None
) -> list[dict[str, Any]]:
    """Attach triage metadata and surge-cluster alerts, sorting active urgent beacons first."""
    enriched: list[dict[str, Any]] = []
    for item in requests:
        copy = dict(item)
        copy["triage"] = compute_triage(copy, now=now)
        enriched.append(copy)

    clusters = detect_surge_clusters(enriched)
    for copy in enriched:
        key = (str(copy.get("zone_id", "")), str(copy.get("need_type", "")))
        matched_codes = clusters.get(key)
        ref_code = str(copy.get("ref_code") or copy.get("id") or "")
        if matched_codes and copy.get("status") != "resolved" and ref_code in matched_codes:
            peers = [c for c in matched_codes if c != ref_code]
            copy["triage"]["surge_count"] = len(matched_codes)
            copy["triage"]["surge_peers"] = peers
        else:
            copy["triage"]["surge_count"] = 1
            copy["triage"]["surge_peers"] = []

    enriched.sort(
        key=lambda r: (
            1 if r.get("status") == "resolved" else 0,
            -r["triage"]["score"],
            -r["triage"]["surge_count"],
            -r["triage"]["elapsed_minutes"],
        )
    )
    return enriched


def compute_sla_metrics(requests: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute First-30-Minutes network response speed and confirmed-safe counts."""
    ack_durations: list[float] = []
    within_30m = 0
    people_safe = 0
    safe_checkins = 0

    for req in requests:
        status = str(req.get("status", "reported"))
        if status == "resolved":
            people_safe += max(0, int(req.get("people_count", 0)))
            if req.get("safe_confirmed"):
                safe_checkins += 1

        timeline = req.get("timeline") or []
        if not timeline:
            continue
        created_dt = parse_iso_utc(req.get("created_at"))
        first_response = next(
            (evt for evt in timeline if evt.get("status") != "reported" and evt.get("at")),
            None,
        )
        if not first_response:
            continue
        ack_dt = parse_iso_utc(first_response.get("at"))
        minutes = max(0.0, (ack_dt - created_dt).total_seconds() / 60.0)
        ack_durations.append(minutes)
        if minutes <= 30.0:
            within_30m += 1

    if ack_durations:
        avg_ack_minutes: float | None = round(sum(ack_durations) / len(ack_durations), 1)
        pct_within_30m: int | None = round((within_30m / len(ack_durations)) * 100)
    else:
        avg_ack_minutes = None
        pct_within_30m = None

    return {
        "avg_ack_minutes": avg_ack_minutes,
        "pct_within_30m": pct_within_30m,
        "responded_count": len(ack_durations),
        "people_safe": people_safe,
        "safe_checkins": safe_checkins,
    }
