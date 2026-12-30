"""REST API routes for Sahayam: Disaster Help Network."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from backend.controllers import network_controller

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")


def _get_store():
    return current_app.config["SAHAYAM_STORE"]


def _get_app_config():
    return current_app.config["SAHAYAM_CONFIG"]


@api_bp.get("/health")
def health():
    return jsonify(network_controller.get_health(_get_store(), _get_app_config()))


@api_bp.get("/snapshot")
def snapshot():
    return jsonify(network_controller.get_snapshot(_get_store()))


@api_bp.get("/requests")
def get_requests():
    zone_id = request.args.get("zone") or None
    status = request.args.get("status") or None
    items = network_controller.list_requests(_get_store(), zone_id=zone_id, status=status)
    return jsonify({"requests": items, "count": len(items), "sample_data": True})


@api_bp.post("/requests")
def create_request():
    body = request.get_json(silent=True)
    data, status_code = network_controller.create_beacon(_get_store(), body)
    return jsonify(data), status_code


@api_bp.get("/requests/<req_id>/matches")
def get_matches(req_id: str):
    data, status_code = network_controller.get_request_matches(_get_store(), req_id)
    return jsonify(data), status_code


@api_bp.get("/requests/by-code/<ref_code>")
def get_beacon_by_code(ref_code: str):
    data, status_code = network_controller.lookup_beacon_by_code(_get_store(), ref_code)
    return jsonify(data), status_code


@api_bp.post("/requests/by-code/<ref_code>/safe")
def mark_beacon_safe(ref_code: str):
    body = request.get_json(silent=True)
    data, status_code = network_controller.confirm_beacon_safe(_get_store(), ref_code, body)
    return jsonify(data), status_code


@api_bp.patch("/requests/<req_id>/status")
def update_request_status(req_id: str):
    body = request.get_json(silent=True)
    data, status_code = network_controller.advance_request_status(_get_store(), req_id, body)
    return jsonify(data), status_code


@api_bp.patch("/shelters/<shelter_id>")
def update_shelter(shelter_id: str):
    body = request.get_json(silent=True)
    data, status_code = network_controller.patch_shelter(_get_store(), shelter_id, body)
    return jsonify(data), status_code


@api_bp.patch("/resources/<resource_id>")
def update_resource(resource_id: str):
    body = request.get_json(silent=True)
    data, status_code = network_controller.patch_resource(_get_store(), resource_id, body)
    return jsonify(data), status_code


@api_bp.post("/hazards")
def create_hazard():
    body = request.get_json(silent=True)
    data, status_code = network_controller.report_hazard(_get_store(), body)
    return jsonify(data), status_code
