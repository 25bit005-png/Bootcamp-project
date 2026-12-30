"""Tests for Firebase configuration files and strict Firestore mode guardrails."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from backend.config import AppConfig
from backend.services.firebase_store import create_store

ROOT = Path(__file__).resolve().parent.parent


class TestFirebaseConfig(unittest.TestCase):
    def test_firebase_admin_sdk_is_importable(self) -> None:
        import firebase_admin  # noqa: F401
        from firebase_admin import firestore  # noqa: F401

        self.assertTrue(hasattr(firebase_admin, "initialize_app"))

    def test_strict_firestore_mode_requires_env_config(self) -> None:
        cfg = AppConfig(db_mode="firestore", firebase_project_id="")
        with self.assertRaises(RuntimeError):
            create_store(cfg)

    def test_blank_optional_firebase_env_vars_do_not_break_sdk(self) -> None:
        import os

        self.assertNotEqual(os.environ.get("FIRESTORE_EMULATOR_HOST"), "")
        self.assertNotEqual(os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"), "")

    def test_firebase_config_files_valid_and_rules_locked(self) -> None:
        rc = json.loads((ROOT / ".firebaserc").read_text(encoding="utf-8"))
        self.assertEqual(rc["projects"]["default"], "sahayam-disaster-demo")

        fb_json = json.loads((ROOT / "firebase.json").read_text(encoding="utf-8"))
        self.assertEqual(fb_json["firestore"]["rules"], "firestore.rules")
        self.assertEqual(fb_json["firestore"]["indexes"], "firestore.indexes.json")
        self.assertEqual(fb_json["emulators"]["firestore"]["port"], 8080)

        indexes = json.loads((ROOT / "firestore.indexes.json").read_text(encoding="utf-8"))
        groups = {idx["collectionGroup"] for idx in indexes["indexes"]}
        self.assertEqual(groups, {"requests", "resources", "hazards"})

        rules_text = (ROOT / "firestore.rules").read_text(encoding="utf-8")
        self.assertIn("rules_version = '2'", rules_text)
        self.assertIn("allow read, write: if false;", rules_text)


if __name__ == "__main__":
    unittest.main()
