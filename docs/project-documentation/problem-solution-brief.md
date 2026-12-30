# KG HackForge Problem Statement 8 — Sahayam Brief

**Problem Statement:** *The First 30 Minutes – Disaster Communication Gap*

During floods, fires, and sudden emergencies, the first 30 minutes are dominated by fragmented phone calls, unverified shelter rumors, flooded approach roads, and unclear triage priority.

## Why Sahayam Is Not a Generic CRUD App
1. **First-30-Minutes Triage Scoring (`triage_service.py`)**: Every beacon receives a transparent 0–100 urgency score built from hazard severity, vulnerability flags (`trapped`, `injured`, `chronic_illness`, `infant`, `elderly`, `mobility`), affected headcount, and unacknowledged wait time inside the 30-minute SLA window.
2. **Hazard-Aware Shelter & Resource Matching (`matching_service.py`)**: Runs breadth-first routing across the Coimbatore zone-corridor graph while penalizing active high-severity road hazards, blocked/full shelters, and missing accessibility features (`wheelchair_ramp`, `medical_desk`, `backup_power`).
3. **Low-Bandwidth Compact SMS Fallback**: Generates a pipe-delimited single-line beacon text (`SHY-XXXX|CODE|ZONE|P#|FLAGS|LANDMARK`) immediately on submission so affected users can copy or relay it when mobile data degrades.
4. **Role-Switched Command Lenses**: Affected people, volunteers, rescue teams, and resource providers share one operational snapshot tailored to each role's immediate actions.
5. **Coimbatore Offline-Safe Vector Map**: Uses an inline SVG schematic map rather than external tile servers that fail during network outages.
