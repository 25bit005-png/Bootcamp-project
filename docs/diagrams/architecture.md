# Sahayam Architecture & Handshake Flow

## High-Level System Architecture

```mermaid
flowchart LR
  subgraph Client["Frontend (Plain HTML / CSS / ES Modules)"]
    UI["Role-Switched UI\n(Affected / Volunteer / Rescue / Provider)"]
    MAP["Offline-Safe Coimbatore SVG Map"]
    SMS["Compact SMS Fallback Preview"]
  end

  subgraph Server["Backend (Python Flask)"]
    ROUTES["routes/api.py (/api/v1)"]
    CTRL["controllers/network_controller.py"]
    TRIAGE["services/triage_service.py\n(0-100 First-30m Scoring)"]
    MATCH["services/matching_service.py\n(Hazard-Aware Zone BFS)"]
    STORE["services/firebase_store.py\n(Repository Interface)"]
  end

  subgraph Data["Persistence Layer"]
    FS["Firebase Cloud Firestore\n(env-configured)"]
    SAMPLE["Sample JSON Store\n(database/sample-data/*.json)"]
  end

  UI --> ROUTES
  MAP --> UI
  UI --> SMS
  ROUTES --> CTRL
  CTRL --> TRIAGE
  CTRL --> MATCH
  CTRL --> STORE
  STORE --> FS
  STORE --> SAMPLE
```

## First-30-Minutes Request Handshake

```mermaid
stateDiagram-v2
  [*] --> reported: Beacon submitted + Triage score + SMS fallback
  reported --> acknowledged: Volunteer / Rescue confirms receipt
  reported --> assigned: Immediate dispatch claim
  acknowledged --> assigned: Role assigned with shelter/supply match
  assigned --> en_route: Responder moving (hazard-checked corridor)
  en_route --> resolved: Help delivered / closed
  assigned --> resolved: Resolved directly on site
  acknowledged --> resolved: Self-evacuated / duplicate resolved
  resolved --> [*]
```
