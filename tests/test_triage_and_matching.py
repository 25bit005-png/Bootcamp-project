"""Unit tests for triage scoring, SMS formatting, and hazard-aware zone matching."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from backend.models.domain import build_sms_compact
from backend.services.firebase_store import load_sample_seed
from backend.services.matching_service import match_shelters_and_resources
from backend.services.triage_service import (
    compute_sla_metrics,
    compute_triage,
    enrich_and_sort_requests,
)


class TestTriageAndMatching(unittest.TestCase):
    def setUp(self) -> None:
        self.seed = load_sample_seed()
        self.now = datetime(2026, 12, 27, 18, 0, 0, tzinfo=timezone.utc)

    def test_trapped_elderly_rescue_scores_critical(self) -> None:
        created = (self.now - timedelta(minutes=15)).isoformat().replace("+00:00", "Z")
        req = {
            "id": "req-crit",
            "need_type": "rescue",
            "status": "reported",
            "people_count": 5,
            "vulnerabilities": ["trapped", "elderly"],
            "created_at": created,
        }
        triage = compute_triage(req, now=self.now)
        self.assertEqual(triage["tier"], "critical")
        self.assertGreaterEqual(triage["score"], 80)
        self.assertEqual(triage["suggested_role"], "rescue_team")
        self.assertEqual(triage["remaining_30m_window"], 15)
        self.assertFalse(triage["sla_breached"])

    def test_sla_breach_flagged_at_30_minutes_unacknowledged(self) -> None:
        created = (self.now - timedelta(minutes=35)).isoformat().replace("+00:00", "Z")
        req = {
            "id": "req-old",
            "need_type": "water",
            "status": "reported",
            "people_count": 3,
            "vulnerabilities": [],
            "created_at": created,
        }
        triage = compute_triage(req, now=self.now)
        self.assertTrue(triage["sla_breached"])
        self.assertEqual(triage["remaining_30m_window"], 0)

    def test_resolved_requests_sort_last_with_zero_score(self) -> None:
        created = (self.now - timedelta(minutes=20)).isoformat().replace("+00:00", "Z")
        items = [
            {
                "id": "done",
                "need_type": "rescue",
                "status": "resolved",
                "people_count": 10,
                "vulnerabilities": ["trapped"],
                "created_at": created,
            },
            {
                "id": "active",
                "need_type": "water",
                "status": "reported",
                "people_count": 2,
                "vulnerabilities": [],
                "created_at": created,
            },
        ]
        sorted_items = enrich_and_sort_requests(items, now=self.now)
        self.assertEqual(sorted_items[0]["id"], "active")
        self.assertEqual(sorted_items[1]["id"], "done")
        self.assertEqual(sorted_items[1]["triage"]["score"], 0)

    def test_sms_compact_strips_pipes_and_truncates(self) -> None:
        sms = build_sms_compact(
            "SHY-1234",
            "medical",
            "saravanampatti",
            4,
            ["injured", "elderly"],
            "Gate 2|Near bus stop with very long description text beyond forty two characters",
        )
        parts = sms.split("|")
        self.assertEqual(len(parts), 6)
        self.assertEqual(parts[0], "SHY-1234")
        self.assertEqual(parts[1], "MED")
        self.assertEqual(parts[2], "SARA")
        self.assertEqual(parts[3], "P4")
        self.assertLessEqual(len(parts[5]), 42)

    def test_shelter_matcher_skips_blocked_shelter_and_prefers_accessible(self) -> None:
        req = {
            "id": "req-ukk",
            "zone_id": "ukkadam",
            "need_type": "shelter",
            "people_count": 6,
            "vulnerabilities": ["mobility", "elderly"],
        }
        result = match_shelters_and_resources(
            req,
            self.seed["zones"],
            self.seed["shelters"],
            self.seed["resources"],
            self.seed["hazards"],
        )
        shelter_ids = [s["id"] for s in result["shelters"]]
        self.assertNotIn("sh-ukkadam-center", shelter_ids)
        self.assertTrue(len(shelter_ids) >= 1)
        # RS Puram Indoor Stadium is 1 hop away without high-severity hazard and has wheelchair ramp
        self.assertEqual(result["shelters"][0]["id"], "sh-rspuram-stadium")
        self.assertIn("Wheelchair ramp", result["shelters"][0]["match_notes"])

    def test_surge_cluster_groups_similar_active_beacons_within_30_minutes(self) -> None:
        recent = (self.now - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
        stale = (self.now - timedelta(minutes=45)).isoformat().replace("+00:00", "Z")
        items = [
            {
                "id": "a",
                "ref_code": "SHY-1111",
                "zone_id": "ukkadam",
                "need_type": "rescue",
                "status": "reported",
                "people_count": 2,
                "vulnerabilities": [],
                "created_at": recent,
            },
            {
                "id": "b",
                "ref_code": "SHY-2222",
                "zone_id": "ukkadam",
                "need_type": "rescue",
                "status": "acknowledged",
                "people_count": 3,
                "vulnerabilities": [],
                "created_at": recent,
            },
            {
                "id": "c",
                "ref_code": "SHY-3333",
                "zone_id": "ukkadam",
                "need_type": "rescue",
                "status": "reported",
                "people_count": 1,
                "vulnerabilities": [],
                "created_at": stale,
            },
            {
                "id": "d",
                "ref_code": "SHY-4444",
                "zone_id": "ukkadam",
                "need_type": "rescue",
                "status": "resolved",
                "people_count": 1,
                "vulnerabilities": [],
                "created_at": recent,
            },
        ]
        ranked = {r["id"]: r for r in enrich_and_sort_requests(items, now=self.now)}
        self.assertEqual(ranked["a"]["triage"]["surge_count"], 2)
        self.assertEqual(ranked["a"]["triage"]["surge_peers"], ["SHY-2222"])
        self.assertEqual(ranked["b"]["triage"]["surge_count"], 2)
        self.assertEqual(ranked["b"]["triage"]["surge_peers"], ["SHY-1111"])
        self.assertEqual(ranked["c"]["triage"]["surge_count"], 1)
        self.assertEqual(ranked["d"]["triage"]["surge_count"], 1)

    def test_sla_metrics_compute_avg_ack_within_30m_and_safe_counts(self) -> None:
        t0 = self.now - timedelta(minutes=25)
        t1 = t0 + timedelta(minutes=10)
        t2 = t0 + timedelta(minutes=40)
        reqs = [
            {
                "id": "fast",
                "status": "acknowledged",
                "people_count": 3,
                "created_at": t0.isoformat().replace("+00:00", "Z"),
                "timeline": [
                    {"status": "reported", "at": t0.isoformat().replace("+00:00", "Z")},
                    {"status": "acknowledged", "at": t1.isoformat().replace("+00:00", "Z")},
                ],
            },
            {
                "id": "safe",
                "status": "resolved",
                "safe_confirmed": True,
                "people_count": 5,
                "created_at": t0.isoformat().replace("+00:00", "Z"),
                "timeline": [
                    {"status": "reported", "at": t0.isoformat().replace("+00:00", "Z")},
                    {"status": "resolved", "at": t2.isoformat().replace("+00:00", "Z")},
                ],
            },
            {
                "id": "waiting",
                "status": "reported",
                "people_count": 2,
                "created_at": t0.isoformat().replace("+00:00", "Z"),
                "timeline": [
                    {"status": "reported", "at": t0.isoformat().replace("+00:00", "Z")},
                ],
            },
        ]
        metrics = compute_sla_metrics(reqs)
        self.assertEqual(metrics["avg_ack_minutes"], 25.0)
        self.assertEqual(metrics["pct_within_30m"], 50)
        self.assertEqual(metrics["responded_count"], 2)
        self.assertEqual(metrics["people_safe"], 5)
        self.assertEqual(metrics["safe_checkins"], 1)

        empty_metrics = compute_sla_metrics([reqs[2]])
        self.assertIsNone(empty_metrics["avg_ack_minutes"])
        self.assertIsNone(empty_metrics["pct_within_30m"])


if __name__ == "__main__":
    unittest.main()
