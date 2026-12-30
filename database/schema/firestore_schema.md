# Firestore Schema — Sahayam: Disaster Help Network

> **Sample Data Notice:** All records in `database/sample-data/` are fictional Coimbatore demo data for the KG HackForge Hackathon prototype. No real emergency services are connected.

> **Security Rules Status:** `firestore.rules` will be authored separately (using the Firebase security-rules specialist workflow) once the target Firebase project ID and Firestore edition (`STANDARD` or `ENTERPRISE`) are confirmed.

## Collections

### 1. `zones`
Document ID: zone slug (e.g., `saravanampatti`).

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | string | Unique zone slug |
| `name` | string | Zone display name |
| `landmark` | string | Key reference landmark |
| `map_x` | number | Schematic SVG X coordinate (`0–640`) |
| `map_y` | number | Schematic SVG Y coordinate (`0–420`) |
| `neighbors` | array<string> | Adjacent zone IDs for reachability routing |
| `risk_note` | string | Short hazard context for first-30-minute awareness |
| `sample_data` | boolean | Always `true` in prototype seed data |

### 2. `shelters`
Document ID: shelter slug (e.g., `sh-kgisl`).

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | string | Shelter ID |
| `name` | string | Shelter name |
| `zone_id` | string | Reference to `zones.id` |
| `landmark` | string | Human-readable approach note |
| `status` | string | `open` \| `limited` \| `full` \| `blocked` |
| `capacity` | number | Total spaces |
| `occupied` | number | Current occupied spaces |
| `accessibility` | array<string> | e.g., `wheelchair_ramp`, `backup_power`, `medical_desk`, `women_child_safe` |
| `supplies` | array<string> | Available categories (`water`, `food`, `medical`, `blankets`, `power`, `rescue_boat`) |
| `map_x`, `map_y` | number | Schematic SVG coordinates |
| `updated_at` | string (ISO-8601) | Last status check-in time |
| `sample_data` | boolean | Always `true` in prototype seed data |

### 3. `resources`
Document ID: depot ID (e.g., `res-01`).

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | string | Depot / mobile unit ID |
| `name` | string | Provider label (demo) |
| `zone_id` | string | Reference to `zones.id` |
| `category` | string | `water` \| `food` \| `medical` \| `blankets` \| `power` \| `rescue_boat` |
| `item_label` | string | Descriptive stock label |
| `quantity` | number | Units available |
| `unit` | string | e.g., `liters`, `kits`, `packs`, `boats` |
| `status` | string | `available` \| `low` \| `critical` |
| `contact_channel` | string | Simulated radio/channel note (no real phone numbers) |
| `updated_at` | string (ISO-8601) | Last update time |
| `sample_data` | boolean | Always `true` in prototype seed data |

### 4. `hazards`
Document ID: hazard ID (e.g., `haz-01`).

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | string | Hazard ID |
| `zone_id` | string | Primary affected zone ID |
| `to_zone_id` | string \| null | Corridor destination zone if blocking a link |
| `hazard_type` | string | `flooded_road` \| `fallen_tree` \| `power_line` \| `fire_smoke` |
| `severity` | string | `high` \| `moderate` |
| `description` | string | Short warning message |
| `active` | boolean | Whether hazard is currently affecting routing |
| `reported_at` | string (ISO-8601) | Timestamp reported |
| `sample_data` | boolean | Always `true` in prototype seed data |

### 5. `requests`
Document ID: generated ID (e.g., `req-4821`).

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | string | Internal document ID |
| `ref_code` | string | Short shareable beacon code (`SHY-XXXX`) |
| `zone_id` | string | Reference to `zones.id` |
| `landmark` | string | Specific location cue (no sensitive personal address required) |
| `need_type` | string | `rescue` \| `medical` \| `water` \| `shelter` \| `power` \| `road_blocked` |
| `summary` | string | Brief description of the emergency need |
| `people_count` | number | Number of affected people (`1–500`) |
| `vulnerabilities` | array<string> | `trapped`, `injured`, `elderly`, `infant`, `mobility`, `chronic_illness` |
| `reporter_contact` | string | Optional demo callback note (never real emergency dispatch) |
| `status` | string | `reported` \| `acknowledged` \| `assigned` \| `en_route` \| `resolved` |
| `assigned_role` | string \| null | `volunteer` \| `rescue_team` \| `resource_provider` |
| `sms_compact` | string | Low-bandwidth pipe-delimited fallback message |
| `created_at` | string (ISO-8601) | Creation timestamp |
| `updated_at` | string (ISO-8601) | Latest update timestamp |
| `timeline` | array<object> | Timestamped handshake events (`status`, `actor`, `note`, `at`) |
| `sample_data` | boolean | Always `true` for seeded demo items |

## Recommended Indexes
- `requests`: composite index on (`status` ASC, `created_at` DESC)
- `shelters`: single-field index on `zone_id`
- `resources`: composite index on (`category` ASC, `zone_id` ASC)
- `hazards`: composite index on (`active` ASC, `zone_id` ASC)
