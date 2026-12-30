# Sahayam: Disaster Help Network

**KG HackForge Hackathon — Problem Statement 8:** *The First 30 Minutes – Disaster Communication Gap*

> **SAMPLE DATA & DISCLAIMER:** All shelters, zones, resource depots, beacons, and radio channels in this prototype are **fictional sample data for Coimbatore**. **No real emergency services, government agencies, or dispatch centers are connected.** Do not use this prototype for real emergencies.

## Problem & Challenge
During floods, fires, and sudden emergencies, affected people may not know which shelters are accessible, where essential supplies are available, or how to communicate urgent needs clearly.

Sahayam focuses on **the first 30 minutes** by connecting four roles over one lightweight, structured operational view — rather than a generic CRUD tracker:
1. **Affected Person** — One-tap structured SOS/need beacon, automatic **compact SMS-style fallback text** when mobile data degrades, and instant nearest reachable shelter suggestions.
2. **Volunteer** — Claim unacknowledged beacons, update shelter capacity/status, and publish road hazard warnings.
3. **Rescue Team** — Prioritize requests with a transparent **0–100 triage score** factoring in hazard urgency, vulnerability flags (`trapped`, `injured`, `elderly`, `infant`, `mobility`, `chronic_illness`), headcount, and unacknowledged wait time inside the 30-minute window.
4. **Emergency Resource Provider** — Broadcast real-time stock readiness (`water`, `food`, `medical`, `blankets`, `power`, `rescue_boat`) so matching routes beacons to ready supply depots.

## Key Features (Step 1 — Core Prototype)
- **Triage Priority Engine & Surge Detection** (`backend/services/triage_service.py`) with human-readable score breakdown, 30-minute escalation timer, and automatic cluster badges flagging 2+ similar active beacons in the same zone within 30 minutes (possible duplicates or emerging hotspots).
- **Hazard-Aware Shelter & Resource Matcher** (`backend/services/matching_service.py`) using BFS routing across a 6-zone Coimbatore corridor graph while skipping blocked/full shelters and flagging high-severity road hazards.
- **Offline-Safe Coimbatore Schematic Map** (`frontend/src/components/zoneMap.js`) rendered as inline SVG (no external map tile dependency).
- **Compact SMS Fallback Beacon** (`SHY-XXXX|CODE|ZONE|P#|FLAGS|LANDMARK`) generated immediately upon submission for copy/relay under degraded connectivity.
- **Handshake Lifecycle** (`reported` → `acknowledged` → `assigned` → `en_route` → `resolved`) with validated transitions and timestamped timeline notes.
- **Track My Beacon & "I Am Safe" Check-In** (`GET /api/v1/requests/by-code/<code>`, `POST /api/v1/requests/by-code/<code>/safe`) — privacy-safe status lookup (strips `reporter_contact`) plus idempotent self-confirmation that closes the beacon and updates live **First-30-Minutes SLA Metrics** (`avg_ack_minutes`, `pct_within_30m`, `people_safe`, `safe_checkins`).
- **Firebase Cloud Firestore Adapter + Local Sample Store** (`backend/services/firebase_store.py`) reading configuration exclusively from environment variables.

## Project Structure

```text
Bootcamp-Project/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── resourcesPanel.js
│   │   │   ├── sosForm.js
│   │   │   ├── triageBoard.js
│   │   │   └── zoneMap.js
│   │   ├── pages/
│   │   │   ├── api.js
│   │   │   ├── app.js
│   │   │   ├── i18n.js
│   │   │   └── offlineStore.js
│   │   ├── styles/
│   │   │   └── main.css
│   │   └── assets/
│   │       └── logo.svg
│   └── public/
│       ├── icons/
│       │   ├── icon-192.png
│       │   ├── icon-512.png
│       │   └── icon-maskable-512.png
│       ├── index.html
│       ├── manifest.webmanifest
│       ├── offline.html
│       └── sw.js
├── backend/
│   ├── routes/
│   │   └── api.py
│   ├── controllers/
│   │   └── network_controller.py
│   ├── models/
│   │   └── domain.py
│   ├── services/
│   │   ├── firebase_store.py
│   │   ├── matching_service.py
│   │   └── triage_service.py
│   ├── app.py
│   └── config.py
├── database/
│   ├── schema/
│   │   └── firestore_schema.md
│   └── sample-data/
│       ├── hazards.json
│       ├── requests.json
│       ├── resources.json
│       ├── shelters.json
│       └── zones.json
├── docs/
│   ├── screenshots/
│   ├── diagrams/
│   │   └── architecture.md
│   └── project-documentation/
│       ├── demo-script.md
│       └── problem-solution-brief.md
├── tests/
│   ├── test_accessibility.py
│   ├── test_api.py
│   ├── test_firebase_config.py
│   ├── test_i18n.py
│   └── test_triage_and_matching.py
├── .env.example
├── .firebaserc
├── .gitignore
├── firebase.json
├── firestore.indexes.json
├── firestore.rules
├── requirements.txt
└── README.md
```

## Dependencies (Minimal)
- **Frontend:** Plain HTML, CSS, and vanilla ES-module JavaScript (zero npm dependencies).
- **Backend (`requirements.txt`):**
  - `Flask` — lightweight HTTP routing, JSON API responses, static serving, and test client.
  - `python-dotenv` — loads local `.env` variables so no secrets are hardcoded.
  - `firebase-admin` — official Python SDK for Firebase Cloud Firestore (lazy-loaded only when Firestore mode is enabled).

## Quick Start (Local Sample-Data Mode)
No API keys or Firebase project are required to run and test the prototype locally:

```powershell
# Optional: create & activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies if missing (Flask & python-dotenv are required; firebase-admin only for Firestore mode)
pip install -r requirements.txt

# Run the server (defaults to local sample-data store when Firebase env vars are blank)
python -m backend.app
```

Then open `http://127.0.0.1:5000`.

## Connecting Firebase Cloud Firestore
A dedicated Firebase project (`sahayam-disaster-demo`) is already configured via `.firebaserc`, `firebase.json`, `firestore.indexes.json`, and fail-closed `firestore.rules` (all direct client reads/writes denied because the Python Flask backend mediates access via `firebase-admin`).

1. **Enable Cloud Firestore API** (required once on the new project):
   - Open `https://console.developers.google.com/apis/api/firestore.googleapis.com/overview?project=sahayam-disaster-demo` and enable the API, then create the Firestore database in the Firebase Console (`https://console.firebase.google.com/project/sahayam-disaster-demo/firestore`) selecting your preferred region (for example, `asia-south1` Mumbai).
2. **Deploy rules and composite indexes:**
   ```powershell
   npx.cmd -y firebase-tools@latest deploy --only firestore --project sahayam-disaster-demo --non-interactive
   ```
3. **Configure environment variables locally** — copy `.env.example` to `.env` (never commit `.env` or service account keys), set `FIREBASE_PROJECT_ID=sahayam-disaster-demo`, and **either**:
   - `FIRESTORE_EMULATOR_HOST=127.0.0.1:8080` (run `npx.cmd -y firebase-tools@latest emulators:start --only firestore`), **or**
   - `GOOGLE_APPLICATION_CREDENTIALS=<path-outside-this-repo>/service-account.json`.
4. Optionally set `FIRESTORE_DATABASE_ID` (defaults to `(default)`) and `SAHAYAM_AUTO_SEED=true` once if you want to seed empty collections from `database/sample-data/*.json`.
5. Set `SAHAYAM_DB_MODE=firestore` to enforce Firestore mode (or leave `auto` to use Firestore whenever configured).

## Running Tests

```powershell
python -m unittest discover -s tests -v
```

## Incremental Roadmap
- [x] **Step 1:** Core prototype (clean folder structure, Python Flask API, Firebase Firestore adapter + sample-data fallback, triage engine, hazard-aware matcher, Coimbatore SVG map, tests)
- [x] **Step 2:** Installable offline app (PWA — web manifest, PNG/SVG icons, service worker cache, offline snapshot fallback, offline SOS outbox queue with auto-sync)
- [x] **Step 3:** Tamil and English language support (`en` / `ta` dictionaries, switcher persisted in `localStorage`, dynamic `<html lang>`, bilingual UI/zone/status/preset labels, and parity tests)
- [x] **Step 4:** Accessibility pass (skip link, keyboard-operable SVG map nodes, `polite`/`assertive` live regions, `lang` annotations on mixed-language sample text, `aria-invalid`/`aria-describedby` form validation, accessible `<progress>` meters, `>=44px` coarse-pointer targets, `prefers-reduced-motion`, WCAG AA contrast verification, and automated tests)
- [x] **Step 5:** Firebase project setup (`sahayam-disaster-demo`, `firebase-admin` installed, `.firebaserc`, `firebase.json`, `firestore.indexes.json`, fail-closed `firestore.rules`)

## Limitations
- **Sample Data Only:** All zones, shelters, supply levels, beacons, and radio channels are fictional Coimbatore demo data.
- **No Real Emergency Connectivity:** Not integrated with 112/108, police, fire services, NDRF, SDRF, telecom SMS gateways, or official government disaster portals.
- **Assistive-Tech Testing Note:** Automated landmark, label, keyboard-handler, and WCAG 2.1 AA contrast checks pass, but manual testing with real screen readers (NVDA, TalkBack, VoiceOver) and keyboard-only users in both English and Tamil is still recommended before production use.
- **Translation Scope:** UI chrome, roles, statuses, presets, zones, and notices switch cleanly between English and Tamil, while seeded free-text descriptions/landmarks remain English sample text and Tamil strings should be reviewed by a native speaker before real-world use.
- **Local Offline Outbox Limits:** Queued offline beacons are stored in browser `localStorage` and sync when the page is reopened or reconnects; true background push delivery and SMS gateway transmission are not implemented.
- **No Authentication / RBAC Yet:** Role switching in the UI is a demo lens to showcase workflows; production deployments must enforce authentication, server-side authorization, rate limiting, and Firestore Security Rules.
- **Schematic Map (Not Live GPS/GIS):** Zone links represent simplified corridors, not turn-by-turn street navigation or real-time flood telemetry.
- **In-Memory Fallback Volatility:** When running without Firebase credentials (`sample` mode), edits reset when the server restarts.
- **Single-Region Prototype:** Modeled around six sample Coimbatore zones; multi-city scaling, duplicate-beacon merging, and verified volunteer onboarding are outside prototype scope.

## AI Usage Declaration
AI coding assistance (Google Antigravity) was used to scaffold the modular repository layout, draft the initial Python Flask backend and Firestore repository adapter, create fictional Coimbatore sample datasets, author the plain HTML/CSS/JS frontend components and schematic SVG map, write automated unit/API tests, and draft documentation. All code, sample data, and design decisions should be reviewed and verified by the hackathon team prior to submission.
