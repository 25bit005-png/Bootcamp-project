"""API integration tests using Flask's test client and isolated sample-data store."""

from __future__ import annotations

import unittest

from backend.app import create_app
from backend.config import AppConfig
from backend.services.firebase_store import SampleDataRepository


class TestSahayamApi(unittest.TestCase):
    def setUp(self) -> None:
        config = AppConfig(db_mode="sample")
        store = SampleDataRepository()
        self.app = create_app(config=config, store=store)
        self.app.testing = True
        self.client = self.app.test_client()

    def test_health_discloses_sample_mode_and_no_secrets(self) -> None:
        res = self.client.get("/api/v1/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["storage_mode"], "sample")
        self.assertTrue(data["sample_data"])
        self.assertFalse(data["real_emergency_services_connected"])
        self.assertNotIn("credentials", str(data).lower())

    def test_snapshot_contains_all_collections_and_metrics(self) -> None:
        res = self.client.get("/api/v1/snapshot")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        for key in ("zones", "shelters", "resources", "hazards", "requests", "metrics"):
            self.assertIn(key, data)
        self.assertEqual(len(data["zones"]), 6)
        self.assertGreaterEqual(data["metrics"]["active_requests"], 1)
        self.assertIn("surge_clusters", data["metrics"])
        for sla_key in ("avg_ack_minutes", "pct_within_30m", "responded_count", "people_safe", "safe_checkins"):
            self.assertIn(sla_key, data["metrics"])

    def test_create_beacon_returns_triage_sms_and_matches(self) -> None:
        payload = {
            "zone_id": "saravanampatti",
            "need_type": "rescue",
            "landmark": "Hostel C entrance near culvert",
            "summary": "Water entering ground floor corridor; help needed.",
            "people_count": 4,
            "vulnerabilities": ["trapped", "infant"],
        }
        res = self.client.post("/api/v1/requests", json=payload)
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        req = data["request"]
        self.assertTrue(req["ref_code"].startswith("SHY-"))
        self.assertIn("|SAR|", req["sms_compact"])
        self.assertEqual(req["triage"]["tier"], "critical")
        self.assertGreaterEqual(len(data["matches"]["shelters"]), 1)

    def test_create_beacon_rejects_invalid_zone(self) -> None:
        res = self.client.post(
            "/api/v1/requests",
            json={
                "zone_id": "unknown-city",
                "need_type": "water",
                "landmark": "Near school gate",
                "summary": "Need drinking water cans.",
                "people_count": 2,
            },
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("error", res.get_json())

    def test_handshake_status_transition_and_invalid_skip(self) -> None:
        # Cannot jump directly from reported -> en_route
        bad = self.client.patch(
            "/api/v1/requests/req-1001/status",
            json={"status": "en_route", "actor": "Rescue Squad"},
        )
        self.assertEqual(bad.status_code, 400)

        # Valid step: reported -> acknowledged -> assigned
        ok1 = self.client.patch(
            "/api/v1/requests/req-1001/status",
            json={"status": "acknowledged", "actor": "Rescue Squad", "assigned_role": "rescue_team"},
        )
        self.assertEqual(ok1.status_code, 200)
        self.assertEqual(ok1.get_json()["request"]["status"], "acknowledged")
        self.assertEqual(len(ok1.get_json()["request"]["timeline"]), 2)

    def test_shelter_and_resource_updates_and_hazard_report(self) -> None:
        bad_shelter = self.client.patch("/api/v1/shelters/sh-kgisl", json={"occupied": 999})
        self.assertEqual(bad_shelter.status_code, 400)

        ok_shelter = self.client.patch(
            "/api/v1/shelters/sh-kgisl", json={"status": "limited", "occupied": 180}
        )
        self.assertEqual(ok_shelter.status_code, 200)
        self.assertEqual(ok_shelter.get_json()["shelter"]["occupied"], 180)

        ok_res = self.client.patch(
            "/api/v1/resources/res-04", json={"quantity": 60, "status": "available"}
        )
        self.assertEqual(ok_res.status_code, 200)
        self.assertEqual(ok_res.get_json()["resource"]["status"], "available")

        ok_haz = self.client.post(
            "/api/v1/hazards",
            json={
                "zone_id": "saravanampatti",
                "to_zone_id": "peelamedu",
                "hazard_type": "flooded_road",
                "severity": "high",
                "description": "Demo heavy rain waterlogging along connector road.",
            },
        )
        self.assertEqual(ok_haz.status_code, 201)
        self.assertTrue(ok_haz.get_json()["hazard"]["active"])

    def test_frontend_shell_and_assets_served(self) -> None:
        with self.client.get("/") as index:
            self.assertEqual(index.status_code, 200)
            self.assertIn(b"Sahayam", index.data)
            self.assertIn(b"SAMPLE DATA ONLY", index.data)
            self.assertIn(b"manifest.webmanifest", index.data)

        with self.client.get("/src/styles/main.css") as css:
            self.assertEqual(css.status_code, 200)
        with self.client.get("/src/assets/logo.svg") as logo:
            self.assertEqual(logo.status_code, 200)

    def test_track_beacon_by_code_sanitizes_contact_and_confirms_safe(self) -> None:
        # Invalid code format rejected
        bad = self.client.get("/api/v1/requests/by-code/NOTACODE")
        self.assertEqual(bad.status_code, 400)

        missing = self.client.get("/api/v1/requests/by-code/SHY-9999")
        self.assertEqual(missing.status_code, 404)

        # Lookup SHY-4821 case-insensitively and ensure reporter_contact is stripped
        res = self.client.get("/api/v1/requests/by-code/shy-4821")
        self.assertEqual(res.status_code, 200)
        beacon = res.get_json()["beacon"]
        self.assertEqual(beacon["ref_code"], "SHY-4821")
        self.assertNotIn("reporter_contact", beacon)
        self.assertIsNotNone(beacon["top_shelter"])

        # Mark safe -> resolved + safe_confirmed + idempotent second call
        safe1 = self.client.post(
            "/api/v1/requests/by-code/SHY-4821/safe",
            json={"note": "Reached RS Puram stadium safely."},
        )
        self.assertEqual(safe1.status_code, 200)
        body1 = safe1.get_json()
        self.assertFalse(body1["already_resolved"])
        self.assertEqual(body1["beacon"]["status"], "resolved")
        self.assertTrue(body1["beacon"]["safe_confirmed"])

        safe2 = self.client.post("/api/v1/requests/by-code/SHY-4821/safe")
        self.assertEqual(safe2.status_code, 200)
        self.assertTrue(safe2.get_json()["already_resolved"])

        snap = self.client.get("/api/v1/snapshot").get_json()
        self.assertEqual(snap["metrics"]["safe_checkins"], 1)
        self.assertGreaterEqual(snap["metrics"]["people_safe"], 5)

    def test_pwa_manifest_service_worker_offline_and_icons(self) -> None:
        with self.client.get("/manifest.webmanifest") as res:
            self.assertEqual(res.status_code, 200)
            self.assertIn("application/manifest+json", res.content_type)
            manifest = res.get_json()
            self.assertEqual(manifest["display"], "standalone")
            self.assertEqual(manifest["start_url"], "/")
            self.assertGreaterEqual(len(manifest["icons"]), 3)

        with self.client.get("/sw.js") as res:
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.headers.get("Service-Worker-Allowed"), "/")
            self.assertEqual(res.headers.get("Cache-Control"), "no-cache")
            self.assertIn(b"sahayam-v5", res.data)

        with self.client.get("/offline.html") as res:
            self.assertEqual(res.status_code, 200)
            self.assertIn(b"SAMPLE DATA ONLY", res.data)

        for icon_name in ("icon-192.png", "icon-512.png", "icon-maskable-512.png"):
            with self.client.get(f"/icons/{icon_name}") as res:
                self.assertEqual(res.status_code, 200)
                self.assertEqual(res.data[:8], b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()
