# Sahayam: 3-Minute KG HackForge Demo Script

**Problem Statement 8:** *The First 30 Minutes – Disaster Communication Gap*

> Keep the **SAMPLE DATA ONLY** banner visible throughout the demo and explicitly tell judges that no real emergency services are connected.

---

## 0:00 – 0:25 | The Hook & Problem
- Start on `http://127.0.0.1:5000` in **Affected Person** view.
- Point out the top badges: **`SAMPLE DATA ONLY`**, **`Online`**, and **`Firebase Firestore (Demo)`**.
- Say:
  *"In the first 30 minutes of a flood or emergency, people don't need another slow form — they need to signal what's wrong, know which shelter is still reachable, and have a fallback if mobile data fails."*

## 0:25 – 1:05 | Affected Person — Structured Beacon & SMS Fallback
- Click **Flood / Trapped** preset in **Quick SOS / Need Beacon** (notice the summary auto-fills).
- Select **Ukkadam**, set **People needing help** to `4`, tick **Trapped** + **Elderly**, enter a short landmark (e.g., `Near bund bus shelter`), and click **Send Demo Need Beacon**.
- Show the immediate receipt card:
  - Server-assigned reference code (`SHY-XXXX`) and **Critical** triage score (`/100`).
  - **Compact ASCII SMS fallback text** (`SHY-XXXX|SAR|UKKA|P4|...|...`) + **Copy compact beacon text** button for low-bandwidth / failing data conditions.
  - Nearest reachable open shelter (notice it **skips** the flooded/blocked Ukkadam shelter!).

## 1:05 – 1:45 | Rescue Team — Transparent Triage & Hazard-Aware Routing
- Switch role tab to **Rescue Team**.
- Point to the **Live Triage Queue**: sorted by transparent 0–100 score (hazard severity + vulnerability flags + group size + unacknowledged wait inside the 30-minute SLA `<progress>` bar).
- Click **Find Shelter & Supplies** on a critical beacon — show the hazard-aware BFS route avoiding high-severity corridor hazards and matching accessibility needs (`wheelchair ramp`, `medical desk`, `backup power`).
- Advance one status step (**Acknowledge** → **Claim & Assign**) and open **Handshake timeline** to show the timestamped audit trail persisted in Cloud Firestore.

## 1:45 – 2:20 | Coimbatore Schematic Map & Resource Provider
- Click **Ukkadam** on the **offline-safe inline SVG Coimbatore zone map** (no external map tiles required!). Show the entire board filtering to that zone, plus red triangle corridor hazard warnings.
- Switch to **Resource Provider** → open **Supplies** tab → show live stock readiness (`available` / `low` / `critical`) and mention **Report Road Hazard** updates routing immediately.

## 2:20 – 2:50 | Offline PWA & Tamil / English Accessibility
- Click **தமிழ்** in the header — show the entire app, roles, statuses, zone map, and dialog labels switching live to Tamil (with `lang="en"` preserved on English sample text and ASCII SMS codes for screen readers & telecom compatibility).
- Briefly mention the **Service Worker (`sahayam-v3`)** precaching + **Offline Outbox** (beacons queue locally in `localStorage` and auto-sync when connectivity returns) and keyboard/screen-reader accessibility (skip link, keyboard-operable SVG zone nodes, WCAG AA contrast).

## 2:50 – 3:00 | Honest Limitations & Close
- Close cleanly by stating:
  - *"This prototype uses fictional Coimbatore sample data, has no real emergency service integration, and keeps Firestore client rules fail-closed behind the Flask Admin SDK until authentication/RBAC is added."*
  - *"Everything runs with minimal dependencies, zero hardcoded secrets, and 24 passing automated tests."*
