"""Repository layer supporting Firebase Cloud Firestore and local sample-data mode."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Protocol

from backend.config import SAMPLE_DATA_DIR, AppConfig
from backend.models.domain import build_sms_compact, generate_ref_code, utc_now_iso


def _iso_minutes_ago(now: datetime, minutes: int) -> str:
    return (
        (now - timedelta(minutes=minutes))
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def load_sample_seed(data_dir: Path = SAMPLE_DATA_DIR) -> dict[str, list[dict[str, Any]]]:
    """Load Coimbatore demo JSON collections and normalize dynamic timestamps."""
    now = datetime.now(timezone.utc)
    collections: dict[str, list[dict[str, Any]]] = {}
    for name in ("zones", "shelters", "resources", "hazards", "requests"):
        path = data_dir / f"{name}.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        processed: list[dict[str, Any]] = []
        for item in raw:
            doc = dict(item)
            if name == "requests":
                minutes_ago = int(doc.pop("minutes_ago", 5))
                created_at = _iso_minutes_ago(now, minutes_ago)
                doc["created_at"] = created_at
                doc["updated_at"] = created_at
                doc["sms_compact"] = build_sms_compact(
                    doc["ref_code"],
                    doc["need_type"],
                    doc["zone_id"],
                    int(doc["people_count"]),
                    list(doc.get("vulnerabilities", [])),
                    doc["landmark"],
                )
                doc["timeline"] = [
                    {
                        "status": "reported",
                        "actor": "Beacon (Sample)",
                        "note": "Initial First-30-Minutes beacon logged.",
                        "at": created_at,
                    }
                ]
                if doc.get("status") != "reported":
                    ack_at = _iso_minutes_ago(now, max(1, minutes_ago - 4))
                    doc["timeline"].append(
                        {
                            "status": doc["status"],
                            "actor": f"{(doc.get('assigned_role') or 'volunteer').replace('_', ' ').title()} (Sample)",
                            "note": "Demo handshake status active.",
                            "at": ack_at,
                        }
                    )
                    doc["updated_at"] = ack_at
            elif name == "hazards":
                minutes_ago = int(doc.pop("minutes_ago", 10))
                doc["reported_at"] = _iso_minutes_ago(now, minutes_ago)
            processed.append(doc)
        collections[name] = processed
    return collections


class SahayamStore(Protocol):
    """Persistence contract implemented by Firestore and sample-data repositories."""

    storage_mode: str
    sample_data: bool

    def list_collection(self, name: str) -> list[dict[str, Any]]: ...
    def get_document(self, collection: str, doc_id: str) -> dict[str, Any] | None: ...
    def create_request(self, data: dict[str, Any]) -> dict[str, Any]: ...
    def update_request(self, req_id: str, updates: dict[str, Any]) -> dict[str, Any] | None: ...
    def update_shelter(self, shelter_id: str, updates: dict[str, Any]) -> dict[str, Any] | None: ...
    def update_resource(self, resource_id: str, updates: dict[str, Any]) -> dict[str, Any] | None: ...
    def create_hazard(self, data: dict[str, Any]) -> dict[str, Any]: ...


class SampleDataRepository:
    """Thread-safe in-memory repository seeded from database/sample-data/*.json."""

    storage_mode = "sample"
    sample_data = True

    def __init__(self, data_dir: Path = SAMPLE_DATA_DIR) -> None:
        self._lock = threading.Lock()
        self._data = load_sample_seed(data_dir)

    def list_collection(self, name: str) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(doc) for doc in self._data.get(name, [])]

    def get_document(self, collection: str, doc_id: str) -> dict[str, Any] | None:
        with self._lock:
            for doc in self._data.get(collection, []):
                if doc.get("id") == doc_id:
                    return dict(doc)
        return None

    def create_request(self, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            existing_codes = {r["ref_code"] for r in self._data["requests"] if "ref_code" in r}
            now_iso = utc_now_iso()
            ref_code = generate_ref_code(existing_codes)
            doc_id = f"req-{uuid.uuid4().hex[:8]}"
            record = {
                "id": doc_id,
                "ref_code": ref_code,
                **data,
                "status": "reported",
                "assigned_role": None,
                "sms_compact": build_sms_compact(
                    ref_code,
                    data["need_type"],
                    data["zone_id"],
                    int(data["people_count"]),
                    list(data.get("vulnerabilities", [])),
                    data["landmark"],
                ),
                "created_at": now_iso,
                "updated_at": now_iso,
                "timeline": [
                    {
                        "status": "reported",
                        "actor": "Beacon Reporter",
                        "note": "Emergency beacon received (Sample Store).",
                        "at": now_iso,
                    }
                ],
                "sample_data": True,
            }
            self._data["requests"].insert(0, record)
            return dict(record)

    def update_request(self, req_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            for doc in self._data["requests"]:
                if doc.get("id") == req_id:
                    doc.update(updates)
                    return dict(doc)
        return None

    def update_shelter(self, shelter_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            for doc in self._data["shelters"]:
                if doc.get("id") == shelter_id:
                    doc.update(updates)
                    doc["updated_at"] = utc_now_iso()
                    return dict(doc)
        return None

    def update_resource(self, resource_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            for doc in self._data["resources"]:
                if doc.get("id") == resource_id:
                    doc.update(updates)
                    doc["updated_at"] = utc_now_iso()
                    return dict(doc)
        return None

    def create_hazard(self, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            record = {
                "id": f"haz-{uuid.uuid4().hex[:6]}",
                **data,
                "active": True,
                "reported_at": utc_now_iso(),
                "sample_data": True,
            }
            self._data["hazards"].insert(0, record)
            return dict(record)


class FirestoreRepository:
    """Firebase Cloud Firestore repository using environment credentials or Emulator."""

    storage_mode = "firestore"
    sample_data = True

    def __init__(self, config: AppConfig) -> None:
        try:
            import firebase_admin
            from firebase_admin import credentials, firestore as admin_firestore
        except ImportError as exc:
            raise RuntimeError(
                "firebase-admin is not installed. Run 'pip install -r requirements.txt' "
                "or set SAHAYAM_DB_MODE=sample to use local sample data."
            ) from exc

        app_name = f"sahayam-{config.firebase_project_id}"
        try:
            fb_app = firebase_admin.get_app(app_name)
        except ValueError:
            if config.firestore_emulator_host:
                fb_app = firebase_admin.initialize_app(
                    options={"projectId": config.firebase_project_id},
                    name=app_name,
                )
            elif config.google_application_credentials:
                cred = credentials.Certificate(config.google_application_credentials)
                fb_app = firebase_admin.initialize_app(
                    cred,
                    options={"projectId": config.firebase_project_id},
                    name=app_name,
                )
            else:
                fb_app = firebase_admin.initialize_app(
                    options={"projectId": config.firebase_project_id},
                    name=app_name,
                )

        db_id = config.firestore_database_id
        self._db = (
            admin_firestore.client(app=fb_app)
            if db_id == "(default)"
            else admin_firestore.client(app=fb_app, database_id=db_id)
        )

        if config.auto_seed:
            self.seed_if_empty()

    def seed_if_empty(self) -> None:
        """Seed Firestore collections only when completely empty."""
        seed = load_sample_seed()
        for collection_name, docs in seed.items():
            existing = list(self._db.collection(collection_name).limit(1).stream())
            if existing:
                continue
            for doc in docs:
                self._db.collection(collection_name).document(doc["id"]).set(doc)

    def list_collection(self, name: str) -> list[dict[str, Any]]:
        docs = self._db.collection(name).stream()
        results: list[dict[str, Any]] = []
        for snap in docs:
            payload = snap.to_dict() or {}
            payload.setdefault("id", snap.id)
            results.append(payload)
        return results

    def get_document(self, collection: str, doc_id: str) -> dict[str, Any] | None:
        snap = self._db.collection(collection).document(doc_id).get()
        if not snap.exists:
            return None
        payload = snap.to_dict() or {}
        payload.setdefault("id", snap.id)
        return payload

    def create_request(self, data: dict[str, Any]) -> dict[str, Any]:
        existing = self.list_collection("requests")
        existing_codes = {r.get("ref_code", "") for r in existing}
        now_iso = utc_now_iso()
        ref_code = generate_ref_code(existing_codes)
        doc_id = f"req-{uuid.uuid4().hex[:8]}"
        record = {
            "id": doc_id,
            "ref_code": ref_code,
            **data,
            "status": "reported",
            "assigned_role": None,
            "sms_compact": build_sms_compact(
                ref_code,
                data["need_type"],
                data["zone_id"],
                int(data["people_count"]),
                list(data.get("vulnerabilities", [])),
                data["landmark"],
            ),
            "created_at": now_iso,
            "updated_at": now_iso,
            "timeline": [
                {
                    "status": "reported",
                    "actor": "Beacon Reporter",
                    "note": "Emergency beacon logged to Firestore.",
                    "at": now_iso,
                }
            ],
            "sample_data": True,
        }
        self._db.collection("requests").document(doc_id).set(record)
        return record

    def update_request(self, req_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        ref = self._db.collection("requests").document(req_id)
        snap = ref.get()
        if not snap.exists:
            return None
        ref.update(updates)
        merged = snap.to_dict() or {}
        merged.update(updates)
        merged.setdefault("id", req_id)
        return merged

    def update_shelter(self, shelter_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        ref = self._db.collection("shelters").document(shelter_id)
        snap = ref.get()
        if not snap.exists:
            return None
        payload = {**updates, "updated_at": utc_now_iso()}
        ref.update(payload)
        merged = snap.to_dict() or {}
        merged.update(payload)
        merged.setdefault("id", shelter_id)
        return merged

    def update_resource(self, resource_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        ref = self._db.collection("resources").document(resource_id)
        snap = ref.get()
        if not snap.exists:
            return None
        payload = {**updates, "updated_at": utc_now_iso()}
        ref.update(payload)
        merged = snap.to_dict() or {}
        merged.update(payload)
        merged.setdefault("id", resource_id)
        return merged

    def create_hazard(self, data: dict[str, Any]) -> dict[str, Any]:
        doc_id = f"haz-{uuid.uuid4().hex[:6]}"
        record = {
            "id": doc_id,
            **data,
            "active": True,
            "reported_at": utc_now_iso(),
            "sample_data": True,
        }
        self._db.collection("hazards").document(doc_id).set(record)
        return record


def create_store(config: AppConfig) -> SahayamStore:
    """Create the configured store backend without ever falling back silently in strict mode."""
    if config.db_mode == "firestore":
        if not config.firebase_configured:
            raise RuntimeError(
                "SAHAYAM_DB_MODE=firestore requires FIREBASE_PROJECT_ID and either "
                "GOOGLE_APPLICATION_CREDENTIALS or FIRESTORE_EMULATOR_HOST."
            )
        return FirestoreRepository(config)

    if config.db_mode == "auto" and config.firebase_configured:
        return FirestoreRepository(config)

    return SampleDataRepository()
