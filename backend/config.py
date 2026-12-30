"""Environment-driven configuration with zero hardcoded secrets."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DATA_DIR = BASE_DIR / "database" / "sample-data"
FRONTEND_PUBLIC_DIR = BASE_DIR / "frontend" / "public"
FRONTEND_SRC_DIR = BASE_DIR / "frontend" / "src"

load_dotenv(BASE_DIR / ".env")

# python-dotenv populates blank entries (e.g. `FIRESTORE_EMULATOR_HOST=`) as "",
# which confuses google-cloud-firestore into connecting to an empty gRPC target.
for _opt_env in ("FIRESTORE_EMULATOR_HOST", "GOOGLE_APPLICATION_CREDENTIALS"):
    if _opt_env in os.environ and not os.environ[_opt_env].strip():
        os.environ.pop(_opt_env, None)


@dataclass(frozen=True)
class AppConfig:
    """Application settings loaded from environment variables."""

    host: str = "127.0.0.1"
    port: int = 5000
    debug: bool = False
    db_mode: str = "auto"  # "auto" | "firestore" | "sample"
    firebase_project_id: str = ""
    firestore_database_id: str = "(default)"
    google_application_credentials: str = ""
    firestore_emulator_host: str = ""
    auto_seed: bool = False

    @property
    def firebase_configured(self) -> bool:
        """True when enough env configuration exists to connect to Firestore."""
        has_project = bool(self.firebase_project_id)
        has_auth_or_emu = bool(
            self.google_application_credentials or self.firestore_emulator_host
        )
        return has_project and has_auth_or_emu

    @classmethod
    def from_env(cls) -> "AppConfig":
        """Build configuration from current process environment."""
        raw_port = os.environ.get("PORT", "5000").strip()
        try:
            port = max(1, min(65535, int(raw_port)))
        except ValueError:
            port = 5000

        db_mode = os.environ.get("SAHAYAM_DB_MODE", "auto").strip().lower()
        if db_mode not in {"auto", "firestore", "sample"}:
            db_mode = "auto"

        return cls(
            host=os.environ.get("HOST", "127.0.0.1").strip() or "127.0.0.1",
            port=port,
            debug=os.environ.get("FLASK_DEBUG", "0").strip() == "1",
            db_mode=db_mode,
            firebase_project_id=os.environ.get("FIREBASE_PROJECT_ID", "").strip(),
            firestore_database_id=os.environ.get("FIRESTORE_DATABASE_ID", "(default)").strip()
            or "(default)",
            google_application_credentials=os.environ.get(
                "GOOGLE_APPLICATION_CREDENTIALS", ""
            ).strip(),
            firestore_emulator_host=os.environ.get(
                "FIRESTORE_EMULATOR_HOST", ""
            ).strip(),
            auto_seed=os.environ.get("SAHAYAM_AUTO_SEED", "false").strip().lower()
            == "true",
        )
